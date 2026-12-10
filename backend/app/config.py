import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

log = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    # The database. In Docker Compose the host is "db" and the port 5432.
    postgres_user: str = "jimmy"
    postgres_password: str = "jimmy"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "jimmy"
    # A full URL overrides the POSTGRES_* values above when it is not empty.
    database_url: str = ""

    # Signs the session cookie. Unset: a random one per process, so sessions end
    # on restart. Set JWT_SECRET (e.g. `openssl rand -hex 32`) to keep them.
    jwt_secret: str = ""
    session_hours: int = 24 * 7
    # Used when the Student does not tick "keep me signed in".
    short_session_hours: int = 12
    # Turn on when served over HTTPS.
    cookie_secure: bool = False

    # Email for Verification codes (ADR 0008). Mailpit in Docker Compose (host `mailpit`,
    # port 1025, no login); a real provider in production.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    smtp_from: str = "Jimmy <jimmy@localhost>"

    # Wrong passwords (sign-in, and the current-password check in Settings) are counted per
    # window: this many for one email or Student from one address, this many for one email
    # or Student from anywhere, and this many from one address on any account. Past a limit
    # the key is closed until its oldest counted attempt leaves the window.
    login_attempts: int = 5
    login_attempts_per_account: int = 20
    login_attempts_per_ip: int = 30
    login_window_minutes: int = 15
    # Behind a reverse proxy the caller's address is in X-Forwarded-For; trust it only when
    # the proxy sets it, or anyone could pick their own address.
    trust_forwarded_for: bool = False

    # Embeddings go through OpenRouter. The model is locked once chunks exist, and
    # the chunks.embedding column is sized for `embedding_dimensions`.
    openrouter_api_key: str = ""
    # Web search (the Tutor's `search_web`). Wikipedia needs no key.
    tavily_api_key: str = ""
    # The Tutor's model (chat) and the cheaper one for background work.
    tutor_model: str = ""
    background_model: str = ""
    # The classifier behind the input guard and the injection scan; empty uses
    # `background_model`.
    guard_model: str = ""
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536
    # A re-ranker scores each passage a search found against the question and drops the
    # ones under the minimum (ADR 0007). Empty: no re-ranking, no extra cost per search.
    rerank_model: str = ""
    rerank_min_score: float = 0.45

    # Every model call (chat and embeddings) gives up after this many seconds and is tried
    # again, with backoff, up to this many times when OpenRouter answers 429 or 5xx.
    model_timeout_seconds: float = 60
    model_max_retries: int = 2

    # A chat is compacted (older messages replaced by a Conversation summary) once its
    # history passes this share of the Tutor model's context window; the last
    # `compaction_keep_messages` messages stay word for word. `default_context_window` is
    # used when OpenRouter does not say what the model's window is.
    compaction_threshold: float = 0.6
    compaction_keep_messages: int = 6
    default_context_window: int = 128_000

    # Daily limits in US dollars, counted from the model-call ledger from midnight UTC
    # (ADR 0006). The first is each Student's (they may lower theirs, not raise it), the
    # second is the whole app's. 0 means no limit.
    daily_limit_usd: float = 1.0
    global_daily_limit_usd: float = 20.0

    # A written answer goes to the Student as a Dispute when the grader's confidence is
    # under the first value, or the score is within the second of the pass line.
    dispute_confidence_threshold: float = 0.7
    dispute_margin: float = 0.15

    # Where the seed command puts the Subject Library chapters (data/seed in the repo,
    # /data/seed in Docker, where ./data is mounted).
    seed_dir: str = str(Path(__file__).resolve().parents[2] / "data" / "seed")

    # LangSmith reads LANGSMITH_* straight from the environment; these are only
    # needed to decide whether to run the startup trace.
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""

    def connection_url(self) -> str | URL:
        if self.database_url:
            return self.database_url
        # URL.create escapes the password, so characters like @ or / are fine.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def session_secret() -> str:
    """The key that signs session cookies."""
    configured = get_settings().jwt_secret
    if configured:
        return configured
    log.warning("JWT_SECRET is not set; using a random one. Sessions end on restart.")
    return secrets.token_hex(32)

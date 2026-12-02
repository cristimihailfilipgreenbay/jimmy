from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

Temperature = Annotated[float, Field(ge=0, le=1)]
MaxTokens = Annotated[int, Field(ge=128, le=8192)]
ModelName = Annotated[str, Field(max_length=100)]


class ToolOut(BaseModel):
    name: str
    label: str
    description: str
    enabled: bool


class SettingsOut(BaseModel):
    # The model in use: the Student's choice, else the one set in the environment.
    tutor_model: str
    temperature: float
    max_tokens: int
    tools: list[ToolOut]
    show_usage: bool
    # Fixed once Notes exist, because changing it means embedding everything again.
    embedding_model: str
    embedding_dimensions: int
    embedding_locked: bool
    # The Student's Daily limit in dollars (0: no limit), the most it can be set to, and
    # what they have spent today.
    daily_limit_usd: float
    max_daily_limit_usd: float
    spent_today_usd: float


class SettingsIn(BaseModel):
    """Only what is sent changes. An empty model name goes back to the default."""

    tutor_model: ModelName | None = None
    temperature: Temperature | None = None
    max_tokens: MaxTokens | None = None
    # Tool name -> on or off.
    tools: dict[str, bool] | None = None
    show_usage: bool | None = None
    # Lower than the environment's limit; `422 limit_too_high` otherwise.
    daily_limit_usd: Annotated[float, Field(gt=0)] | None = None


class ModelOut(BaseModel):
    id: str
    name: str
    description: str
    # Dollars per token; null when OpenRouter does not list one.
    prompt: float | None
    completion: float | None
    # Whether the model uses a temperature; null when OpenRouter could not be asked.
    supports_temperature: bool | None


class UsageItem(BaseModel):
    """One Model call from the ledger."""

    id: str
    created_at: datetime
    purpose: str
    model: str
    tokens_in: int
    tokens_out: int
    # Dollars; null when OpenRouter sent no cost and the model's price is not known.
    cost_usd: float | None
    # True when `cost_usd` is tokens times the list price, not OpenRouter's own figure.
    cost_estimated: bool
    latency_ms: int
    status: str


class ContextOut(BaseModel):
    """How full the model's context window is for the Student's latest chat."""

    model: str
    window_tokens: int
    # An estimate of what the next question would send: the summary and the messages it
    # does not cover.
    used_tokens: int
    # Above this, the older messages are replaced by a summary.
    threshold_tokens: int
    summarised: bool


class UsageOut(BaseModel):
    # Cost of every call counted, not only the ones listed.
    total_usd: float
    calls: int
    # What the Student has spent since midnight UTC, against the Daily limit (0: none).
    today_usd: float
    daily_limit_usd: float
    resets_at: datetime
    # Null before the Student has chatted.
    context: ContextOut | None
    items: list[UsageItem]

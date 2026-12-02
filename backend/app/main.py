import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.checkpointer import close_checkpointer, get_checkpointer
from app.conflicts.router import router as conflicts_router
from app.db import engine
from app.documents.router import router as documents_router
from app.errors import install_error_handlers
from app.feedback.router import router as feedback_router
from app.flashcards.router import router as flashcards_router
from app.jobs.router import router as jobs_router
from app.learned.router import router as learned_router
from app.library.router import router as library_router
from app.onboarding.router import router as onboarding_router
from app.openapi import build_openapi
from app.profile.router import router as profile_router
from app.settings.router import router as settings_router
from app.spaces.router import router as spaces_router
from app.study.router import router as study_router
from app.topics.router import router as topics_router
from app.tracing import run_trace_check

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Off the event loop so a slow LangSmith call cannot delay startup.
    asyncio.get_running_loop().run_in_executor(None, run_trace_check)
    # Creates the checkpoint tables before any request holds a transaction open.
    get_checkpointer()
    yield
    close_checkpointer()
    engine.dispose()


app = FastAPI(title="Jimmy", lifespan=lifespan)
app.openapi = lambda: build_openapi(app)  # type: ignore[method-assign]
install_error_handlers(app)
app.include_router(auth_router)
app.include_router(onboarding_router)
app.include_router(spaces_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(topics_router)
app.include_router(library_router)
app.include_router(learned_router)
app.include_router(conflicts_router)
app.include_router(study_router)
app.include_router(flashcards_router)
app.include_router(profile_router)
app.include_router(feedback_router)
app.include_router(settings_router)
app.include_router(jobs_router)


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse({"status": "degraded", "database": "down"}, status_code=503)
    return {"status": "ok", "database": "ok"}

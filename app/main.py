from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.voice import router as voice_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import create_database
from app.persistence.calls import CallPersistenceRepository


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Own SQLAlchemy database infrastructure for the FastAPI process."""

    settings = get_settings()
    engine = None
    application.state.persistence = None

    if settings.database_url is not None:
        engine, sessions = create_database(settings)
        application.state.persistence = CallPersistenceRepository(sessions)

    try:
        yield
    finally:
        if engine is not None:
            await engine.dispose()


def create_app() -> FastAPI:
    """Create the FastAPI application."""

    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title="Guest2Book Voice AI",
        description="Voice-first hospitality enquiry and reservation assistance.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.include_router(health_router)
    application.include_router(voice_router)

    return application


app = create_app()

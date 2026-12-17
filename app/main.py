from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.voice import router as voice_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.persistence.calls import CallPersistenceRepository


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Own the database pool for the lifetime of the FastAPI process."""

    settings = get_settings()
    pool = None
    application.state.persistence = None

    if settings.supabase_db_url is not None:
        import asyncpg

        pool = await asyncpg.create_pool(
            dsn=settings.supabase_db_url.get_secret_value(),
            min_size=1,
            max_size=5,
            command_timeout=10,
            ssl="require",
        )
        application.state.persistence = CallPersistenceRepository(pool)

    try:
        yield
    finally:
        if pool is not None:
            await pool.close()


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

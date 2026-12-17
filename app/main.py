from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.voice import router as voice_router
from app.core.config import get_settings
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    """Create the FastAPI application."""

    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title="Guest2Book Voice AI",
        description="Voice-first hospitality enquiry and reservation assistance.",
        version="0.1.0",
    )
    application.include_router(health_router)
    application.include_router(voice_router)

    return application


app = create_app()

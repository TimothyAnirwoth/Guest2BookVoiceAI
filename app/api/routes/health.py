from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return process health without exposing dependency credentials."""

    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="guest2book-voice-ai",
        environment=settings.app_env,
    )

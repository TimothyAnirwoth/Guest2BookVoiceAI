from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_phone_number: str | None = None
    twilio_voice_public_url: str | None = None
    twilio_webhook_validate: bool = True

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    voice_response_max_tokens: int = Field(default=180, ge=32, le=512)
    voice_temperature: float = Field(default=0.4, ge=0.0, le=1.0)
    voice_max_history_messages: int = Field(default=12, ge=2, le=40)

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    default_property_id: str | None = None
    hotel_display_name: str = "K Hotels"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

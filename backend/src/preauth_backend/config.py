"""Settings, read from environment variables (see .env.example at the repo root)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    environment: str = "local"
    database_url: str = "sqlite:///./preauth.db"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"
    # Green-lane cases still need one human click unless this is switched on.
    auto_approve_green_lane: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

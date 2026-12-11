"""Settings, read from environment variables (see .env.example at the repo root)."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    environment: str = "local"
    database_url: str = "sqlite:///./var/preauth.db"
    # "local" keeps uploads in storage_dir; "database" keeps them in the database.
    storage_backend: str = "local"
    storage_dir: Path = Path("var/storage")
    reference_dir: Path = REPO_ROOT / "data" / "reference"

    # "dev" trusts an X-Dev-User header and is refused outside local/test.
    # Real sign-in (Supabase JWT) replaces it in Phase 6.
    # "token" checks a signed sign-in token (see auth.py) and is the mode to deploy with.
    auth_mode: str = "dev"
    auth_jwt_secret: str = ""
    auth_jwt_audience: str = "authenticated"
    # Synthetic demo accounts only. Configure distinct secrets on the server.
    demo_sign_in: bool = False
    demo_token_hours: int = 8
    demo_officer_password: SecretStr = SecretStr("")
    demo_supervisor_password: SecretStr = SecretStr("")
    demo_admin_password: SecretStr = SecretStr("")
    demo_desk_password: SecretStr = SecretStr("")

    # Logs as one JSON object per line (for a collector) instead of plain text.
    log_json: bool = False
    # Unhandled errors go to Sentry when set. Off when empty.
    sentry_dsn: str = ""

    # Uploads
    max_upload_mb: int = 15
    max_files_per_upload: int = 40

    # Decision deadlines, counted from the time a submission is received.
    pre_auth_deadline_minutes: int = 60
    discharge_deadline_minutes: int = 180

    # Background jobs
    job_max_attempts: int = 3
    job_stale_after_minutes: int = 10

    # Explicit opt-in: hosted vision receives page images. Synthetic documents only.
    synthetic_vision_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-lite-latest"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"  # used when the first is busy
    # Evaluation only: keep model answers on disk so re-runs cost no quota. Off when empty.
    vision_cache_dir: Path | None = None
    # Never call the hosted model; use saved answers or report the page as unread.
    vision_saved_answers_only: bool = False
    # Most pages sent to the hosted model in any 24 hours, to protect a shared quota on a
    # public demo. Saved answers do not count. 0 means no limit.
    max_model_pages_per_day: int = 0
    # Green-lane cases still need one human click unless this is switched on.
    auto_approve_green_lane: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

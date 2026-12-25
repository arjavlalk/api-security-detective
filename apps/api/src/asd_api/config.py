"""Application settings for the API Security Detective backend."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven configuration for asd-api."""

    model_config = SettingsConfigDict(env_prefix="ASD_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./asd_dev.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = ""
    encryption_key: str = ""
    cors_origins: list[str] = ["http://localhost:3000"]
    max_jobs_per_user_daily: int = 50
    allow_private_targets: bool = False
    session_ttl_minutes: int = 120
    auth_rate_limit_max_attempts: int = 10
    auth_rate_limit_window_seconds: int = 60
    global_rate_limit_max_requests: int = 120
    global_rate_limit_window_seconds: int = 60
    max_request_body_bytes: int = 6 * 1024 * 1024
    google_client_id: str = ""
    allow_password_auth: bool = False


settings = Settings()

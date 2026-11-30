"""Application configuration, loaded from environment variables (or local `.env`).

Nothing secret is hard-coded here — Docker Compose injects the values from the
git-ignored `.env` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Celestial Classifier"

    # --- Database -----------------------------------------------------------
    postgres_user: str = "celestial"
    postgres_password: str = Field(default="celestial", repr=False)
    postgres_db: str = "celestial_db"
    db_host: str = "db"
    db_port: int = 5432

    # --- Authentication / JWT -----------------------------------------------
    jwt_secret_key: str = Field(
        default="dev-celestial-jwt-secret-change-in-production-32bytes",
        repr=False,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    jwt_refresh_token_expire_days: int = Field(default=7, ge=1, le=90)

    # --- CORS ---------------------------------------------------------------
    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )

    # --- Classifier ---------------------------------------------------------
    classifier_mode: Literal["auto", "gemini", "mock"] = "auto"
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"

    # --- Misc ---------------------------------------------------------------
    max_upload_mb: int = Field(default=5, ge=1, le=20)
    log_level: str = "info"

    @property
    def database_url(self) -> URL:
        # URL.create safely escapes special characters in the password.
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.db_host,
            port=self.db_port,
            database=self.postgres_db,
        )

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

"""Application configuration loaded from environment variables (.env)."""

from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "RESCUE360 API"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Defaults to local SQLite file if DATABASE_URL is not set in .env.
    # For Neon PostgreSQL, set DATABASE_URL=postgresql+psycopg2://...?sslmode=require
    DATABASE_URL: str = "sqlite:///./rescue360_dev.db"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            url = value.strip()
            if url.startswith("postgres://"):
                return "postgresql+psycopg2://" + url[len("postgres://") :]
            if url.startswith("postgresql://"):
                return "postgresql+psycopg2://" + url[len("postgresql://") :]
            return url
        return value

    JWT_SECRET_KEY: str = "unsafe-dev-fallback-change-in-env"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()

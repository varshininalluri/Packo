from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PackSense AI — Intelligent Food Packaging Recommendation System"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # PostgreSQL is the primary target DB; SQLite URL is supported for zero-config local dev/testing.
    DATABASE_URL: str = "sqlite:///./food_packaging_ai.db"

    SECRET_KEY: str = "dev-only-secret-key-change-in-production-packsense-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DEFAULT_ADMIN_EMAIL: str = "admin@packsense.ai"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@PackSense2026!"
    DEFAULT_DEMO_USER_EMAIL: str = "researcher@packsense.ai"
    DEFAULT_DEMO_USER_PASSWORD: str = "User@PackSense2026!"

    REPORTS_DIR: str = "./generated_reports"
    ML_MODELS_DIR: str = "./ml_artifacts"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def reports_path(self) -> Path:
        p = Path(self.REPORTS_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def ml_models_path(self) -> Path:
        p = Path(self.ML_MODELS_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

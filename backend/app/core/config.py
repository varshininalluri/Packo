from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Known public defaults, example strings, and placeholders that must NEVER be accepted.
FORBIDDEN_SECRET_KEYS = {
    "dev-only-secret-key-change-in-production-packsense-2026",
    "change-this-to-a-long-random-secret-key-min-32-chars",
    "replace-with-a-random-secret-key-at-least-32-characters",
    "changeme",
    "secret",
    "secretkey",
}
FORBIDDEN_SECRET_SUBSTRINGS = (
    "change-this",
    "change_this",
    "replace-with",
    "replace_with",
    "changeme",
    "dev-only-secret",
    "packsense-2026",
    "your-secret",
    "your_secret",
)

FORBIDDEN_ADMIN_PASSWORDS = {
    "admin@packsense2026!",
    "user@packsense2026!",
    "admin",
    "password",
    "password123",
    "changeme",
    "admin123456!",
}
FORBIDDEN_PASSWORD_SUBSTRINGS = (
    "replace-with",
    "replace_with",
    "change-this",
    "change_this",
    "changeme",
    "packsense2026",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Packo — Intelligent Food Packaging Recommendation System"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # PostgreSQL is the primary target DB; SQLite URL is supported for zero-config local dev/testing.
    DATABASE_URL: str = "sqlite:///./food_packaging_ai.db"

    # Must be provided via environment or private backend/.env (no insecure public defaults).
    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DEFAULT_ADMIN_EMAIL: str = "admin@packsense.ai"
    DEFAULT_ADMIN_PASSWORD: str = ""
    # Demo researcher account is seeded ONLY when ENVIRONMENT=development and password is provided.
    DEFAULT_DEMO_USER_EMAIL: str = ""
    DEFAULT_DEMO_USER_PASSWORD: str = ""

    # Rate limiting (per client IP, sliding window in seconds)
    LOGIN_RATE_LIMIT_MAX: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60
    REGISTER_RATE_LIMIT_MAX: int = 5
    REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Optional AI assistant (form extraction only; app works normally without a key)
    GEMMA_API_KEY: str = ""
    GEMMA_MODEL: str = "gemini-3.1-flash-lite"
    GEMMA_FALLBACK_MODEL: str = "gemma-4-26b-a4b-it"
    GEMMA_API_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    GEMMA_TIMEOUT_SECONDS: float = 20.0
    GEMMA_TOTAL_DEADLINE_SECONDS: float = 45.0
    GEMMA_MAX_RETRIES_PER_MODEL: int = 1
    GEMMA_BACKOFF_BASE_SECONDS: float = 1.0
    GEMMA_BACKOFF_MAX_SECONDS: float = 4.0
    GEMMA_THINKING_LEVEL: str = "minimal"
    AI_RATE_LIMIT_MAX: int = 15
    AI_RATE_LIMIT_WINDOW_SECONDS: int = 60

    REPORTS_DIR: str = "./generated_reports"
    ML_MODELS_DIR: str = "./ml_artifacts"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in {"development", "dev", "local"}

    @model_validator(mode="after")
    def validate_required_secrets(self) -> "Settings":
        secret = (self.SECRET_KEY or "").strip()
        secret_l = secret.lower()
        if len(secret) < 32:
            raise ValueError(
                "SECRET_KEY must be set via environment/.env and be at least 32 characters long."
            )
        if secret_l in FORBIDDEN_SECRET_KEYS or any(sub in secret_l for sub in FORBIDDEN_SECRET_SUBSTRINGS):
            raise ValueError(
                "SECRET_KEY matches a known public default or placeholder. Generate a unique random secret."
            )

        admin_pw = (self.DEFAULT_ADMIN_PASSWORD or "").strip()
        admin_pw_l = admin_pw.lower()
        if len(admin_pw) < 12:
            raise ValueError(
                "DEFAULT_ADMIN_PASSWORD must be set via environment/.env and be at least 12 characters long."
            )
        if admin_pw_l in FORBIDDEN_ADMIN_PASSWORDS or any(
            sub in admin_pw_l for sub in FORBIDDEN_PASSWORD_SUBSTRINGS
        ):
            raise ValueError(
                "DEFAULT_ADMIN_PASSWORD matches a known public default or placeholder. Choose a private password."
            )

        return self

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

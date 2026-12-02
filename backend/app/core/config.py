import os
import sys
from typing import List
from pathlib import Path
from dotenv import load_dotenv

# Search for .env in current dir, backend dir, or parent dirs
_current_dir = Path(__file__).resolve().parent
_backend_dir = _current_dir.parent.parent
_root_dir = _backend_dir.parent

if "pytest" not in sys.modules and not os.environ.get("PYTEST_CURRENT_TEST") and os.environ.get("TESTING") != "1":
    for _env_path in [_backend_dir / ".env", _root_dir / ".env", Path(".env")]:
        if _env_path.exists():
            load_dotenv(dotenv_path=_env_path, override=True)

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field, model_validator

_DEV_SECRET_KEY_FALLBACK = "stocksense-super-secret-key-change-in-production-min-32-chars-long"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    APP_NAME: str = "StockSense"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # Security & Tokens
    SECRET_KEY: str = _DEV_SECRET_KEY_FALLBACK
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database: Supports SQLite (local fallback) and PostgreSQL / Neon Serverless
    DATABASE_URL: str = "sqlite:///./stocksense.db"
    DATABASE_ECHO: bool = False

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174,http://localhost:3000,http://127.0.0.1:3000"

    # Default Business Settings
    DEFAULT_STORE_NAME: str = "StockSense Central Supermarket"
    DEFAULT_CURRENCY: str = "USD"
    DEFAULT_TAX_RATE: float = 0.08
    FRONTEND_BASE_URL: str = "http://localhost:5175"

    # Optional Email / SMTP Settings (supports SMTP_USERNAME in Render or SMTP_USER locally)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = Field(
        default="",
        validation_alias=AliasChoices("SMTP_USERNAME", "SMTP_USER"),
    )
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    # Configurable AI Copilot LLM Provider (optional; defaults to deterministic local DB engine)
    AI_PROVIDER: str = "local"  # local | groq | gemini
    AI_API_KEY: str = ""
    AI_MODEL: str = ""
    AI_TEMPERATURE: float = 0.2
    AI_TIMEOUT_SECONDS: float = 20.0

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.APP_ENV.strip().lower() == "production":
            key = (self.SECRET_KEY or "").strip()
            if not key or key == _DEV_SECRET_KEY_FALLBACK or len(key) < 32:
                raise ValueError(
                    "Production environment requires a secure SECRET_KEY (>= 32 chars) "
                    "and cannot use the development fallback."
                )
        return self

    @property
    def cors_origins(self) -> List[str]:
        if isinstance(self.ALLOWED_ORIGINS, str):
            origins = [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]
            if self.APP_ENV.strip().lower() == "production":
                return [origin for origin in origins if origin != "*"]
            return origins
        return [] if self.APP_ENV.strip().lower() == "production" else ["*"]


settings = Settings()

"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
import secrets
from typing import Any, List
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _ephemeral_dev_secret() -> str:
    """Generate a non-hardcoded CSPRNG secret when running locally without .env."""
    return secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Typed environment-driven application settings."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "QUIZVERSE"
    APP_ENV: str = "development"
    DEBUG: bool = False

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_flag(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in {"1", "true", "yes", "on"}
        return False
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    FRONTEND_ORIGIN: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    CORS_ORIGIN_REGEX: str = ""

    # MongoDB
    MONGODB_URI: str = "mongodb://127.0.0.1:27017"
    MONGODB_DB_NAME: str = "quizverse"

    # Security & Auth
    JWT_SECRET_KEY: str = Field(default_factory=_ephemeral_dev_secret)
    JWT_REFRESH_SECRET_KEY: str = Field(default_factory=_ephemeral_dev_secret)
    CSRF_SECRET_KEY: str = Field(default_factory=_ephemeral_dev_secret)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 15
    REQUIRE_EMAIL_VERIFICATION: bool = True

    # Email
    EMAIL_TRANSPORT: str = "local_outbox"
    EMAIL_FROM: str = "no-reply@quizverse.app"
    FROM_EMAIL: str = ""
    ADMIN_EMAIL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_SECURITY: str = "starttls"
    SMTP_USERNAME: str = ""
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True

    @property
    def effective_from_email(self) -> str:
        return (self.FROM_EMAIL or self.EMAIL_FROM).strip()

    @property
    def effective_smtp_user(self) -> str:
        return (self.SMTP_USER or self.SMTP_USERNAME).strip()

    @property
    def effective_admin_email(self) -> str:
        return self.ADMIN_EMAIL.strip()

    # Computer Vision
    CV_SERVICE_MODE: str = "embedded"
    CV_SERVICE_URL: str = "http://127.0.0.1:8001"
    CV_SERVICE_API_KEY: str = Field(default_factory=_ephemeral_dev_secret)
    YOLO_ENABLED: bool = False
    YOLO_MODEL_PATH: str = "yolov8n.pt"
    YOLO_CONFIDENCE_THRESHOLD: float = 0.55
    PROCTORING_STORE_SNAPSHOTS: bool = False
    PROCTORING_SNAPSHOT_RETENTION_HOURS: int = 24

    # Question Acquisition
    OPENTDB_ENABLED: bool = True
    AI_QUESTION_GEN_ENABLED: bool = False
    AI_PROVIDER_API_KEY: str = ""
    AI_PROVIDER_BASE_URL: str = ""

    # Rate Limiting & Body Size Guards
    RATE_LIMIT_DEFAULT: int = 180
    RATE_LIMIT_AUTH: int = 20
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    MAX_JSON_BODY_BYTES: int = 2 * 1024 * 1024
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024

    @field_validator("RATE_LIMIT_DEFAULT", "RATE_LIMIT_AUTH", mode="before")
    @classmethod
    def parse_rate_limit(cls, v: Any) -> int:
        if isinstance(v, int):
            return v
        if isinstance(v, str):
            head = v.strip().split("/", 1)[0]
            return int(head)
        return int(v)

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_ORIGIN.strip() and self.FRONTEND_ORIGIN.strip() not in origins:
            origins.append(self.FRONTEND_ORIGIN.strip())
        if self.FRONTEND_URL.strip() and self.FRONTEND_URL.strip() not in origins:
            origins.append(self.FRONTEND_URL.strip())
        return origins

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.APP_ENV.lower() == "production":
            for field_name in ("JWT_SECRET_KEY", "JWT_REFRESH_SECRET_KEY", "CSRF_SECRET_KEY"):
                val = getattr(self, field_name)
                if len(val) < 32 or "CHANGE_ME" in val:
                    raise ValueError(f"{field_name} must be explicitly set to a strong secret in production")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be true in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

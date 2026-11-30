"""Application settings: the only place configuration is read from the environment."""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthMode(StrEnum):
    """How bearer tokens are verified."""

    DEV = "dev"
    IDENTITY_PLATFORM = "identity_platform"


class StoreBackend(StrEnum):
    """Where products, assessments and audit events are persisted."""

    MEMORY = "memory"
    FIRESTORE = "firestore"


class BlobBackend(StrEnum):
    """Where uploaded files are kept."""

    MEMORY = "memory"
    GCS = "gcs"


class AiBackend(StrEnum):
    """Which model answers the AI endpoints."""

    FAKE = "fake"
    VERTEX = "vertex"


class Settings(BaseSettings):
    """Typed, validated settings loaded once at start-up."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
        frozen=True,
    )

    SERVICE_NAME: str = "fta-service"
    ENVIRONMENT: str = "local"
    GIT_SHA: str = "unknown"
    BUILD_TIME: str = "unknown"
    LOG_LEVEL: str = "INFO"
    PORT: int = Field(default=8080, ge=1, le=65535)

    AUTH_MODE: AuthMode = AuthMode.DEV
    GCP_PROJECT_ID: str = ""
    STORE_BACKEND: StoreBackend = StoreBackend.MEMORY
    BLOB_BACKEND: BlobBackend = BlobBackend.MEMORY
    GCS_BUCKET: str = ""

    AI_BACKEND: AiBackend = AiBackend.FAKE
    VERTEX_LOCATION: str = "global"
    VERTEX_MODEL_ID: str = "gemini-3.8-flash"
    AI_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=60)
    HS_CONFIDENCE_THRESHOLD: float = Field(default=0.7, ge=0, le=1)

    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173"]
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, ge=1)
    RATE_LIMIT_BURST: int = Field(default=10, ge=1)
    MAX_JSON_BYTES: int = Field(default=1_048_576, ge=1024)
    MAX_UPLOAD_BYTES: int = Field(default=10_485_760, ge=1024)
    IDEMPOTENCY_TTL_HOURS: int = Field(default=24, ge=1)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance.

    Returns:
        The settings, built from the environment on first call.
    """
    return Settings()


settings: Settings = get_settings()

"""Application settings, loaded from environment variables (12-factor style)."""

import os
from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Header values that are never echoed back or logged.
DEFAULT_REDACTED_HEADERS = frozenset(
    {"authorization", "proxy-authorization", "cookie", "x-serverless-authorization"}
)


class Settings(BaseSettings):
    """All runtime configuration. Cloud Run injects K_SERVICE, K_REVISION and PORT."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        frozen=True,
        populate_by_name=True,
    )

    # Identity: who is answering. Lets you see which service/revision/region the LB picked.
    service_name: str = Field(
        default="echo-local", validation_alias=AliasChoices("K_SERVICE", "SERVICE_NAME")
    )
    revision: str = Field(default="local", validation_alias=AliasChoices("K_REVISION", "REVISION"))
    region: str | None = Field(default=None, validation_alias=AliasChoices("REGION"))
    project_id: str | None = Field(
        default=None, validation_alias=AliasChoices("GOOGLE_CLOUD_PROJECT", "PROJECT_ID")
    )

    # When true, region/project are looked up from the metadata server at startup.
    use_metadata_server: bool = Field(default_factory=lambda: "K_SERVICE" in os.environ)
    metadata_timeout_seconds: float = Field(default=1.0, gt=0)

    # Build provenance: CI/CD will set these in a later step.
    git_sha: str = "unknown"
    build_time: str = "unknown"

    port: int = Field(default=8080, ge=1, le=65535)
    log_level: LogLevel = "INFO"

    # Failure simulation: fraction of requests answered with 503 (outlier detection lab).
    fail_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    max_echo_body_bytes: int = Field(default=64 * 1024, ge=0)
    redacted_headers: frozenset[str] = DEFAULT_REDACTED_HEADERS


@lru_cache
def get_settings() -> Settings:
    """Settings singleton for the running process."""
    return Settings()

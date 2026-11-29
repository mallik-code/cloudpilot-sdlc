"""Request/response models for the echo API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_DELAY_MS = 30_000
# These statuses must not carry a body, so the echo cannot return them.
BODYLESS_STATUSES = frozenset({204, 304})


class ServiceInfo(BaseModel):
    service: str
    revision: str
    region: str
    project_id: str | None


class ClientInfo(BaseModel):
    peer_ip: str | None = Field(description="TCP peer as seen by the container (a Google proxy).")
    forwarded_for: list[str] = Field(description="X-Forwarded-For chain, left to right.")
    likely_client_ip: str | None = Field(
        description=(
            "Best-effort client IP. Google LBs append '<client-ip>, <lb-ip>', so with 2+ "
            "entries it is the second-to-last. Entries further left are client-supplied "
            "and can be spoofed."
        )
    )


class BodyInfo(BaseModel):
    size_bytes: int
    truncated: bool
    content_type: str | None
    text: str


class RequestInfo(BaseModel):
    method: str
    scheme: str
    host: str | None
    path: str
    query_string: str
    query: dict[str, list[str]]
    headers: dict[str, str]
    body: BodyInfo | None


class EchoResponse(BaseModel):
    service: ServiceInfo
    client: ClientInfo
    request: RequestInfo
    received_at: datetime


class SimulationParams(BaseModel):
    """Query parameters that change how the echo answers, for LB experiments."""

    model_config = ConfigDict(extra="ignore")  # all other query params are just echoed

    status: int | None = Field(
        default=None, ge=200, le=599, description="Respond with this HTTP status."
    )
    delay_ms: int = Field(
        default=0, ge=0, le=MAX_DELAY_MS, description="Wait before answering (timeouts lab)."
    )
    cache_control: str | None = Field(
        default=None,
        max_length=200,
        pattern=r"^[A-Za-z0-9=,\- ]+$",
        description="Cache-Control to send (CDN lab), e.g. 'public, max-age=60'.",
    )

    @field_validator("status")
    @classmethod
    def _reject_bodyless(cls, value: int | None) -> int | None:
        if value in BODYLESS_STATUSES:
            raise ValueError(f"status {value} cannot carry a body")
        return value


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    revision: str


class VersionResponse(BaseModel):
    version: str
    git_sha: str
    build_time: str


class ErrorResponse(BaseModel):
    error: str
    detail: str
    trace_id: str | None = None

"""Builds the echo payload. Pure functions over the request, so they are easy to test."""

from datetime import UTC, datetime
from urllib.parse import parse_qs

from fastapi import Request

from echo_service.core.identity import ServiceIdentity
from echo_service.schemas.echo import (
    BodyInfo,
    ClientInfo,
    EchoResponse,
    RequestInfo,
    ServiceInfo,
)

REDACTED = "[redacted]"


async def read_body_capped(request: Request, limit: int) -> tuple[bytes, int]:
    """Stream the body, keeping at most `limit` bytes but counting the full size."""
    kept = bytearray()
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if len(kept) < limit:
            kept.extend(chunk[: limit - len(kept)])
    return bytes(kept), total


def parse_forwarded_for(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def likely_client_ip(chain: list[str]) -> str | None:
    if len(chain) >= 2:
        return chain[-2]
    return chain[0] if chain else None


def collect_headers(request: Request, redacted: frozenset[str]) -> dict[str, str]:
    """Header names are lower-case; repeated headers are joined with ', '."""
    result: dict[str, str] = {}
    for name, value in request.headers.items():
        shown = REDACTED if name in redacted else value
        result[name] = f"{result[name]}, {shown}" if name in result else shown
    return result


def build_body_info(body: bytes, total_size: int, content_type: str | None) -> BodyInfo | None:
    if total_size == 0:
        return None
    return BodyInfo(
        size_bytes=total_size,
        truncated=total_size > len(body),
        content_type=content_type,
        text=body.decode("utf-8", errors="replace"),
    )


def build_echo_response(
    request: Request,
    identity: ServiceIdentity,
    redacted_headers: frozenset[str],
    body: bytes,
    body_size: int,
) -> EchoResponse:
    chain = parse_forwarded_for(request.headers.get("x-forwarded-for"))
    query_string = request.url.query
    return EchoResponse(
        service=ServiceInfo(
            service=identity.service,
            revision=identity.revision,
            region=identity.region,
            project_id=identity.project_id,
        ),
        client=ClientInfo(
            peer_ip=request.client.host if request.client else None,
            forwarded_for=chain,
            likely_client_ip=likely_client_ip(chain),
        ),
        request=RequestInfo(
            method=request.method,
            # Behind an LB the container always sees http; the original scheme is in a header.
            scheme=request.headers.get("x-forwarded-proto", request.url.scheme),
            host=request.headers.get("host"),
            path=request.url.path,
            query_string=query_string,
            query=parse_qs(query_string, keep_blank_values=True),
            headers=collect_headers(request, redacted_headers),
            body=build_body_info(body, body_size, request.headers.get("content-type")),
        ),
        received_at=datetime.now(UTC),
    )

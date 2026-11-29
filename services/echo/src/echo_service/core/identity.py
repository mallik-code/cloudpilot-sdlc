"""Resolves which service/revision/region/project this instance is.

Cloud Run sets K_SERVICE and K_REVISION but not the region. Rather than passing
REGION by hand on every deploy, we ask the metadata server once at startup.
"""

import logging
from dataclasses import dataclass

import httpx

from echo_service.core.config import Settings

logger = logging.getLogger(__name__)

METADATA_BASE_URL = "http://metadata.google.internal/computeMetadata/v1"
UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ServiceIdentity:
    service: str
    revision: str
    region: str
    project_id: str | None


async def fetch_metadata(client: httpx.AsyncClient, path: str) -> str | None:
    """Read one value from the metadata server; return None when it is unavailable."""
    try:
        response = await client.get(
            f"{METADATA_BASE_URL}/{path}", headers={"Metadata-Flavor": "Google"}
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("metadata lookup failed", extra={"metadata_path": path, "error": str(exc)})
        return None
    return response.text.strip() or None


async def resolve_identity(
    settings: Settings, client: httpx.AsyncClient | None = None
) -> ServiceIdentity:
    """Combine settings with metadata-server lookups for anything not configured."""
    region, project_id = settings.region, settings.project_id

    if settings.use_metadata_server and (region is None or project_id is None):
        owns_client = client is None
        http = client or httpx.AsyncClient(timeout=settings.metadata_timeout_seconds)
        try:
            if region is None and (raw := await fetch_metadata(http, "instance/region")):
                region = raw.rsplit("/", 1)[-1]  # "projects/123/regions/us-central1"
            if project_id is None:
                project_id = await fetch_metadata(http, "project/project-id")
        finally:
            if owns_client:
                await http.aclose()

    return ServiceIdentity(
        service=settings.service_name,
        revision=settings.revision,
        region=region or UNKNOWN,
        project_id=project_id,
    )

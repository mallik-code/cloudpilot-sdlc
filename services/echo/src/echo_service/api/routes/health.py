"""Health and version endpoints.

Note: these are /health and /ready, not /healthz. Cloud Run reserves some paths that
end in "z", so a /healthz route may never reach the container.
"""

from fastapi import APIRouter

from echo_service import __version__
from echo_service.api.dependencies import IdentityDep, SettingsDep
from echo_service.schemas.echo import HealthResponse, VersionResponse

router = APIRouter(tags=["ops"])


@router.get("/health", summary="Liveness: the process is up")
async def health(identity: IdentityDep) -> HealthResponse:
    return HealthResponse(service=identity.service, revision=identity.revision)


@router.get("/ready", summary="Readiness: able to serve traffic")
async def ready(identity: IdentityDep) -> HealthResponse:
    # No dependencies yet. When the service gains a database or GitHub client,
    # check them here so the platform stops routing to an instance that can't serve.
    return HealthResponse(service=identity.service, revision=identity.revision)


@router.get("/version", summary="Build provenance (set by CI/CD)")
async def version(settings: SettingsDep) -> VersionResponse:
    return VersionResponse(
        version=__version__, git_sha=settings.git_sha, build_time=settings.build_time
    )

"""GET /healthz and GET /version: liveness and build provenance (not in OpenAPI)."""

from app.core.config import Settings
from app.core.service_locator import service_locator


def health_get() -> dict[str, str]:
    """Report that the process is up.

    Returns:
        ``{"status": "ok"}``.
    """
    return {"status": "ok"}


def version_get() -> dict[str, str]:
    """Report the running build, used by the deploy smoke test.

    Returns:
        Service name, git commit and build time.
    """
    settings = service_locator.get(Settings)
    return {
        "service": settings.SERVICE_NAME,
        "git_sha": settings.GIT_SHA,
        "build_time": settings.BUILD_TIME,
        "environment": settings.ENVIRONMENT,
    }

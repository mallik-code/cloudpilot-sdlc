"""GET /v1/me: the signed-in exporter's profile."""

from app.core.auth import ExporterDep
from app.core.envelope import ok
from app.core.service_locator import service_locator
from app.exceptions.exception_handlers import handle_domain_exceptions
from app.models.api import ExporterView
from app.models.common import Envelope
from app.services.exporter_service import ExporterService
from app.services.mappers import exporter_view


@handle_domain_exceptions
def exporter_get(exporter: ExporterDep) -> Envelope[ExporterView]:
    """Return the caller's exporter profile, creating it on first sign-in.

    ## Business Rules
    - One exporter account per signed-in user; the id comes from the token.

    ## Error Scenarios
    - 401 UNAUTHENTICATED: missing or invalid token.

    ## Example Usage
    ```
    curl {{fta_svc_domain}}/v1/me -H "Authorization: Bearer {{id_token}}"
    ```
    """
    exporter_service = service_locator.get(ExporterService)
    profile = exporter_service.get_profile(exporter)
    return ok(exporter_view(profile, exporter.email))

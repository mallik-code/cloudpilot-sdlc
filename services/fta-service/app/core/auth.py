"""Bearer-token verification. The exporter id always comes from a verified token."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from typing import Annotated, Any, Protocol

import requests
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth import exceptions as google_auth_exceptions
from google.auth import jwt

from app.core.service_locator import service_locator
from app.exceptions.exceptions import AuthenticationError
from app.models.domain import ExporterContext

logger = logging.getLogger(__name__)

CERTS_URL = (
    "https://www.googleapis.com/robot/v1/metadata/x509/"
    "securetoken@system.gserviceaccount.com"
)
ISSUER_PREFIX = "https://securetoken.google.com/"
DEV_TOKEN_PREFIX = "dev:"  # noqa: S105 - a prefix, not a secret
_DEFAULT_CERT_TTL = 3600
_CLOCK_SKEW_SECONDS = 30
_HTTP_TIMEOUT = (5, 10)

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    bearerFormat="JWT",
    description="Identity Platform ID token",
)


class TokenVerifier(Protocol):
    """Turns a bearer token into the caller's identity."""

    def verify(self, token: str) -> ExporterContext:
        """Return the caller, or raise AuthenticationError."""
        ...


def _unauthenticated(reason: str) -> AuthenticationError:
    return AuthenticationError(reason, "UNAUTHENTICATED")


class DevTokenVerifier:
    """Local-only verifier: accepts ``dev:<email>``. Never enabled in Cloud Run."""

    def verify(self, token: str) -> ExporterContext:
        """Derive a stable exporter id from the email in a dev token.

        Args:
            token: ``dev:<email>``.

        Returns:
            The caller.

        Raises:
            AuthenticationError: If the token is not a dev token.
        """
        email = token.removeprefix(DEV_TOKEN_PREFIX).strip().lower()
        if not token.startswith(DEV_TOKEN_PREFIX) or "@" not in email:
            raise _unauthenticated("Not a dev token")
        digest = hashlib.sha256(email.encode()).hexdigest()[:24]
        return ExporterContext(exporter_id=f"dev-{digest}", email=email)


class IdentityPlatformVerifier:
    """Verifies Identity Platform (Firebase Auth) ID tokens offline."""

    def __init__(
        self, project_id: str, session: requests.Session | None = None
    ) -> None:
        self._project_id = project_id
        self._session = session or requests.Session()
        self._certs: dict[str, str] = {}
        self._certs_expire_at = 0.0
        self._lock = threading.Lock()

    def verify(self, token: str) -> ExporterContext:
        """Check signature, audience, issuer and expiry; return the caller.

        Args:
            token: The ID token.

        Returns:
            The caller.

        Raises:
            AuthenticationError: If the token is invalid or expired.
        """
        try:
            claims: dict[str, Any] = jwt.decode(  # type: ignore[no-untyped-call]
                token,
                certs=self._get_certs(),
                audience=self._project_id,
                clock_skew_in_seconds=_CLOCK_SKEW_SECONDS,
            )
        except (ValueError, google_auth_exceptions.GoogleAuthError) as error:
            logger.warning("ID token rejected", extra={"reason": type(error).__name__})
            raise _unauthenticated("Invalid ID token") from error
        if claims.get("iss") != f"{ISSUER_PREFIX}{self._project_id}":
            raise _unauthenticated("Wrong issuer")
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise _unauthenticated("Missing subject")
        email = claims.get("email")
        return ExporterContext(
            exporter_id=subject, email=email if isinstance(email, str) else None
        )

    def _get_certs(self) -> dict[str, str]:
        with self._lock:
            if self._certs and time.monotonic() < self._certs_expire_at:
                return self._certs
            try:
                response = self._session.get(CERTS_URL, timeout=_HTTP_TIMEOUT)
                response.raise_for_status()
                certs = response.json()
            except (requests.RequestException, ValueError) as error:
                logger.error("Could not fetch token certificates", exc_info=True)
                raise _unauthenticated("Certificates unavailable") from error
            self._certs = certs
            self._certs_expire_at = time.monotonic() + _max_age(response.headers)
            return self._certs


def _max_age(headers: Any) -> int:
    for part in str(headers.get("Cache-Control", "")).split(","):
        name, _, value = part.strip().partition("=")
        if name == "max-age" and value.isdigit():
            return int(value)
    return _DEFAULT_CERT_TTL


def get_exporter_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> ExporterContext:
    """FastAPI dependency: verify the bearer token and return the caller.

    Args:
        credentials: Parsed ``Authorization: Bearer`` header, if present.

    Returns:
        The verified caller.

    Raises:
        AuthenticationError: If the header is missing or the token is invalid.
    """
    if credentials is None or not credentials.credentials:
        raise _unauthenticated("Missing bearer token")
    verifier: TokenVerifier = service_locator.get(TokenVerifier)  # type: ignore[type-abstract]
    return verifier.verify(credentials.credentials)


ExporterDep = Annotated[ExporterContext, Depends(get_exporter_context)]

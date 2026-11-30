"""Token verification and settings validation."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
import requests
from pydantic import ValidationError

from app.core.auth import DevTokenVerifier, IdentityPlatformVerifier
from app.core.config import AuthMode, Settings
from app.exceptions.exceptions import AuthenticationError

pytestmark = pytest.mark.unit
PROJECT = "demo-project"


def _session(max_age: str = "max-age=120") -> MagicMock:
    session = MagicMock(spec=requests.Session)
    response = MagicMock()
    response.json.return_value = {"kid1": "cert"}
    response.headers = {"Cache-Control": f"public, {max_age}"}
    session.get.return_value = response
    return session


def _claims(**overrides: Any) -> dict[str, Any]:
    return {
        "iss": f"https://securetoken.google.com/{PROJECT}",
        "sub": "user-123",
        "email": "asha@example.com",
        **overrides,
    }


def test_dev_verifier_accepts_only_dev_tokens() -> None:
    verifier = DevTokenVerifier()
    first = verifier.verify("dev:Asha@Example.com")
    assert first.email == "asha@example.com"
    assert first.exporter_id == verifier.verify("dev:asha@example.com").exporter_id
    for token in ("asha@example.com", "dev:nobody"):
        with pytest.raises(AuthenticationError):
            verifier.verify(token)


def test_identity_platform_valid_token_and_cert_cache() -> None:
    session = _session()
    verifier = IdentityPlatformVerifier(PROJECT, session)
    with patch("app.core.auth.jwt.decode", return_value=_claims()) as decode:
        ctx = verifier.verify("token")
        verifier.verify("token")
    assert ctx.exporter_id == "user-123"
    assert ctx.email == "asha@example.com"
    assert session.get.call_count == 1
    assert decode.call_args.kwargs["audience"] == PROJECT


@pytest.mark.parametrize(
    "claims",
    [
        _claims(iss="https://securetoken.google.com/other"),
        _claims(sub=""),
        _claims(sub=None),
    ],
)
def test_identity_platform_rejects_bad_claims(claims: dict[str, Any]) -> None:
    verifier = IdentityPlatformVerifier(PROJECT, _session())
    with (
        patch("app.core.auth.jwt.decode", return_value=claims),
        pytest.raises(AuthenticationError),
    ):
        verifier.verify("token")


def test_identity_platform_rejects_bad_signature_and_cert_outage() -> None:
    verifier = IdentityPlatformVerifier(PROJECT, _session(max_age="no-cache"))
    with (
        patch("app.core.auth.jwt.decode", side_effect=ValueError("bad sig")),
        pytest.raises(AuthenticationError),
    ):
        verifier.verify("token")
    broken = _session()
    broken.get.side_effect = requests.ConnectionError("down")
    with pytest.raises(AuthenticationError):
        IdentityPlatformVerifier(PROJECT, broken).verify("token")


def test_settings_defaults_types_and_extras(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "identity_platform")
    monkeypatch.setenv("SOMETHING_ELSE", "ignored")
    settings = Settings()
    assert settings.AUTH_MODE is AuthMode.IDENTITY_PLATFORM
    assert settings.HS_CONFIDENCE_THRESHOLD == 0.7
    assert not hasattr(settings, "SOMETHING_ELSE")
    monkeypatch.setenv("HS_CONFIDENCE_THRESHOLD", "2")
    with pytest.raises(ValidationError):
        Settings()

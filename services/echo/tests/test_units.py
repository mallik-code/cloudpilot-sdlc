"""Unit tests for pure helpers: simulation, trace parsing, log format, identity, config."""

import json
import logging
import sys

import httpx
import pytest

from echo_service.core.config import Settings
from echo_service.core.identity import resolve_identity
from echo_service.core.logging import (
    CloudLoggingFormatter,
    TraceContext,
    configure_logging,
    parse_trace_headers,
    trace_context,
)
from echo_service.services.echo import likely_client_ip, parse_forwarded_for
from echo_service.services.simulation import should_fail
from tests.conftest import MakeSettings

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"


# ---------------------------------------------------------------- simulation
@pytest.mark.parametrize(
    ("fail_rate", "roll", "expected"),
    [(0.0, 0.0, False), (1.0, 0.99, True), (0.5, 0.49, True), (0.5, 0.5, False)],
)
def test_should_fail(fail_rate: float, roll: float, expected: bool) -> None:
    assert should_fail(fail_rate, roll) is expected


def test_should_fail_uses_randomness_without_roll() -> None:
    results = {should_fail(0.5) for _ in range(200)}
    assert results == {True, False}


# ---------------------------------------------------------------- forwarded-for
@pytest.mark.parametrize(
    ("header", "chain", "client_ip"),
    [
        (None, [], None),
        ("", [], None),
        ("1.1.1.1", ["1.1.1.1"], "1.1.1.1"),
        ("1.1.1.1, 2.2.2.2", ["1.1.1.1", "2.2.2.2"], "1.1.1.1"),
        (" 9.9.9.9 ,1.1.1.1, 2.2.2.2,", ["9.9.9.9", "1.1.1.1", "2.2.2.2"], "1.1.1.1"),
    ],
)
def test_forwarded_for(header: str | None, chain: list[str], client_ip: str | None) -> None:
    assert parse_forwarded_for(header) == chain
    assert likely_client_ip(chain) == client_ip


# ---------------------------------------------------------------- trace parsing
def test_traceparent_is_preferred() -> None:
    ctx = parse_trace_headers(f"00-{TRACE_ID}-00f067aa0ba902b7-01", f"{'b' * 32}/1;o=0")
    assert ctx == TraceContext(TRACE_ID, "00f067aa0ba902b7", True)


def test_cloud_trace_span_is_converted_to_hex() -> None:
    ctx = parse_trace_headers(None, f"{TRACE_ID.upper()}/255;o=0")
    assert ctx == TraceContext(TRACE_ID, "00000000000000ff", False)


def test_cloud_trace_without_span() -> None:
    assert parse_trace_headers(None, TRACE_ID) == TraceContext(TRACE_ID, None, False)


@pytest.mark.parametrize(("traceparent", "cloud"), [(None, None), ("garbage", "not-a-trace")])
def test_invalid_trace_headers(traceparent: str | None, cloud: str | None) -> None:
    assert parse_trace_headers(traceparent, cloud) is None


# ---------------------------------------------------------------- log formatting
def _format(formatter: CloudLoggingFormatter, **extra: object) -> dict[str, object]:
    record = logging.makeLogRecord({"msg": "hello %s", "args": ("world",), "levelname": "INFO"})
    for key, value in extra.items():
        setattr(record, key, value)
    result: dict[str, object] = json.loads(formatter.format(record))
    return result


def test_log_line_has_cloud_logging_trace_fields() -> None:
    token = trace_context.set(TraceContext(TRACE_ID, "00f067aa0ba902b7", True))
    try:
        entry = _format(CloudLoggingFormatter("my-project"), region="us-central1")
    finally:
        trace_context.reset(token)

    assert entry["severity"] == "INFO"
    assert entry["message"] == "hello world"
    assert entry["logging.googleapis.com/trace"] == f"projects/my-project/traces/{TRACE_ID}"
    assert entry["logging.googleapis.com/spanId"] == "00f067aa0ba902b7"
    assert entry["logging.googleapis.com/trace_sampled"] is True
    assert entry["region"] == "us-central1"


def test_log_line_without_project_keeps_plain_trace_id() -> None:
    token = trace_context.set(TraceContext(TRACE_ID, None, False))
    try:
        entry = _format(CloudLoggingFormatter(None))
    finally:
        trace_context.reset(token)

    assert entry["trace_id"] == TRACE_ID
    assert "logging.googleapis.com/trace" not in entry


def test_log_line_includes_stack_trace() -> None:
    try:
        raise ValueError("bad")
    except ValueError:
        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "failed", None, None)
        record.exc_info = sys.exc_info()
    entry = json.loads(CloudLoggingFormatter(None).format(record))

    assert "ValueError: bad" in entry["stack_trace"]


def test_configure_logging_silences_uvicorn_access_log() -> None:
    configure_logging("INFO", None)

    assert logging.getLogger("uvicorn.access").propagate is False
    assert logging.getLogger("uvicorn.error").propagate is True
    assert isinstance(logging.getLogger().handlers[0].formatter, CloudLoggingFormatter)


# ---------------------------------------------------------------- identity / metadata
def _metadata_client(responses: dict[str, str] | None) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Metadata-Flavor"] == "Google"
        if responses is None:
            raise httpx.ConnectError("no metadata server")
        key = request.url.path.removeprefix("/computeMetadata/v1/")
        return httpx.Response(200, text=responses[key]) if key in responses else httpx.Response(404)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_identity_from_metadata_server(make_settings: MakeSettings) -> None:
    settings = make_settings(region=None, project_id=None, use_metadata_server=True)
    client = _metadata_client(
        {"instance/region": "projects/123/regions/europe-west1", "project/project-id": "proj-x"}
    )

    identity = await resolve_identity(settings, client)

    assert identity.region == "europe-west1"
    assert identity.project_id == "proj-x"
    assert not client.is_closed  # an injected client belongs to the caller


async def test_identity_falls_back_when_metadata_unreachable(make_settings: MakeSettings) -> None:
    settings = make_settings(region=None, project_id=None, use_metadata_server=True)

    identity = await resolve_identity(settings, _metadata_client(None))

    assert identity.region == "unknown"
    assert identity.project_id is None


async def test_identity_skips_metadata_when_configured(make_settings: MakeSettings) -> None:
    settings = make_settings(use_metadata_server=True)
    client = _metadata_client({})  # would 404 if called

    identity = await resolve_identity(settings, client)

    assert identity.region == "test-region1"
    assert identity.project_id == "test-project"


async def test_identity_creates_and_closes_own_client(
    make_settings: MakeSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    mock = _metadata_client({"instance/region": "projects/1/regions/asia-south1"})
    monkeypatch.setattr("echo_service.core.identity.httpx.AsyncClient", lambda **_: mock)
    settings = make_settings(region=None, use_metadata_server=True)

    identity = await resolve_identity(settings)

    assert identity.region == "asia-south1"
    assert mock.is_closed


# ---------------------------------------------------------------- config from env
def test_cloud_run_env_vars_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("K_SERVICE", "svc-a")
    monkeypatch.setenv("K_REVISION", "svc-a-00042-xyz")
    monkeypatch.setenv("FAIL_RATE", "0.25")

    settings = Settings(_env_file=None)

    assert settings.service_name == "svc-a"
    assert settings.revision == "svc-a-00042-xyz"
    assert settings.fail_rate == 0.25
    assert settings.use_metadata_server is True


def test_fail_rate_out_of_range_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAIL_RATE", "1.5")
    with pytest.raises(ValueError, match="fail_rate"):
        Settings(_env_file=None)

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from echo_service.core.config import Settings
from echo_service.main import create_app

MakeSettings = Callable[..., Settings]


@pytest.fixture
def make_settings() -> MakeSettings:
    """Settings isolated from the developer's environment and .env file."""

    def _make(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "service_name": "svc-test",
            "revision": "svc-test-00001-abc",
            "region": "test-region1",
            "project_id": "test-project",
            "use_metadata_server": False,
            **overrides,
        }
        return Settings(_env_file=None, **values)

    return _make


@pytest.fixture
def settings(make_settings: MakeSettings) -> Settings:
    return make_settings()


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    # The context manager runs the lifespan, which resolves the service identity.
    with TestClient(create_app(settings)) as test_client:
        yield test_client

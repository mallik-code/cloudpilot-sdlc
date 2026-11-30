"""GCP adapters with mocked SDK clients: Firestore, Cloud Storage, Vertex AI."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from google.api_core import exceptions as gexc
from google.genai import errors as genai_errors

from app.ai.gateway import Passage
from app.ai.vertex_gateway import VertexAiGateway
from app.clients.blob_store import GcsBlobStore, MemoryBlobStore
from app.clients.firestore_store import FirestoreDocumentStore
from app.exceptions.exceptions import (
    DatabaseError,
    ResourceAlreadyExistsError,
    UpstreamServiceError,
)

pytestmark = pytest.mark.unit
PATH = ("exporters", "e1", "products", "p1")


# ---------------------------------------------------------------- Firestore
def _snapshot(data: dict[str, Any] | None) -> MagicMock:
    snap = MagicMock()
    snap.exists = data is not None
    snap.to_dict.return_value = data
    return snap


def test_firestore_get_create_set_delete() -> None:
    client = MagicMock()
    store = FirestoreDocumentStore(client)
    client.document.return_value.get.return_value = _snapshot({"a": 1})
    assert store.get(PATH) == {"a": 1}
    client.document.assert_called_with(*PATH)
    client.document.return_value.get.return_value = _snapshot(None)
    assert store.get(PATH) is None
    store.create(PATH, {"a": 1})
    store.set(PATH, {"a": 2})
    store.delete(PATH)
    client.document.return_value.create.assert_called_once_with({"a": 1})
    client.document.return_value.set.assert_called_once_with({"a": 2})


def test_firestore_maps_driver_errors() -> None:
    client = MagicMock()
    store = FirestoreDocumentStore(client)
    client.document.return_value.create.side_effect = gexc.AlreadyExists("x")
    with pytest.raises(ResourceAlreadyExistsError):
        store.create(PATH, {})
    client.document.return_value.get.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(DatabaseError):
        store.get(PATH)
    client.document.return_value.set.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(DatabaseError):
        store.set(PATH, {})
    client.document.return_value.delete.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(DatabaseError):
        store.delete(PATH)
    client.document.return_value.create.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(DatabaseError):
        store.create(PATH, {})


def test_firestore_list_and_replace_collection() -> None:
    client = MagicMock()
    store = FirestoreDocumentStore(client)
    query = client.collection.return_value
    query.where.return_value = query
    query.stream.return_value = [_snapshot({"x": 1})]
    assert store.list(("exporters", "e1", "assessments"), (("product_id", "p1"),)) == [
        {"x": 1}
    ]
    query.where.assert_called_once()
    store.replace_collection(("a", "b", "c"), {"0001": {"n": 1}})
    batch = client.batch.return_value
    batch.delete.assert_called_once()
    batch.set.assert_called_once()
    batch.commit.assert_called_once()
    query.stream.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(DatabaseError):
        store.list(("a",))
    with pytest.raises(DatabaseError):
        store.replace_collection(("a", "b", "c"), {})


# ---------------------------------------------------------------- Cloud Storage
def test_gcs_put_and_get() -> None:
    client = MagicMock()
    bucket = client.bucket.return_value
    store = GcsBlobStore(client, "bucket", timeout=5)
    store.put("worksheets/x.pdf", b"pdf", "application/pdf")
    bucket.blob.return_value.upload_from_string.assert_called_once_with(
        b"pdf", content_type="application/pdf", timeout=5
    )
    bucket.get_blob.return_value = None
    assert store.get("missing") is None
    bucket.get_blob.return_value = MagicMock(
        download_as_bytes=MagicMock(return_value=b"x")
    )
    assert store.get("there") == b"x"


def test_gcs_errors_become_upstream_errors() -> None:
    client = MagicMock()
    bucket = client.bucket.return_value
    store = GcsBlobStore(client, "bucket", timeout=5)
    bucket.blob.return_value.upload_from_string.side_effect = gexc.ServiceUnavailable(
        "x"
    )
    with pytest.raises(UpstreamServiceError):
        store.put("a", b"", "text/plain")
    bucket.get_blob.side_effect = gexc.ServiceUnavailable("x")
    with pytest.raises(UpstreamServiceError):
        store.get("a")


def test_memory_blob_store_round_trip() -> None:
    store = MemoryBlobStore()
    store.put("a", b"1", "text/plain")
    assert store.get("a") == b"1"
    assert store.get("b") is None


# ---------------------------------------------------------------- Vertex AI
def _response(text: str) -> SimpleNamespace:
    usage = SimpleNamespace(
        prompt_token_count=10, candidates_token_count=5, cached_content_token_count=0
    )
    return SimpleNamespace(text=text, usage_metadata=usage)


def _api_error(code: int) -> genai_errors.APIError:
    return genai_errors.APIError(code, {"error": {"message": "x", "status": "X"}})


def _gateway(*results: object) -> tuple[VertexAiGateway, MagicMock, list[float]]:
    client = MagicMock()
    client.models.generate_content.side_effect = list(results)
    sleeps: list[float] = []
    return VertexAiGateway(client, "gemini-test", sleep=sleeps.append), client, sleeps


def test_vertex_suggest_hs_parses_and_reports_usage() -> None:
    body = (
        '{"candidates": [{"code": "6203.42", "confidence": 0.9, "reason": "Cotton"}]}'
    )
    gateway, client, _ = _gateway(_response(body))
    candidates, meta = gateway.suggest_hs("cotton trousers", [("620342", "Trousers")])
    assert candidates[0].code == "620342"
    assert meta.model_id == "gemini-test"
    assert meta.input_tokens == 10
    kwargs = client.models.generate_content.call_args.kwargs
    assert kwargs["config"].response_mime_type == "application/json"


def test_vertex_retries_transient_errors_only() -> None:
    body = '{"answer": "A", "cited_ids": ["P1"], "found": true}'
    gateway, client, sleeps = _gateway(_api_error(503), _response(body))
    answer, _ = gateway.answer("q", [Passage("P1", "t", "c", "text")])
    assert answer.cited_ids == ("P1",)
    assert sleeps == [0.5]
    assert client.models.generate_content.call_count == 2

    gateway, client, _ = _gateway(_api_error(400))
    with pytest.raises(UpstreamServiceError):
        gateway.answer("q", [])
    assert client.models.generate_content.call_count == 1

    gateway, _, sleeps = _gateway(_api_error(429), _api_error(429), _api_error(429))
    with pytest.raises(UpstreamServiceError):
        gateway.answer("q", [])
    assert sleeps == [0.5, 1.0]


def test_vertex_rejects_non_json_and_non_object() -> None:
    gateway, _, _ = _gateway(_response("not json"))
    with pytest.raises(UpstreamServiceError):
        gateway.suggest_hs("x", [])
    gateway, _, _ = _gateway(_response("[1, 2]"))
    with pytest.raises(UpstreamServiceError):
        gateway.suggest_hs("x", [])


def test_vertex_extract_maps_values_and_pages() -> None:
    body = (
        '{"document_type": "invoice", "lines": ['
        '{"material": {"value": "Zip", "page": 1},'
        ' "hs_code": {"value": null}, "value_inr": "bad"}]}'
    )
    gateway, _, _ = _gateway(_response(body))
    result, _ = gateway.extract(b"%PDF", "application/pdf")
    line = result.lines[0]
    assert result.document_type == "invoice"
    assert (line.material.value, line.material.page) == ("Zip", 1)
    assert line.hs_code.value is None
    assert line.value_inr.value is None

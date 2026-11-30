"""Build every client, repository and service once, and register them."""

from __future__ import annotations

from pathlib import Path

from app.ai.fake_gateway import FakeAiGateway
from app.ai.gateway import AiGateway
from app.clients.blob_store import BlobStore, MemoryBlobStore
from app.constants import AGREEMENT_UK_CETA
from app.core.auth import DevTokenVerifier, IdentityPlatformVerifier, TokenVerifier
from app.core.config import AiBackend, AuthMode, BlobBackend, Settings, StoreBackend
from app.core.service_locator import ServiceLocator
from app.helpers.clock import Clock, IdFactory, new_id, utc_now
from app.repositories.ai_call_repository import AiCallRepository
from app.repositories.assessment_repository import AssessmentRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.document_store import DocumentStore, MemoryDocumentStore
from app.repositories.exporter_repository import ExporterRepository
from app.repositories.hs_catalog_repository import HsCatalogRepository
from app.repositories.passage_repository import PassageRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.suggestion_repository import SuggestionRepository
from app.rules.rule_book import RuleBook
from app.services.assessment_service import AssessmentService
from app.services.audit_trail import AuditTrail
from app.services.bom_service import BomService
from app.services.classification_service import (
    ClassificationService,
    ClassificationTools,
)
from app.services.context import Repositories, Runtime
from app.services.document_ai_service import DocumentAiService
from app.services.exporter_service import ExporterService
from app.services.product_service import ProductService
from app.services.rules_service import RulesService
from app.services.worksheet_service import WorksheetService

SERVICE_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = SERVICE_ROOT / "rules"
HS_CATALOG = SERVICE_ROOT / "data" / "hs6.csv.gz"
CORPUS_DIR = SERVICE_ROOT / "corpus"


def _document_store(settings: Settings) -> DocumentStore:
    if settings.STORE_BACKEND is StoreBackend.MEMORY:
        return MemoryDocumentStore()
    from google.cloud import firestore  # noqa: PLC0415 - only when configured

    from app.clients.firestore_store import FirestoreDocumentStore  # noqa: PLC0415

    return FirestoreDocumentStore(firestore.Client(project=settings.GCP_PROJECT_ID))


def _blob_store(settings: Settings) -> BlobStore:
    if settings.BLOB_BACKEND is BlobBackend.MEMORY:
        return MemoryBlobStore()
    from google.cloud import (  # type: ignore[attr-defined]  # noqa: PLC0415
        storage,
    )

    from app.clients.blob_store import GcsBlobStore  # noqa: PLC0415

    client = storage.Client(project=settings.GCP_PROJECT_ID)
    return GcsBlobStore(client, settings.GCS_BUCKET, settings.AI_TIMEOUT_SECONDS)


def _ai_gateway(settings: Settings) -> AiGateway:
    if settings.AI_BACKEND is AiBackend.FAKE:
        return FakeAiGateway()
    from google import genai  # noqa: PLC0415 - only when configured
    from google.genai import types  # noqa: PLC0415

    from app.ai.vertex_gateway import VertexAiGateway  # noqa: PLC0415

    client = genai.Client(
        vertexai=True,
        project=settings.GCP_PROJECT_ID,
        location=settings.VERTEX_LOCATION,
        http_options=types.HttpOptions(timeout=int(settings.AI_TIMEOUT_SECONDS * 1000)),
    )
    return VertexAiGateway(client, settings.VERTEX_MODEL_ID)


def _token_verifier(settings: Settings) -> TokenVerifier:
    if settings.AUTH_MODE is AuthMode.DEV:
        return DevTokenVerifier()
    return IdentityPlatformVerifier(settings.GCP_PROJECT_ID)


def register_services(
    locator: ServiceLocator,
    settings: Settings,
    clock: Clock = utc_now,
    id_factory: IdFactory = new_id,
) -> None:
    """Create and register every long-lived object.

    Args:
        locator: Where to register.
        settings: Validated settings.
        clock: Time source (injectable for tests).
        id_factory: Id source (injectable for tests).

    Raises:
        ValueError: If the rules data fails validation (fail fast at start-up).
    """
    store = _document_store(settings)
    repos = Repositories(
        exporters=ExporterRepository(store),
        products=ProductRepository(store),
        audits=AuditRepository(store),
        suggestions=SuggestionRepository(store),
        assessments=AssessmentRepository(store),
        ai_calls=AiCallRepository(store),
    )
    runtime = Runtime(settings, clock, id_factory, _blob_store(settings))
    rule_book = RuleBook.load(RULES_DIR)
    uk_ceta = rule_book.get(AGREEMENT_UK_CETA)
    if uk_ceta is None:
        raise ValueError("uk-ceta rules are missing")
    catalog = HsCatalogRepository.load(HS_CATALOG)
    passages = PassageRepository.load(CORPUS_DIR / AGREEMENT_UK_CETA, uk_ceta)
    ai = _ai_gateway(settings)
    audit = AuditTrail(repos, runtime)
    rules = RulesService(rule_book)
    exporters = ExporterService(repos, runtime)

    locator.register(TokenVerifier, _token_verifier(settings))  # type: ignore[type-abstract]
    locator.register(Settings, settings)
    locator.register(ExporterService, exporters)
    locator.register(ProductService, ProductService(repos, runtime, audit))
    locator.register(BomService, BomService(repos, runtime, audit, catalog))
    locator.register(
        ClassificationService,
        ClassificationService(repos, runtime, audit, ClassificationTools(catalog, ai)),
    )
    locator.register(RulesService, rules)
    locator.register(AssessmentService, AssessmentService(repos, runtime, audit, rules))
    locator.register(WorksheetService, WorksheetService(repos, runtime, exporters))
    locator.register(DocumentAiService, DocumentAiService(runtime, audit, ai, passages))

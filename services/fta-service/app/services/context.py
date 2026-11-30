"""Dependency bundles passed to services (keeps constructors to a few parameters)."""

from __future__ import annotations

from dataclasses import dataclass

from app.clients.blob_store import BlobStore
from app.core.config import Settings
from app.helpers.clock import Clock, IdFactory
from app.repositories.ai_call_repository import AiCallRepository
from app.repositories.assessment_repository import AssessmentRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.exporter_repository import ExporterRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.suggestion_repository import SuggestionRepository


@dataclass(frozen=True)
class Repositories:
    """Every persistence repository, built once at start-up."""

    exporters: ExporterRepository
    products: ProductRepository
    audits: AuditRepository
    suggestions: SuggestionRepository
    assessments: AssessmentRepository
    ai_calls: AiCallRepository


@dataclass(frozen=True)
class Runtime:
    """Settings plus injectable time, id and file-storage sources."""

    settings: Settings
    clock: Clock
    new_id: IdFactory
    blobs: BlobStore

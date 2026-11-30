"""Persistence for immutable assessments and their idempotency keys."""

from app.constants import Collections
from app.exceptions.exceptions import (
    ResourceAlreadyExistsError,
    ResourceNotFoundError,
)
from app.models.assessment import Assessment
from app.models.domain import IdempotencyRecord
from app.repositories.document_store import DocumentStore
from app.repositories.paths import exporter_collection


class AssessmentRepository:
    """Creates and reads assessments. Assessments are never updated."""

    def __init__(self, store: DocumentStore) -> None:
        self._store = store

    def create(self, assessment: Assessment) -> None:
        """Write a new assessment; fails if the id already exists.

        Args:
            assessment: The assessment.
        """
        path = exporter_collection(assessment.exporter_id, Collections.ASSESSMENTS)
        self._store.create(
            (*path, assessment.assessment_id), assessment.model_dump(mode="json")
        )

    def get(self, exporter_id: str, assessment_id: str) -> Assessment:
        """Return one assessment.

        Args:
            exporter_id: Owner.
            assessment_id: Assessment id.

        Returns:
            The assessment.

        Raises:
            ResourceNotFoundError: If absent or owned by someone else.
        """
        path = exporter_collection(exporter_id, Collections.ASSESSMENTS)
        document = self._store.get((*path, assessment_id))
        if document is None:
            raise ResourceNotFoundError(
                "assessment", "Assessment not found", {"assessment_id": assessment_id}
            )
        return Assessment.model_validate(document)

    def list_for_product(self, exporter_id: str, product_id: str) -> list[Assessment]:
        """Return a product's assessments, newest first.

        Args:
            exporter_id: Owner.
            product_id: Product id.

        Returns:
            Assessments sorted newest first.
        """
        path = exporter_collection(exporter_id, Collections.ASSESSMENTS)
        documents = self._store.list(path, (("product_id", product_id),))
        items = [Assessment.model_validate(d) for d in documents]
        return sorted(
            items, key=lambda a: (a.created_at, a.assessment_id), reverse=True
        )

    def claim_idempotency(self, record: IdempotencyRecord) -> IdempotencyRecord | None:
        """Atomically claim an Idempotency-Key.

        Args:
            record: Key and the assessment id this request will create.

        Returns:
            None when the claim succeeded; the existing record when the key was
            already used.
        """
        path = (
            *exporter_collection(record.exporter_id, Collections.IDEMPOTENCY_KEYS),
            record.key,
        )
        try:
            self._store.create(path, record.model_dump(mode="json"))
        except ResourceAlreadyExistsError:
            existing = self._store.get(path)
            return IdempotencyRecord.model_validate(existing) if existing else None
        return None

    def release_idempotency(self, exporter_id: str, key: str) -> None:
        """Release a claimed key after the assessment failed, so a retry can run.

        Args:
            exporter_id: Owner.
            key: The claimed key.
        """
        path = exporter_collection(exporter_id, Collections.IDEMPOTENCY_KEYS)
        self._store.delete((*path, key))

"""Exporter profile: created on first sign-in, editable by its owner."""

from __future__ import annotations

from app.models.api import UpdateExporterRequest
from app.models.domain import Exporter, ExporterContext
from app.services.context import Repositories, Runtime


class ExporterService:
    """Reads and updates the signed-in exporter's profile."""

    def __init__(self, repos: Repositories, runtime: Runtime) -> None:
        self._repos = repos
        self._runtime = runtime

    def get_profile(self, ctx: ExporterContext) -> Exporter:
        """Return the caller's profile, creating it on first use.

        Args:
            ctx: The signed-in caller.

        Returns:
            The exporter.
        """
        existing = self._repos.exporters.get(ctx.exporter_id)
        if existing is not None:
            return existing
        now = self._runtime.clock()
        exporter = Exporter(exporter_id=ctx.exporter_id, created_at=now, updated_at=now)
        self._repos.exporters.save(exporter)
        return exporter

    def update_profile(
        self, ctx: ExporterContext, request: UpdateExporterRequest
    ) -> Exporter:
        """Change name and/or IEC. An empty request changes nothing.

        Args:
            ctx: The signed-in caller.
            request: Fields to change.

        Returns:
            The updated exporter.
        """
        exporter = self.get_profile(ctx)
        changes = request.model_dump(exclude_unset=True)
        if not changes:
            return exporter
        updated = exporter.model_copy(
            update={**changes, "updated_at": self._runtime.clock()}
        )
        self._repos.exporters.save(updated)
        return updated

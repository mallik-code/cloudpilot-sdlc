"""Structured JSON logging for Cloud Logging, with the request trace id."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")
cloud_trace_var: ContextVar[str | None] = ContextVar("cloud_trace", default=None)

_STANDARD_ATTRS = frozenset(
    vars(logging.LogRecord("", 0, "", 0, "", None, None)).keys()
    | {"message", "asctime"}
)


class JsonFormatter(logging.Formatter):
    """One JSON object per line: severity, message, trace_id, extras."""

    def format(self, record: logging.LogRecord) -> str:
        """Render a record as JSON.

        Args:
            record: The log record.

        Returns:
            JSON text.
        """
        payload: dict[str, Any] = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "logger": record.name,
            "trace_id": trace_id_var.get(),
        }
        cloud_trace = cloud_trace_var.get()
        if cloud_trace:
            payload["logging.googleapis.com/trace"] = cloud_trace
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str) -> None:
    """Send JSON logs to stdout at the given level.

    Args:
        level: Logging level name.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for noisy in ("uvicorn.access", "urllib3", "google"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

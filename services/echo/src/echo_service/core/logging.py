"""Structured JSON logging that Cloud Logging understands natively.

Cloud Run ships stdout to Cloud Logging. When each line is a JSON object with the special
`logging.googleapis.com/trace` key, the log entry is correlated with the load balancer's
request log and with Cloud Trace, so you can follow one request from LB to service.
"""

import json
import logging
import re
import sys
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

_TRACEPARENT_RE = re.compile(r"^[0-9a-f]{2}-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")
_CLOUD_TRACE_RE = re.compile(r"^([0-9a-fA-F]{32})(?:/(\d+))?(?:;o=([01]))?$")


@dataclass(frozen=True, slots=True)
class TraceContext:
    trace_id: str
    span_id: str | None  # 16 hex chars, as Cloud Logging expects
    sampled: bool


trace_context: ContextVar[TraceContext | None] = ContextVar("trace_context", default=None)


def parse_trace_headers(traceparent: str | None, cloud_trace: str | None) -> TraceContext | None:
    """Extract trace context, preferring W3C `traceparent` over `X-Cloud-Trace-Context`."""
    if traceparent and (match := _TRACEPARENT_RE.match(traceparent.strip())):
        trace_id, span_id, flags = match.groups()
        return TraceContext(trace_id, span_id, bool(int(flags, 16) & 1))
    if cloud_trace and (match := _CLOUD_TRACE_RE.match(cloud_trace.strip())):
        trace_id, span_decimal, option = match.groups()
        # X-Cloud-Trace-Context carries the span id in decimal; logging wants 16 hex chars.
        span_id = f"{int(span_decimal):016x}" if span_decimal else None
        return TraceContext(trace_id.lower(), span_id, option == "1")
    return None


# Attributes every LogRecord has; anything else came from `extra=` and is emitted as a field.
_RESERVED_ATTRS = frozenset(vars(logging.makeLogRecord({}))) | {
    "message",
    "asctime",
    "color_message",  # uvicorn's ANSI-coloured copy of the message
}


class CloudLoggingFormatter(logging.Formatter):
    """Formats records as single-line JSON using Cloud Logging's special field names."""

    def __init__(self, project_id: str | None) -> None:
        super().__init__()
        self.project_id = project_id

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "logger": record.name,
        }
        if ctx := trace_context.get():
            if self.project_id:
                entry["logging.googleapis.com/trace"] = (
                    f"projects/{self.project_id}/traces/{ctx.trace_id}"
                )
                entry["logging.googleapis.com/trace_sampled"] = ctx.sampled
                if ctx.span_id:
                    entry["logging.googleapis.com/spanId"] = ctx.span_id
            else:
                entry["trace_id"] = ctx.trace_id
        for key, value in vars(record).items():
            if key not in _RESERVED_ATTRS and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging(level: str, project_id: str | None) -> None:
    """Route all logging (ours and uvicorn's) through one JSON handler on stdout."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(CloudLoggingFormatter(project_id))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        uv_logger = logging.getLogger(name)
        uv_logger.handlers.clear()
        uv_logger.propagate = True
    # The request middleware writes a richer access log (with httpRequest + trace),
    # so uvicorn's own access log would only duplicate every line.
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.handlers.clear()
    access_logger.propagate = False

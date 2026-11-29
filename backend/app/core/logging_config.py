"""Process-wide logging: JSON lines in production, request ids everywhere.

``LOG_FORMAT=json`` emits one JSON object per record with ``ts``, ``level``,
``logger``, ``msg``, ``request_id`` (from the correlation middleware's
contextvar) and any ``extra={...}`` fields, so log search can join every line
of a request. ``text`` keeps a readable format that still shows the id.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

_RESERVED = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "request_id"}


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        from app.audit.context import get_current_request_id

        record.request_id = (
            getattr(record, "request_id", None) or get_current_request_id()
        )
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        for key, value in vars(record).items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = (
                    value
                    if isinstance(value, (str, int, float, bool, type(None)))
                    else repr(value)
                )
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(fmt: str = "text", level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    if fmt.lower() == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"
            )
        )
    root = logging.getLogger()
    for existing in list(root.handlers):
        if getattr(existing, "_exam_arena", False):
            root.removeHandler(existing)
    handler._exam_arena = True  # type: ignore[attr-defined]
    root.addHandler(handler)
    root.setLevel(level.upper())

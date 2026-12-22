import json
import logging
import re
import sys
from datetime import datetime, timezone


_SENSITIVE_PATTERNS = (
    re.compile(r"(password|passwd|token|authorization|secret)", re.I),
)


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": self._redact(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)

    def _redact(self, message: str) -> str:
        if any(p.search(message) for p in _SENSITIVE_PATTERNS):
            return "[REDACTED]"
        return message


def configure_logging(level: str) -> None:
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())
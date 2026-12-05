"""
Structured JSON Logger Configuration for GCP Cloud Logging (Cloud Run & GKE).

Formats Python standard logging records as single-line JSON objects to sys.stdout.
Google Cloud Logging automatically ingests and parses JSON fields:
  - severity: INFO, ERROR, WARNING, CRITICAL
  - timestamp: ISO 8601 UTC timestamp
  - message: Log message payload
  - logger: Logger name
  - http_request: { method, path, status_code, latency_ms, client_ip }
  - exception: Stack trace string (for ERROR level)
"""

import json
import logging
import sys
import traceback
from datetime import datetime, timezone


class GCPJsonFormatter(logging.Formatter):
    """Custom JSON Formatter compliant with Google Cloud Logging specifications."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "severity": record.levelname,
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }

        if hasattr(record, "http_request"):
            log_entry["http_request"] = record.http_request

        if hasattr(record, "context"):
            log_entry["context"] = record.context

        if record.exc_info:
            log_entry["exception"] = "".join(traceback.format_exception(*record.exc_info))

        return json.dumps(log_entry)


def setup_logging(level: int = logging.INFO):
    """
    Configures the root logger to output structured JSON records to sys.stdout.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(GCPJsonFormatter())
    root_logger.addHandler(handler)

    logging.getLogger("django.server").setLevel(logging.WARNING)
    logging.getLogger("psycopg").setLevel(logging.WARNING)

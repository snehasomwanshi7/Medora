"""
Custom DRF Exception Handler matching FastAPI error status codes and `{"detail": ...}` schema.
"""

import logging
from django.db import IntegrityError, OperationalError, InterfaceError
from rest_framework import status
from rest_framework.exceptions import ValidationError, Throttled
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("core.exceptions")


def _flatten_validation_errors(data) -> str:
    """Convert DRF nested field errors into a single human-readable detail string for React."""
    if isinstance(data, str):
        return data
    if isinstance(data, list):
        return "; ".join(_flatten_validation_errors(item) for item in data)
    if isinstance(data, dict):
        if "detail" in data and isinstance(data["detail"], str):
            return data["detail"]
        parts = []
        for field, msgs in data.items():
            rendered = _flatten_validation_errors(msgs)
            if field == "non_field_errors":
                parts.append(rendered)
            else:
                parts.append(f"{field}: {rendered}")
        return "; ".join(parts)
    return str(data)


def custom_exception_handler(exc, context):
    """
    Translates DRF and Django DB exceptions into uniform JSON responses
    carrying a top-level `detail` string expected by the React frontend.
    """
    request = context.get("request")
    path = request.path if request else ""
    method = request.method if request else ""

    response = exception_handler(exc, context)

    if response is not None:
        if isinstance(exc, Throttled):
            response.data = {
                "detail": (
                    f"Too Many Requests. Rate limit exceeded. "
                    f"Please retry in {int(exc.wait or 60)} seconds."
                )
            }
        elif isinstance(exc, ValidationError):
            detail_msg = _flatten_validation_errors(response.data)
            if isinstance(response.data, dict):
                response.data["detail"] = detail_msg
            else:
                response.data = {"detail": detail_msg}
        elif isinstance(response.data, list):
            response.data = {"detail": _flatten_validation_errors(response.data)}
        return response

    # PostgreSQL / DB constraint errors -> 400 Bad Request
    if isinstance(exc, IntegrityError):
        logger.warning(f"Database IntegrityError on {method} {path}: {exc}")
        return Response(
            {"detail": f"Database constraint validation failed: {exc}"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # PostgreSQL / DB connection outages -> 503 Service Unavailable
    if isinstance(exc, (OperationalError, InterfaceError)):
        logger.error(
            f"Database Service Failure on {method} {path}: {exc}",
            exc_info=True,
        )
        return Response(
            {
                "detail": "Database service is temporarily unavailable. Please try again shortly.",
                "error_code": "DATABASE_UNAVAILABLE",
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    # Unhandled internal errors -> 500 Internal Server Error
    logger.error(
        f"Unhandled Internal Server Error on {method} {path}: {exc}",
        exc_info=True,
    )
    return Response(
        {"detail": "An internal server error occurred. Our engineering team has been notified."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )

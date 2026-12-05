"""
Django Middleware Stack:
1. RequestResponseLoggingMiddleware: GCP structured JSON access logging with latency.
2. SecurityHeadersMiddleware: Conditional CSP (relaxed for /docs, /redoc, /openapi.json; strict for /api/*).
3. MaxBodySizeMiddleware: Request body size caps (2MB standard, 5MB upload) to mitigate DDoS.
"""

import logging
import time
from django.http import JsonResponse

logger = logging.getLogger("core.middleware")

DOCS_PATHS = {"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}

MAX_STANDARD_BODY_SIZE = 2 * 1024 * 1024  # 2 MB
MAX_UPLOAD_BODY_SIZE = 5 * 1024 * 1024    # 5 MB


def _get_client_ip(request) -> str:
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or "127.0.0.1"


class RequestResponseLoggingMiddleware:
    """Logs HTTP method, path, status code, latency_ms, and client_ip as GCP JSON."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()
        client_ip = _get_client_ip(request)

        response = self.get_response(request)

        latency_ms = round((time.time() - start_time) * 1000, 2)
        http_info = {
            "method": request.method,
            "path": request.path,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
            "client_ip": client_ip,
        }
        logger.info(
            f"HTTP {request.method} {request.path} -> {response.status_code} ({latency_ms}ms)",
            extra={"http_request": http_info},
        )
        return response


class SecurityHeadersMiddleware:
    """
    Applies security headers to every HTTP response:
    - Relaxed CSP on Swagger UI (/docs), ReDoc (/redoc), and /openapi.json
    - Strict CSP on all /api/* and standard endpoints
    - XSS, nosniff, X-Frame-Options, HSTS, Referrer-Policy
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        normalized_path = request.path.rstrip("/") or "/"

        if normalized_path in DOCS_PATHS:
            response["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://unpkg.com; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://unpkg.com; "
                "img-src 'self' data: https: https://fastapi.tiangolo.com; "
                "font-src 'self' https://cdn.jsdelivr.net https://unpkg.com; "
                "connect-src 'self' http://localhost:8000 http://localhost:3000;"
            )
        else:
            response["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https:; "
                "font-src 'self' https://cdn.jsdelivr.net; "
                "connect-src 'self' http://localhost:8000 http://localhost:3000;"
            )

        response["X-XSS-Protection"] = "1; mode=block"
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Frame-Options"] = "DENY"
        response["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response


class MaxBodySizeMiddleware:
    """Rejects requests exceeding 2MB (or 5MB for upload/approve paths) with HTTP 413."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        content_length = request.META.get("CONTENT_LENGTH")
        max_size = (
            MAX_UPLOAD_BODY_SIZE
            if ("/uploads" in request.path or "/approve" in request.path)
            else MAX_STANDARD_BODY_SIZE
        )

        if content_length:
            try:
                if int(content_length) > max_size:
                    return JsonResponse(
                        {
                            "detail": (
                                f"Payload Too Large. Maximum allowed request size is "
                                f"{max_size // (1024 * 1024)}MB."
                            )
                        },
                        status=413,
                    )
            except ValueError:
                pass

        return self.get_response(request)

"""
Root URL configuration for Medora Django + DRF backend.
Preserves exact API routes without trailing-slash redirects (`APPEND_SLASH = False`).
"""

from django.conf import settings
from django.urls import include, re_path
from django.views.static import serve
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import (
    SpectacularJSONAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

import core.schema  # noqa: F401


class HealthCheckView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(
        tags=["Health"],
        summary="Liveness Probe",
        description="Returns health status and API version for Kubernetes probes.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        return Response({"status": "healthy", "version": "3.1.0"}, status=status.HTTP_200_OK)


urlpatterns = [
    # Health probe
    re_path(r"^api/health/?$", HealthCheckView.as_view(), name="health-check"),
    # Swagger UI / ReDoc / OpenAPI JSON schema
    re_path(
        r"^openapi\.json/?$",
        SpectacularJSONAPIView.as_view(
            authentication_classes=[],
            permission_classes=[AllowAny],
            throttle_classes=[],
        ),
        name="schema",
    ),
    re_path(
        r"^docs/?$",
        SpectacularSwaggerView.as_view(
            url_name="schema",
            authentication_classes=[],
            permission_classes=[AllowAny],
            throttle_classes=[],
        ),
        name="swagger-ui",
    ),
    re_path(
        r"^redoc/?$",
        SpectacularRedocView.as_view(
            url_name="schema",
            authentication_classes=[],
            permission_classes=[AllowAny],
            throttle_classes=[],
        ),
        name="redoc",
    ),
    # Application APIs
    re_path(r"^", include("accounts.urls")),
    re_path(r"^", include("doctors.urls")),
    re_path(r"^", include("appointments.urls")),
    re_path(r"^", include("compliance.urls")),
    re_path(r"^", include("notifications.urls")),
    # Uploaded files (approval verification docs)
    re_path(
        r"^uploads/(?P<path>.*)$",
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]

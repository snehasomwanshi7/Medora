"""
Notification API Views:
- GET   /api/notifications
- PATCH /api/notifications/{notification_id}/read
- PATCH /api/notifications/read-all
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import Notification


class NotificationResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "user_id", "user_type", "message", "is_read", "created_at"]


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Doctors"],
        summary="Get User Notifications",
        description="Fetch the latest 20 notifications for the authenticated user.",
        parameters=[
            OpenApiParameter("user_id", int, description="Profile/User ID"),
            OpenApiParameter("user_type", str, description="PATIENT, DOCTOR, or ADMIN"),
        ],
        responses={200: NotificationResponseSerializer(many=True)},
    )
    def get(self, request):
        try:
            user_id = int(request.query_params.get("user_id", 1))
        except (TypeError, ValueError):
            user_id = 1
        user_type = str(request.query_params.get("user_type", "PATIENT")).upper()

        rows = Notification.objects.filter(
            user_id=user_id,
            user_type=user_type,
        ).order_by("-created_at")[:20]

        serializer = NotificationResponseSerializer(rows, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Doctors"],
        summary="Mark Notification Read",
        description="Mark a single notification as read.",
        request=None,
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request, notification_id: int):
        Notification.objects.filter(id=notification_id).update(is_read=True)
        return Response({"message": "Notification marked as read."}, status=status.HTTP_200_OK)


class MarkAllNotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Doctors"],
        summary="Mark All Notifications Read",
        description="Mark all notifications as read for the authenticated user.",
        request=None,
        parameters=[
            OpenApiParameter("user_id", int),
            OpenApiParameter("user_type", str),
        ],
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request):
        try:
            user_id = int(request.query_params.get("user_id", 1))
        except (TypeError, ValueError):
            user_id = 1
        user_type = str(request.query_params.get("user_type", "PATIENT")).upper()

        Notification.objects.filter(user_id=user_id, user_type=user_type).update(is_read=True)
        return Response({"message": "All notifications marked as read."}, status=status.HTTP_200_OK)

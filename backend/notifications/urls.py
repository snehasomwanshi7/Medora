"""URL patterns for In-App Notifications."""

from django.urls import re_path
from notifications.views import (
    MarkAllNotificationsReadView,
    MarkNotificationReadView,
    NotificationListView,
)

urlpatterns = [
    re_path(r"^api/notifications/read-all/?$", MarkAllNotificationsReadView.as_view(), name="notifications-read-all"),
    re_path(
        r"^api/notifications/(?P<notification_id>\d+)/read/?$",
        MarkNotificationReadView.as_view(),
        name="notification-mark-read",
    ),
    re_path(r"^api/notifications/?$", NotificationListView.as_view(), name="notifications-list"),
]

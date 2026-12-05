"""
In-App Notification ORM Model mapping directly to `notifications` table.
"""

from django.db import models


class Notification(models.Model):
    user_id = models.IntegerField(db_index=True)
    user_type = models.CharField(max_length=10, default="PATIENT")
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "notifications"
        indexes = [
            models.Index(fields=["user_id", "user_type"], name="idx_notifications_user"),
        ]

    def __str__(self):
        return f"Notification({self.id}, user_id={self.user_id}, type={self.user_type})"

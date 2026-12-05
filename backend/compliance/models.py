"""
GDPR Compliance & Security Audit Models.
Maps directly to existing PostgreSQL `user_consents` and `audit_logs` tables.
"""

import uuid
from django.db import models


class ConsentType(models.TextChoices):
    HEALTH_DATA_PROCESSING_ART9 = "HEALTH_DATA_PROCESSING_ART9", "GDPR Art. 9 Health Data"
    TERMS_OF_SERVICE = "TERMS_OF_SERVICE", "Terms of Service"
    MARKETING = "MARKETING", "Marketing"
    WHATSAPP_NOTIFICATIONS = "WHATSAPP_NOTIFICATIONS", "WhatsApp Notifications"


class AuditAction(models.TextChoices):
    LOGIN = "LOGIN", "Login"
    LOGIN_FAILED = "LOGIN_FAILED", "Login Failed"
    VIEW_APPOINTMENT = "VIEW_APPOINTMENT", "View Appointment"
    CREATE_APPOINTMENT = "CREATE_APPOINTMENT", "Create Appointment"
    CANCEL_APPOINTMENT = "CANCEL_APPOINTMENT", "Cancel Appointment"
    EXPORT_DATA = "EXPORT_DATA", "Export Data"
    ANONYMIZE_ACCOUNT = "ANONYMIZE_ACCOUNT", "Anonymize Account"
    ACCESS_BLOCKED = "ACCESS_BLOCKED", "Access Blocked"


class AuditResult(models.TextChoices):
    SUCCESS = "SUCCESS", "Success"
    BLOCKED = "BLOCKED", "Blocked"
    ERROR = "ERROR", "Error"


class UserConsent(models.Model):
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        db_column="user_id",
        related_name="consents",
    )
    consent_type = models.CharField(max_length=50, choices=ConsentType.choices)
    is_granted = models.BooleanField()
    ip_address = models.CharField(max_length=50, null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    consented_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "user_consents"
        indexes = [
            models.Index(fields=["user", "consent_type"], name="idx_user_consents_user"),
        ]

    def __str__(self):
        return f"UserConsent(user={self.user_id}, type={self.consent_type}, granted={self.is_granted})"


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    actor_user = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="actor_user_id",
        related_name="audit_logs",
    )
    actor_role = models.CharField(max_length=20, null=True, blank=True)
    action = models.CharField(max_length=50, choices=AuditAction.choices)
    target_resource_id = models.CharField(max_length=100, null=True, blank=True)
    result = models.CharField(max_length=20, choices=AuditResult.choices)
    ip_address = models.CharField(max_length=50, null=True, blank=True)
    details = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "audit_logs"
        indexes = [
            models.Index(fields=["actor_user"], name="idx_audit_logs_actor"),
            models.Index(fields=["action"], name="idx_audit_logs_action"),
        ]

    def __str__(self):
        return f"AuditLog({self.action}, result={self.result}, actor={self.actor_user_id})"

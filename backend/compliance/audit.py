"""
Security & GDPR Audit Logging Helper.
Scrubs passwords and clinical symptoms before persisting to `audit_logs`.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def get_client_ip(request) -> Optional[str]:
    """Extract client IP address from Django/DRF request."""
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def sanitize_audit_details(details: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Ensure details never store plaintext passwords or GDPR Art. 9 clinical symptoms."""
    sanitized = dict(details) if details else {}
    for secret_key in ("password", "password_hash", "new_password", "otp", "token"):
        if secret_key in sanitized:
            sanitized[secret_key] = "***"
    for clinical_key in ("symptoms_description", "symptoms", "clinical_notes", "medical_history"):
        if clinical_key in sanitized:
            sanitized[clinical_key] = "[REDACTED for GDPR Art 9]"
    return sanitized


def log_audit_event(
    *,
    actor_user_id: Optional[int],
    actor_role: Optional[str],
    action: str,
    target_resource_id: Optional[str],
    result: str,
    ip_address: Optional[str],
    details: Optional[dict[str, Any]] = None,
) -> None:
    """
    Persist a security or compliance event to `audit_logs` with PII/medical redaction.
    Resilient against DB errors so primary request handling stays deterministic.
    """
    from compliance.models import AuditLog

    sanitized_details = sanitize_audit_details(details)
    try:
        AuditLog.objects.create(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            target_resource_id=target_resource_id,
            result=result,
            ip_address=ip_address,
            details=sanitized_details,
        )
    except Exception as exc:
        logger.error(f"Failed to write audit log! action={action} error={exc}")

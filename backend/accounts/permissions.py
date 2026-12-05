"""
DRF Role-Based & GDPR Art. 9 Access Control Permissions.
Logs ACCESS_BLOCKED audit events and returns 403 Forbidden on violations.
"""

from rest_framework.permissions import BasePermission
from compliance.audit import get_client_ip, log_audit_event


class IsAdminRole(BasePermission):
    """Requires authenticated user with ADMIN role."""

    message = "Access denied. Required role(s): ADMIN."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        if user.role != "ADMIN":
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id=f"admin:{request.path}",
                result="BLOCKED",
                ip_address=get_client_ip(request),
                details={"reason": "Non-admin user attempted admin action"},
            )
            return False
        return True


class IsPatientRole(BasePermission):
    """Requires authenticated user with PATIENT role."""

    message = "Access denied. Required role(s): PATIENT."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        if user.role != "PATIENT":
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id=f"patient:{request.path}",
                result="BLOCKED",
                ip_address=get_client_ip(request),
                details={"reason": "Non-patient attempted patient-only endpoint"},
            )
            return False
        return True


class RestrictAdminMedicalAccess(BasePermission):
    """
    GDPR Art. 9 / CNPD separation of duties:
    Administrators manage user accounts and ads, not patient clinical/appointment records.
    Blocks ADMIN role from accessing or mutating medical/appointment data with HTTP 403 + AuditLog.
    """

    message = "Administrators are restricted from accessing patient medical or appointment records (GDPR Art. 9)."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if user and getattr(user, "is_authenticated", False) and user.role == "ADMIN":
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id=f"medical:{request.path}",
                result="BLOCKED",
                ip_address=get_client_ip(request),
                details={"reason": "GDPR Art. 9: Admin blocked from clinical/appointment records"},
            )
            return False
        return True

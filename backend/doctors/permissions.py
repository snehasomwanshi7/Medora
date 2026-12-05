"""
Object-Level Ownership Permission for Doctor Resources (IDOR Prevention).
Logs ACCESS_BLOCKED events to AuditLog and returns 403 Forbidden on mismatch.
"""

from rest_framework.permissions import BasePermission
from compliance.audit import get_client_ip, log_audit_event
from doctors.models import Doctor


class IsDoctorOwner(BasePermission):
    """
    Ensures only the owning DOCTOR can access/modify their schedules, holidays,
    profile updates, and doctor appointment inbox.
    """

    message = "You are not authorized to access or modify another doctor's resources."

    def _log_blocked(self, request, target_id, reason: str):
        user = getattr(request, "user", None)
        log_audit_event(
            actor_user_id=user.id if user and getattr(user, "is_authenticated", False) else None,
            actor_role=getattr(user, "role", None) if user else None,
            action="ACCESS_BLOCKED",
            target_resource_id=f"doctor_{target_id}",
            result="BLOCKED",
            ip_address=get_client_ip(request),
            details={"reason": reason, "path": request.path},
        )

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False

        target_doctor_id = view.kwargs.get("doctor_id") or request.query_params.get("doctor_id")

        if user.role != "DOCTOR":
            self._log_blocked(request, target_doctor_id or "unknown", "Non-doctor attempted doctor management endpoint")
            return False

        own_doctor = Doctor.objects.filter(user=user).first()
        if not own_doctor:
            self._log_blocked(request, target_doctor_id or "unknown", "Doctor profile not found for user")
            return False

        if target_doctor_id is not None:
            try:
                requested_id = int(target_doctor_id)
            except (TypeError, ValueError):
                self._log_blocked(request, target_doctor_id, "Invalid doctor_id parameter")
                return False

            if requested_id != own_doctor.id:
                self._log_blocked(request, requested_id, "IDOR attempt: doctor_id does not belong to authenticated doctor")
                return False

        return True

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False) or user.role != "DOCTOR":
            self._log_blocked(request, getattr(obj, "pk", "unknown"), "Unauthorized doctor object access")
            return False

        if isinstance(obj, Doctor):
            allowed = obj.user_id == user.id
            obj_doc_id = obj.id
        else:
            doc = getattr(obj, "doctor", None)
            allowed = bool(doc and doc.user_id == user.id)
            obj_doc_id = getattr(obj, "doctor_id", "unknown")

        if not allowed:
            self._log_blocked(request, obj_doc_id, "IDOR attempt on doctor-owned object")
            return False
        return True

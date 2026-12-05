"""
Object-Level Ownership Permission for Appointments (IDOR Prevention).
Logs ACCESS_BLOCKED audit events on unauthorized access and returns 403 Forbidden.
"""

from rest_framework.permissions import BasePermission
from accounts.models import Patient
from compliance.audit import get_client_ip, log_audit_event
from doctors.models import Doctor


class IsAppointmentParticipant(BasePermission):
    """
    Enforces strict appointment ownership:
    - PATIENT: must own the appointment (`patient.user_id == request.user.id`).
    - DOCTOR: must be assigned to the appointment (`doctor.user_id == request.user.id`).
    - ADMIN: blocked by GDPR Art. 9 restriction (or fails participant check).
    """

    message = "You are not authorized to access this appointment."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(user and getattr(user, "is_authenticated", False))

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False

        is_authorized = False
        doctor_only = getattr(view, "doctor_only_action", False)

        if user.role == "PATIENT" and not doctor_only:
            pat = Patient.objects.filter(user=user).first()
            if pat and pat.id == obj.patient_id:
                is_authorized = True
        elif user.role == "DOCTOR":
            doc = Doctor.objects.filter(user=user).first()
            if doc and doc.id == obj.doctor_id:
                is_authorized = True

        if not is_authorized:
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id=f"appointment_{obj.id}",
                result="BLOCKED",
                ip_address=get_client_ip(request),
                details={"reason": "IDOR attempt on appointment"},
            )
            return False

        log_audit_event(
            actor_user_id=user.id,
            actor_role=user.role,
            action="VIEW_APPOINTMENT",
            target_resource_id=f"appointment_{obj.id}",
            result="SUCCESS",
            ip_address=get_client_ip(request),
            details={},
        )
        return True

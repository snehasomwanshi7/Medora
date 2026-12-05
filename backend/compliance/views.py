"""
GDPR Patient Data Rights Views:
- GET  /api/patients/me/export-data (GDPR Art. 15 / 20)
- POST /api/patients/me/anonymize   (GDPR Art. 17)
"""

import uuid
from datetime import date
from django.db import transaction
from django.forms.models import model_to_dict
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Patient, User
from accounts.permissions import IsPatientRole, RestrictAdminMedicalAccess
from appointments.models import Appointment
from compliance.audit import get_client_ip, log_audit_event
from compliance.models import UserConsent


class PatientExportDataView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsPatientRole]

    @extend_schema(
        tags=["Patients"],
        summary="Export Data (GDPR Art. 15/20)",
        description="Exports all personal profile information, active consents, and appointment history in JSON format.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        user = request.user
        profile = Patient.objects.filter(user=user).first()

        profile_data = {}
        if profile:
            profile_data = model_to_dict(
                profile,
                fields=[
                    "id",
                    "user_id",
                    "firstname",
                    "lastname",
                    "email",
                    "phone",
                    "home_address",
                    "area_pincode",
                    "dob",
                    "gender",
                    "appointment_book_date",
                    "created_at",
                ],
            )
            profile_data["user_id"] = profile.user_id

        consents = list(
            UserConsent.objects.filter(user=user).values(
                "consent_type", "is_granted", "consented_at"
            )
        )

        appointments_data = []
        if profile:
            appts = (
                Appointment.objects.select_related("doctor")
                .filter(patient=profile)
                .order_by("-start_time")
            )
            for appt in appts:
                appointments_data.append(
                    {
                        "id": appt.id,
                        "start_time": appt.start_time,
                        "end_time": appt.end_time,
                        "status": appt.status,
                        "patient_name": appt.patient_name,
                        "booking_type": appt.booking_type,
                        "doctor_firstname": appt.doctor.firstname if appt.doctor else None,
                        "doctor_lastname": appt.doctor.lastname if appt.doctor else None,
                        "specialization": appt.doctor.specialization if appt.doctor else None,
                    }
                )

        export_payload = {
            "user_account": {
                "email": user.email,
                "role": user.role,
            },
            "profile": profile_data,
            "consents": consents,
            "appointments": appointments_data,
        }

        log_audit_event(
            actor_user_id=user.id,
            actor_role=user.role,
            action="EXPORT_DATA",
            target_resource_id=str(user.id),
            result="SUCCESS",
            ip_address=get_client_ip(request),
            details={},
        )

        return Response(export_payload, status=status.HTTP_200_OK)


class PatientAnonymizeView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsPatientRole]

    @extend_schema(
        tags=["Patients"],
        summary="Account Anonymization (GDPR Art. 17)",
        description=(
            "Anonymizes the user's account by scrubbing PII. Replaces email, phone, and name "
            "with pseudonymous identifiers while preserving clinical schedule integrity."
        ),
        request=None,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        user = request.user
        anon_uuid = str(uuid.uuid4())
        anon_email = f"deleted_patient_{anon_uuid}@anonymized.docfinder"

        with transaction.atomic():
            User.objects.filter(id=user.id).update(
                email=anon_email,
                password_hash="ANONYMIZED",
                is_active=False,
            )

            Patient.objects.filter(user=user).update(
                firstname="Anonymized",
                lastname="Patient",
                email=anon_email,
                phone="0000000000",
                home_address="Anonymized",
                dob=date(1900, 1, 1),
            )

            profile = Patient.objects.filter(user=user).first()
            if profile:
                Appointment.objects.filter(patient=profile).update(
                    patient_name="Anonymized Patient",
                    phone_no="0000000000",
                    symptoms_description=None,
                )

        log_audit_event(
            actor_user_id=user.id,
            actor_role=user.role,
            action="ANONYMIZE_ACCOUNT",
            target_resource_id=str(user.id),
            result="SUCCESS",
            ip_address=get_client_ip(request),
            details={"pseudonym": anon_email},
        )

        return Response({"message": "Account successfully anonymized."}, status=status.HTTP_200_OK)

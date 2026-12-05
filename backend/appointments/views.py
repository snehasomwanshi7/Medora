"""
Appointments & Dynamic Slot Generator Views:
- Dynamic slots & calendar availability
- Manual booking & Instant Book with Haversine travel-time validation
- Approve / Reject / Hold status transitions
- Cancel (5-hour rule) & Reschedule with background Email/SMS notifications
- Doctor & Patient appointment listings with IDOR protection
"""

import logging
import secrets
from datetime import date, datetime, time

from django.conf import settings
from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import OptionalPyJWTAuthentication
from accounts.models import Patient
from accounts.permissions import IsPatientRole, RestrictAdminMedicalAccess
from appointments.models import Appointment
from appointments.permissions import IsAppointmentParticipant
from appointments.serializers import (
    AppointmentCreateSerializer,
    AppointmentResponseSerializer,
    AppointmentStatusUpdateSerializer,
    InstantBookRequestSerializer,
    RescheduleRequestSerializer,
)
from appointments.services import (
    CANCELLATION_WINDOW_HOURS,
    estimate_travel_time_minutes,
    get_doctor_coordinates,
    is_time_in_range,
    minutes_to_time,
    normalize_naive_dt,
    parse_time_str,
    time_to_minutes,
)
from compliance.audit import get_client_ip, log_audit_event
from compliance.models import UserConsent
from doctors.models import Doctor, DoctorHoliday, DoctorSchedule
from doctors.permissions import IsDoctorOwner
from notifications.services import (
    create_in_app_notification,
    send_booking_confirmation,
    send_status_update_notifications,
    submit_background_task,
)

logger = logging.getLogger(__name__)


def _get_schedule_params(doctor_id: int):
    """Fetch DoctorSchedule configuration or standard defaults."""
    sched = DoctorSchedule.objects.filter(doctor_id=doctor_id).first()
    if sched:
        return (
            list(sched.working_days or ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]),
            parse_time_str(sched.morning_shift_start or "09:00:00"),
            parse_time_str(sched.morning_shift_end or "13:00:00"),
            parse_time_str(sched.evening_shift_start or "14:00:00"),
            parse_time_str(sched.evening_shift_end or "18:00:00"),
            int(sched.appointment_duration or 30),
            parse_time_str(sched.break_time_start or "13:00:00"),
            parse_time_str(sched.break_time_end or "14:00:00"),
            int(sched.max_daily_appointments or 16),
        )
    return (
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        time(9, 0),
        time(13, 0),
        time(14, 0),
        time(18, 0),
        30,
        time(13, 0),
        time(14, 0),
        16,
    )


def _get_or_create_patient_profile_for_user(user, fallback_name: str, phone_no: str, dob_val: date, gender_val: str) -> Patient:
    """Resolve authenticated user's Patient record or create one if missing."""
    pat = Patient.objects.filter(user=user).first() or Patient.objects.filter(email=user.email).first()
    if pat:
        return pat
    name_parts = (fallback_name or "Patient User").strip().split()
    first_name = name_parts[0] if name_parts else "Patient"
    last_name = name_parts[-1] if len(name_parts) > 1 else "User"
    return Patient.objects.create(
        user=user,
        firstname=first_name,
        lastname=last_name,
        email=user.email,
        phone=phone_no or "+49-30-0000000",
        home_address="Berlin, Germany",
        area_pincode="10117",
        dob=dob_val,
        gender=gender_val or "Other",
    )


# ===========================================================================
# 1. DYNAMIC SLOT GENERATOR
# ===========================================================================

def _resolve_request_language(request) -> str:
    raw = (
        request.data.get("language")
        if hasattr(request, "data") and isinstance(request.data, dict)
        else None
    ) or request.headers.get("Accept-Language", "en")
    lang = str(raw or "en").split(",")[0].strip().lower()[:2]
    return lang if lang in ("en", "de", "es") else "en"


class DoctorDynamicScheduleView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Doctors"],
        summary="Get Doctor Dynamic Schedule",
        description="Public endpoint generating real-time morning/evening slots for a doctor on a given date.",
        parameters=[OpenApiParameter("date", str, description="Target date (YYYY-MM-DD)")],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request, doctor_id: int):
        date_str = request.query_params.get("date")
        if date_str:
            try:
                query_date = date.fromisoformat(date_str.strip())
            except ValueError:
                return Response({"detail": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            query_date = date.today()

        day_name = query_date.strftime("%A")
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        doctor_full_name = f"Dr. {doc.firstname} {doc.lastname}"
        working_days, m_start, m_end, e_start, e_end, duration, b_start, b_end, max_limit = _get_schedule_params(
            doctor_id
        )

        holiday = DoctorHoliday.objects.filter(doctor_id=doctor_id, holiday_date=query_date).first()
        is_holiday = holiday is not None
        holiday_reason = holiday.reason if holiday else None

        month_start = query_date.replace(day=1)
        if month_start.month == 12:
            month_end = month_start.replace(year=month_start.year + 1, month=1, day=1)
        else:
            month_end = month_start.replace(month=month_start.month + 1, day=1)

        holidays_this_month = list(
            DoctorHoliday.objects.filter(
                doctor_id=doctor_id,
                holiday_date__gte=month_start,
                holiday_date__lt=month_end,
            ).values_list("holiday_date", flat=True)
        )

        is_working_day = (day_name in working_days) and not is_holiday

        appts = list(
            Appointment.objects.filter(
                doctor_id=doctor_id,
                start_time__date=query_date,
                status__in=["PENDING", "APPROVED", "CONFIRMED"],
            ).values("start_time", "end_time", "status")
        )

        approved_count = sum(1 for a in appts if a["status"] in ("APPROVED", "CONFIRMED"))
        limit_reached = approved_count >= max_limit
        booked_slots = {a["start_time"].strftime("%H:%M"): a["status"] for a in appts}

        def generate_slots(start_t: time, end_t: time):
            slots = []
            if not is_working_day or is_holiday:
                return slots
            cur_min = time_to_minutes(start_t)
            end_min = time_to_minutes(end_t)
            while cur_min + duration <= end_min:
                s_t = minutes_to_time(cur_min)
                e_t = minutes_to_time(cur_min + duration)
                time_key = s_t.strftime("%H:%M")
                time_display = f"{s_t.strftime('%H:%M')} - {e_t.strftime('%H:%M')}"
                start_dt = datetime.combine(query_date, s_t)
                end_dt = datetime.combine(query_date, e_t)
                slot_id = f"{doctor_id}_{start_dt.strftime('%Y%m%d_%H%M')}"

                if is_time_in_range(s_t, b_start, b_end):
                    slots.append(
                        {
                            "slot_id": slot_id,
                            "time_display": time_display,
                            "start_time": start_dt.isoformat(),
                            "end_time": end_dt.isoformat(),
                            "is_available": False,
                            "status": "BREAK",
                            "reason": "Doctor Lunch / Break Time",
                        }
                    )
                elif time_key in booked_slots:
                    booked_status = booked_slots[time_key]
                    slots.append(
                        {
                            "slot_id": slot_id,
                            "time_display": time_display,
                            "start_time": start_dt.isoformat(),
                            "end_time": end_dt.isoformat(),
                            "is_available": False,
                            "status": booked_status,
                            "reason": f"Slot already {booked_status.capitalize()}",
                        }
                    )
                elif limit_reached:
                    slots.append(
                        {
                            "slot_id": slot_id,
                            "time_display": time_display,
                            "start_time": start_dt.isoformat(),
                            "end_time": end_dt.isoformat(),
                            "is_available": False,
                            "status": "LIMIT_REACHED",
                            "reason": "Maximum daily appointment quota reached",
                        }
                    )
                else:
                    slots.append(
                        {
                            "slot_id": slot_id,
                            "time_display": time_display,
                            "start_time": start_dt.isoformat(),
                            "end_time": end_dt.isoformat(),
                            "is_available": True,
                            "status": "AVAILABLE",
                            "reason": None,
                        }
                    )
                cur_min += duration
            return slots

        return Response(
            {
                "doctor_id": doctor_id,
                "doctor_name": doctor_full_name,
                "specialization": doc.specialization,
                "hospital_address": doc.hospital_address,
                "fees_euro": doc.fees_euro,
                "target_date": query_date,
                "day_name": day_name,
                "is_working_day": is_working_day,
                "is_holiday": is_holiday,
                "holiday_reason": holiday_reason,
                "max_daily_appointments": max_limit,
                "approved_count": approved_count,
                "limit_reached": limit_reached,
                "morning_slots": generate_slots(m_start, m_end),
                "evening_slots": generate_slots(e_start, e_end),
                "working_days": working_days,
                "holidays_this_month": holidays_this_month,
            },
            status=status.HTTP_200_OK,
        )


# ===========================================================================
# 2. CREATE APPOINTMENT (AUTHENTICATED PATIENT)
# ===========================================================================

class AppointmentsCreateView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess]

    @extend_schema(
        tags=["Patients"],
        summary="Book New Appointment",
        description=(
            "Create an auto-confirmed appointment for the authenticated patient with travel-time validation "
            "(when coordinates are provided), GDPR Art. 9 consent recording, AI-enhanced Email/.ics calendar invite, "
            "and opt-in WhatsApp notification."
        ),
        request=AppointmentCreateSerializer,
        responses={201: AppointmentResponseSerializer},
    )
    def post(self, request):
        user = request.user
        client_ip = get_client_ip(request)
        req_lang = _resolve_request_language(request)

        if user.role != "PATIENT":
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id="appointments:create",
                result="BLOCKED",
                ip_address=client_ip,
                details={"reason": "Non-patient attempted booking"},
            )
            return Response(
                {"detail": "Only authenticated patients can book appointments."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = AppointmentCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if not data.get("gdpr_consent"):
            return Response(
                {"detail": "Explicit GDPR Article 9 consent is required to process health data."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        doc = Doctor.objects.filter(id=data["doctor_id"]).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        start_time = normalize_naive_dt(data["start_time"])
        end_time = normalize_naive_dt(data["end_time"])

        # Shared travel-time validation when coordinates are provided
        if data.get("latitude") is not None and data.get("longitude") is not None:
            doc_lat, doc_lon = get_doctor_coordinates(doc)
            travel_time_min, distance_km = estimate_travel_time_minutes(
                data["latitude"], data["longitude"], doc_lat, doc_lon
            )
            now = datetime.now()
            time_until_slot = (start_time - now).total_seconds() / 60.0
            if time_until_slot <= travel_time_min:
                return Response(
                    {
                        "detail": (
                            f"Selected slot does not allow enough travel time. "
                            f"Estimated travel time is {int(travel_time_min)} minutes ({distance_km:.1f} km away), "
                            f"but the slot starts in {int(time_until_slot)} minutes."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        with transaction.atomic():
            doc = Doctor.objects.select_for_update().filter(id=doc.id).first()
            conflict = Appointment.objects.filter(
                doctor=doc,
                start_time=start_time,
                status__in=["PENDING", "APPROVED", "CONFIRMED"],
            ).first()
            if conflict:
                return Response(
                    {
                        "detail": (
                            f"This time slot is already booked ({conflict.status}). "
                            "Please pick another available slot."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            patient = _get_or_create_patient_profile_for_user(
                user,
                data["patient_name"],
                data["phone_no"],
                data["dob"],
                data["gender"],
            )
            appt = Appointment.objects.create(
                doctor=doc,
                patient=patient,
                booking_type=data.get("booking_type") or "SELF",
                patient_name=data["patient_name"],
                relationship=data.get("relationship"),
                phone_no=data["phone_no"],
                gender=data["gender"],
                dob=data["dob"],
                symptoms_description=data.get("symptoms_description"),
                start_time=start_time,
                end_time=end_time,
                status="CONFIRMED",
                calendar_sequence=0,
            )

            create_in_app_notification(
                doc.id,
                "DOCTOR",
                f"📅 New Confirmed Appointment from {data['patient_name']} for {start_time.strftime('%b %d, %Y at %H:%M')}.",
            )
            create_in_app_notification(
                patient.id,
                "PATIENT",
                f"✅ Your appointment with Dr. {doc.firstname} {doc.lastname} for "
                f"{start_time.strftime('%b %d, %Y at %H:%M')} is confirmed.",
            )

            UserConsent.objects.create(
                user=user,
                consent_type="HEALTH_DATA_PROCESSING_ART9",
                is_granted=True,
                ip_address=client_ip,
                user_agent=request.META.get("HTTP_USER_AGENT"),
            )

            whatsapp_enabled = bool(
                getattr(patient, "whatsapp_notifications_enabled", False)
                or getattr(user, "whatsapp_notifications_enabled", False)
            )
            doc_full_name = f"Dr. {doc.firstname} {doc.lastname}"
            transaction.on_commit(
                lambda: submit_background_task(
                    send_booking_confirmation,
                    patient_email=user.email,
                    patient_phone=data["phone_no"],
                    patient_name=data["patient_name"],
                    doctor_name=doc_full_name,
                    appointment_date=start_time.strftime("%A, %d %B %Y"),
                    appointment_time=start_time.strftime("%H:%M"),
                    hospital_address=doc.hospital_address or "",
                    appointment_id=appt.id,
                    frontend_base_url=settings.FRONTEND_URL,
                    start_time=start_time,
                    end_time=end_time,
                    calendar_sequence=0,
                    clinic_name=doc.hospital_address or "Medora Clinic",
                    language=req_lang,
                    whatsapp_notifications_enabled=whatsapp_enabled,
                )
            )

        log_audit_event(
            actor_user_id=user.id,
            actor_role=user.role,
            action="CREATE_APPOINTMENT",
            target_resource_id=f"appointment_{appt.id}",
            result="SUCCESS",
            ip_address=client_ip,
            details={"doctor_id": doc.id, "start_time": start_time.isoformat(), "status": "CONFIRMED"},
        )

        return Response(AppointmentResponseSerializer(appt).data, status=status.HTTP_201_CREATED)


# ===========================================================================
# 2B. INSTANT BOOKING (TRAVEL-TIME VALIDATION)
# ===========================================================================

class InstantBookView(APIView):
    authentication_classes = []
    permission_classes = [RestrictAdminMedicalAccess]

    def perform_authentication(self, request):
        auth_result = OptionalPyJWTAuthentication().authenticate(request)
        if auth_result is not None:
            request.user, request.auth = auth_result

    @extend_schema(
        tags=["Patients"],
        summary="Instant Book Nearest Doctor Slot with Travel-Time Validation",
        description=(
            "Finds the earliest available slot today satisfying (slot_start - now) > travel_time_minutes "
            "via Haversine formula. Supports both JWT patients and OTP-verified guest flows."
        ),
        auth=[{"BearerAuth": []}, {}],
        request=InstantBookRequestSerializer,
        responses={201: AppointmentResponseSerializer},
    )
    def post(self, request):
        user = getattr(request, "user", None)
        is_auth_user = bool(user and getattr(user, "is_authenticated", False))
        client_ip = get_client_ip(request)

        if is_auth_user and user.role != "PATIENT":
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="ACCESS_BLOCKED",
                target_resource_id="appointments:instant_book",
                result="BLOCKED",
                ip_address=client_ip,
                details={"reason": "Non-patient attempted instant book"},
            )
            return Response(
                {"detail": "Only authenticated patients can book appointments."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = InstantBookRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if not data.get("gdpr_consent", True):
            return Response(
                {"detail": "Explicit GDPR Article 9 consent is required to process health data."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        patient_name = data.get("patient_name")
        phone_no = data.get("phone_no") or ""
        gender = data.get("gender") or "Other"
        dob = data.get("dob") or date(1995, 1, 1)

        if is_auth_user:
            patient = _get_or_create_patient_profile_for_user(
                user,
                patient_name or "Patient User",
                phone_no,
                dob,
                gender,
            )
            if not patient_name:
                patient_name = f"{patient.firstname} {patient.lastname}".strip()
            if not phone_no:
                phone_no = patient.phone
            if patient.gender:
                gender = patient.gender
            if patient.dob:
                dob = patient.dob
        else:
            if not patient_name or not phone_no:
                return Response(
                    {"detail": "Patient identification is required. Please provide patient details or log in."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            patient = Patient.objects.filter(phone=phone_no).first()
            if not patient:
                name_parts = patient_name.strip().split()
                first_name = name_parts[0] if name_parts else "Guest"
                last_name = name_parts[-1] if len(name_parts) > 1 else "Patient"
                clean_phone = phone_no.replace("+", "").replace("-", "").replace(" ", "")
                guest_email = f"guest_{clean_phone}_{secrets.token_hex(3)}@medora.app"
                patient = Patient.objects.create(
                    firstname=first_name,
                    lastname=last_name,
                    email=guest_email,
                    phone=phone_no,
                    home_address="Berlin, Germany",
                    area_pincode="10117",
                    dob=dob,
                    gender=gender,
                )

        doc = Doctor.objects.filter(id=data["doctor_id"]).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        doctor_full_name = f"Dr. {doc.firstname} {doc.lastname}"
        doc_lat, doc_lon = get_doctor_coordinates(doc)
        travel_time_minutes, distance_km = estimate_travel_time_minutes(
            data["latitude"], data["longitude"], doc_lat, doc_lon
        )

        query_date = date.today()
        day_name = query_date.strftime("%A")
        now = datetime.now()

        working_days, m_start, m_end, e_start, e_end, duration, b_start, b_end, max_limit = _get_schedule_params(
            doc.id
        )

        is_holiday = DoctorHoliday.objects.filter(doctor=doc, holiday_date=query_date).exists()
        if is_holiday or (day_name not in working_days):
            return Response(
                {"detail": "No instant slots available that allow enough travel time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        req_lang = _resolve_request_language(request)
        existing_appts = list(
            Appointment.objects.filter(
                doctor=doc,
                start_time__date=query_date,
                status__in=["PENDING", "APPROVED", "CONFIRMED"],
            ).values("start_time", "status")
        )
        approved_count = sum(1 for a in existing_appts if a["status"] in ("APPROVED", "CONFIRMED"))
        if approved_count >= max_limit:
            return Response(
                {"detail": "No instant slots available that allow enough travel time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booked_starts = {normalize_naive_dt(a["start_time"]) for a in existing_appts}

        def build_shift_slots(start_t: time, end_t: time) -> list[tuple[datetime, datetime]]:
            shift_slots = []
            cur_min = time_to_minutes(start_t)
            end_min = time_to_minutes(end_t)
            while cur_min + duration <= end_min:
                s_t = minutes_to_time(cur_min)
                e_t = minutes_to_time(cur_min + duration)
                if not is_time_in_range(s_t, b_start, b_end):
                    st_dt = datetime.combine(query_date, s_t)
                    et_dt = datetime.combine(query_date, e_t)
                    if st_dt not in booked_starts:
                        shift_slots.append((st_dt, et_dt))
                cur_min += duration
            return shift_slots

        all_slots = build_shift_slots(m_start, m_end) + build_shift_slots(e_start, e_end)
        future_slots = sorted([slot for slot in all_slots if slot[0] > now], key=lambda x: x[0])

        chosen_slot = None
        for slot_start, slot_end in future_slots:
            time_until_slot_minutes = (slot_start - now).total_seconds() / 60.0
            if time_until_slot_minutes > travel_time_minutes:
                chosen_slot = (slot_start, slot_end)
                break

        if not chosen_slot:
            return Response(
                {"detail": "No instant slots available that allow enough travel time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        selected_start, selected_end = chosen_slot

        with transaction.atomic():
            doc = Doctor.objects.select_for_update().filter(id=doc.id).first()
            slot_taken = Appointment.objects.filter(
                doctor=doc,
                start_time=selected_start,
                status__in=["PENDING", "APPROVED", "CONFIRMED"],
            ).exists()
            if slot_taken:
                return Response(
                    {"detail": "Selected slot was just booked by another patient. Please retry."},
                    status=status.HTTP_409_CONFLICT,
                )

            appt = Appointment.objects.create(
                doctor=doc,
                patient=patient,
                booking_type=data.get("booking_type") or "SELF",
                patient_name=patient_name,
                relationship=data.get("relationship"),
                phone_no=phone_no,
                gender=gender,
                dob=dob,
                symptoms_description=data.get("symptoms_description"),
                start_time=selected_start,
                end_time=selected_end,
                status="CONFIRMED",
                calendar_sequence=0,
            )

            create_in_app_notification(
                doc.id,
                "DOCTOR",
                f"⚡ Instant Confirmed Appointment: {patient_name} for "
                f"{selected_start.strftime('%b %d, %Y at %H:%M')} (Est. Travel Time: {int(travel_time_minutes)}m).",
            )
            create_in_app_notification(
                patient.id,
                "PATIENT",
                f"⚡ Your Instant Booking with {doctor_full_name} for "
                f"{selected_start.strftime('%b %d, %Y at %H:%M')} is confirmed. "
                f"Travel time from your location: ~{int(travel_time_minutes)} mins ({distance_km:.1f} km).",
            )

            if is_auth_user:
                UserConsent.objects.create(
                    user=user,
                    consent_type="HEALTH_DATA_PROCESSING_ART9",
                    is_granted=True,
                    ip_address=client_ip,
                    user_agent=request.META.get("HTTP_USER_AGENT"),
                )
                log_audit_event(
                    actor_user_id=user.id,
                    actor_role=user.role,
                    action="CREATE_APPOINTMENT",
                    target_resource_id=f"appointment_{appt.id}",
                    result="SUCCESS",
                    ip_address=client_ip,
                    details={
                        "type": "INSTANT_BOOK",
                        "doctor_id": doc.id,
                        "start_time": selected_start.isoformat(),
                        "status": "CONFIRMED",
                        "travel_time_minutes": round(travel_time_minutes, 1),
                        "distance_km": round(distance_km, 2),
                    },
                )

            whatsapp_enabled = bool(
                (patient and getattr(patient, "whatsapp_notifications_enabled", False))
                or (is_auth_user and getattr(user, "whatsapp_notifications_enabled", False))
            )
            transaction.on_commit(
                lambda: submit_background_task(
                    send_booking_confirmation,
                    patient_email=user.email if is_auth_user else None,
                    patient_phone=phone_no,
                    patient_name=patient_name,
                    doctor_name=doctor_full_name,
                    appointment_date=selected_start.strftime("%A, %d %B %Y"),
                    appointment_time=selected_start.strftime("%H:%M"),
                    hospital_address=doc.hospital_address or "",
                    appointment_id=appt.id,
                    frontend_base_url=settings.FRONTEND_URL,
                    start_time=selected_start,
                    end_time=selected_end,
                    calendar_sequence=0,
                    clinic_name=doc.hospital_address or "Medora Clinic",
                    language=req_lang,
                    whatsapp_notifications_enabled=whatsapp_enabled,
                )
            )

        return Response(AppointmentResponseSerializer(appt).data, status=status.HTTP_201_CREATED)


# ===========================================================================
# 3. APPOINTMENT STATUS, CANCEL (5-HR RULE), RESCHEDULE
# ===========================================================================

class AppointmentStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsAppointmentParticipant]
    doctor_only_action = True

    @extend_schema(
        tags=["Doctors"],
        summary="Update Appointment Status",
        description="Approve, Reject, or Hold an appointment. Rejection requires rejection_reason.",
        request=AppointmentStatusUpdateSerializer,
        responses={200: AppointmentResponseSerializer},
    )
    def patch(self, request, appointment_id: int):
        appt = Appointment.objects.select_related("doctor").filter(id=appointment_id).first()
        if not appt:
            return Response({"detail": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)

        self.check_object_permissions(request, appt)

        serializer = AppointmentStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        new_status = data["status"]
        if new_status == "REJECTED" and not (data.get("rejection_reason") and data["rejection_reason"].strip()):
            return Response(
                {"detail": "A rejection reason is required when rejecting an appointment."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        appt.status = new_status
        appt.doctor_comment = data.get("doctor_comment")
        appt.rejection_reason = data.get("rejection_reason") if new_status == "REJECTED" else None
        appt.save()

        doctor_full_name = f"Dr. {appt.doctor.firstname} {appt.doctor.lastname}"
        time_str = appt.start_time.strftime("%b %d, %Y at %H:%M")

        if new_status in ("APPROVED", "CONFIRMED"):
            note_text = f' Note: "{appt.doctor_comment}"' if appt.doctor_comment else ""
            pat_msg = f"✅ Your appointment with {doctor_full_name} on {time_str} is {new_status}.{note_text}"
        elif new_status == "REJECTED":
            pat_msg = (
                f'❌ Your appointment request with {doctor_full_name} on {time_str} was declined. '
                f'Reason: "{appt.rejection_reason}".'
            )
        else:
            note_text = f' Note: "{appt.doctor_comment}"' if appt.doctor_comment else ""
            pat_msg = f"⏸️ Your appointment request with {doctor_full_name} on {time_str} has been placed ON HOLD.{note_text}"

        create_in_app_notification(appt.patient_id or 1, "PATIENT", pat_msg)
        return Response(AppointmentResponseSerializer(appt).data, status=status.HTTP_200_OK)


class AppointmentCancelView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsAppointmentParticipant]

    @extend_schema(
        tags=["Patients"],
        summary="Cancel Appointment",
        description="Cancel an appointment enforcing the 5-hour cancellation advance window.",
        request=None,
        responses={200: AppointmentResponseSerializer},
    )
    def patch(self, request, appointment_id: int):
        appt = Appointment.objects.select_related("doctor").filter(id=appointment_id).first()
        if not appt:
            return Response({"detail": "Appointment not found"}, status=status.HTTP_404_NOT_FOUND)

        self.check_object_permissions(request, appt)

        if appt.status == "CANCELLED":
            return Response({"detail": "Appointment is already cancelled."}, status=status.HTTP_400_BAD_REQUEST)

        if appt.status not in ("PENDING", "APPROVED", "CONFIRMED"):
            return Response(
                {"detail": f"Cannot cancel an appointment with status '{appt.status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now()
        hours_until = (normalize_naive_dt(appt.start_time) - now).total_seconds() / 3600.0
        if hours_until < CANCELLATION_WINDOW_HOURS:
            return Response(
                {
                    "detail": (
                        f"Cancellations are only allowed 5+ hours in advance. "
                        f"Your appointment starts in {hours_until:.1f} hours."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        status_before = appt.status
        appt.status = "CANCELLED"
        appt.save()

        doctor_full_name = f"Dr. {appt.doctor.firstname} {appt.doctor.lastname}"
        time_str = appt.start_time.strftime("%b %d, %Y at %H:%M")

        create_in_app_notification(
            appt.doctor_id,
            "DOCTOR",
            f"🚫 Appointment with {appt.patient_name} on {time_str} has been cancelled by the patient.",
        )
        create_in_app_notification(
            appt.patient_id or 1,
            "PATIENT",
            f"🚫 Your appointment with {doctor_full_name} on {time_str} has been cancelled.",
        )

        log_audit_event(
            actor_user_id=request.user.id,
            actor_role=request.user.role,
            action="CANCEL_APPOINTMENT",
            target_resource_id=f"appointment_{appointment_id}",
            result="SUCCESS",
            ip_address=get_client_ip(request),
            details={"status_before": status_before},
        )

        submit_background_task(
            send_status_update_notifications,
            action="CANCELLED",
            doctor_name=doctor_full_name,
            patient_name=appt.patient_name,
            patient_email=request.user.email,
            patient_phone=appt.phone_no,
            doctor_email=appt.doctor.email,
            doctor_phone=appt.doctor.phone,
            original_date=appt.start_time.strftime("%A, %d %B %Y"),
            original_time=appt.start_time.strftime("%H:%M"),
        )

        return Response(AppointmentResponseSerializer(appt).data, status=status.HTTP_200_OK)


class AppointmentRescheduleView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsAppointmentParticipant]

    @extend_schema(
        tags=["Patients"],
        summary="Reschedule Appointment",
        description="Reschedule a PENDING, APPROVED, or CONFIRMED appointment to a new future slot, keep auto-confirmed, increment calendar_sequence, and dispatch Email (.ics) + WhatsApp notifications.",
        request=RescheduleRequestSerializer,
        responses={200: AppointmentResponseSerializer},
    )
    def patch(self, request, appointment_id: int):
        req_lang = _resolve_request_language(request)
        appt = Appointment.objects.select_related("doctor", "patient").filter(id=appointment_id).first()
        if not appt:
            return Response({"detail": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)

        self.check_object_permissions(request, appt)

        serializer = RescheduleRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_start_time = normalize_naive_dt(serializer.validated_data["new_start_time"])
        new_end_time = normalize_naive_dt(serializer.validated_data["new_end_time"])

        if appt.status not in ("PENDING", "APPROVED", "CONFIRMED"):
            return Response(
                {"detail": f"Cannot reschedule an appointment with status '{appt.status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_start_time <= datetime.now():
            return Response(
                {"detail": "New appointment time must be in the future."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_start_time = normalize_naive_dt(appt.start_time)
        if new_start_time == old_start_time:
            return Response(
                {"detail": "The new time slot is the same as the current appointment time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            Doctor.objects.select_for_update().filter(id=appt.doctor_id).first()
            conflict = (
                Appointment.objects.filter(
                    doctor_id=appt.doctor_id,
                    start_time=new_start_time,
                    status__in=["PENDING", "APPROVED", "CONFIRMED"],
                )
                .exclude(id=appointment_id)
                .first()
            )
            if conflict:
                return Response(
                    {"detail": "The selected new time slot is already booked. Please choose another."},
                    status=status.HTTP_409_CONFLICT,
                )

            appt.start_time = new_start_time
            appt.end_time = new_end_time
            appt.status = "CONFIRMED"
            appt.calendar_sequence = (appt.calendar_sequence or 0) + 1
            appt.save()

            doctor_full_name = f"Dr. {appt.doctor.firstname} {appt.doctor.lastname}"
            new_date_str = new_start_time.strftime("%A, %d %B %Y")
            new_time_str = new_start_time.strftime("%H:%M")

            create_in_app_notification(
                appt.patient_id or 1,
                "PATIENT",
                f"Your appointment with {doctor_full_name} has been rescheduled to {new_date_str} at {new_time_str}.",
            )
            create_in_app_notification(
                appt.doctor_id,
                "DOCTOR",
                f"{appt.patient_name} rescheduled their appointment to {new_date_str} at {new_time_str}.",
            )

            whatsapp_enabled = bool(
                (appt.patient and getattr(appt.patient, "whatsapp_notifications_enabled", False))
                or getattr(request.user, "whatsapp_notifications_enabled", False)
            )
            patient_email = (appt.patient.email if appt.patient and appt.patient.email else request.user.email)
            seq_num = appt.calendar_sequence
            clinic_addr = appt.doctor.hospital_address or ""
            transaction.on_commit(
                lambda: submit_background_task(
                    send_status_update_notifications,
                    action="RESCHEDULED",
                    doctor_name=doctor_full_name,
                    patient_name=appt.patient_name,
                    patient_email=patient_email,
                    patient_phone=appt.phone_no,
                    doctor_email=appt.doctor.email,
                    doctor_phone=appt.doctor.phone,
                    original_date=old_start_time.strftime("%A, %d %B %Y"),
                    original_time=old_start_time.strftime("%H:%M"),
                    new_date=new_date_str,
                    new_time=new_time_str,
                    hospital_address=clinic_addr,
                    appointment_id=appt.id,
                    new_start_time=new_start_time,
                    new_end_time=new_end_time,
                    calendar_sequence=seq_num,
                    clinic_name=clinic_addr or "Medora Clinic",
                    language=req_lang,
                    whatsapp_notifications_enabled=whatsapp_enabled,
                    frontend_base_url=settings.FRONTEND_URL,
                )
            )

        log_audit_event(
            actor_user_id=request.user.id,
            actor_role=request.user.role,
            action="RESCHEDULE_APPOINTMENT",
            target_resource_id=f"appointment_{appointment_id}",
            result="SUCCESS",
            ip_address=get_client_ip(request),
            details={
                "old_start_time": old_start_time.isoformat(),
                "new_start_time": new_start_time.isoformat(),
                "calendar_sequence": appt.calendar_sequence,
            },
        )

        return Response(AppointmentResponseSerializer(appt).data, status=status.HTTP_200_OK)


# ===========================================================================
# 4. DOCTOR & PATIENT APPOINTMENT LISTS
# ===========================================================================

class DoctorAppointmentsListView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsDoctorOwner]

    @extend_schema(
        tags=["Doctors"],
        summary="List Doctor Appointments",
        description="Fetch appointments for the authenticated doctor's dashboard with status and date filters.",
        parameters=[
            OpenApiParameter("status", str),
            OpenApiParameter("date", str),
            OpenApiParameter("doctor_id", int),
        ],
        responses={200: AppointmentResponseSerializer(many=True)},
    )
    def get(self, request):
        raw_doc_id = request.query_params.get("doctor_id")
        if raw_doc_id is not None:
            doctor_id = int(raw_doc_id)
        else:
            own_doc = Doctor.objects.filter(user=request.user).first()
            doctor_id = own_doc.id if own_doc else 1

        qs = Appointment.objects.select_related("doctor").filter(doctor_id=doctor_id)

        status_filter = request.query_params.get("status")
        if status_filter and status_filter.upper() != "ALL":
            tokens = [s.strip().upper() for s in status_filter.split(",") if s.strip()]
            if "CALENDAR" in tokens:
                qs = qs.filter(status__in=["CONFIRMED", "APPROVED"])
            elif len(tokens) > 1:
                qs = qs.filter(status__in=tokens)
            elif len(tokens) == 1:
                qs = qs.filter(status=tokens[0])

        date_filter = request.query_params.get("date")
        if date_filter:
            if date_filter.lower() == "today":
                qs = qs.filter(start_time__date=date.today())
            else:
                try:
                    parsed_d = date.fromisoformat(date_filter)
                    qs = qs.filter(start_time__date=parsed_d)
                except ValueError:
                    pass

        qs = qs.order_by("start_time", "-created_at")
        return Response(AppointmentResponseSerializer(qs, many=True).data, status=status.HTTP_200_OK)


class DoctorInboxCountView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Doctors"],
        summary="Doctor Pending Appointment Count",
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        try:
            doctor_id = int(request.query_params.get("doctor_id", 1))
        except (TypeError, ValueError):
            doctor_id = 1
        count = Appointment.objects.filter(doctor_id=doctor_id, status="PENDING").count()
        return Response({"pending_count": count}, status=status.HTTP_200_OK)


class PatientAppointmentsListView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsPatientRole]

    @extend_schema(
        tags=["Patients"],
        summary="List Patient Appointments",
        parameters=[
            OpenApiParameter("patient_id", int),
            OpenApiParameter("status", str),
        ],
        responses={200: AppointmentResponseSerializer(many=True)},
    )
    def get(self, request):
        own_patient = Patient.objects.filter(user=request.user).first()
        raw_patient_id = request.query_params.get("patient_id")

        if raw_patient_id is not None:
            try:
                requested_id = int(raw_patient_id)
            except (TypeError, ValueError):
                requested_id = -1
            if not own_patient or requested_id != own_patient.id:
                log_audit_event(
                    actor_user_id=request.user.id,
                    actor_role=request.user.role,
                    action="ACCESS_BLOCKED",
                    target_resource_id=f"patient_{raw_patient_id}",
                    result="BLOCKED",
                    ip_address=get_client_ip(request),
                    details={"reason": "IDOR attempt on patient appointments"},
                )
                return Response(
                    {"detail": "You are not authorized to view another patient's appointments."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            patient_id = requested_id
        else:
            patient_id = own_patient.id if own_patient else -1

        qs = Appointment.objects.select_related("doctor").filter(patient_id=patient_id)

        status_filter = request.query_params.get("status")
        if status_filter and status_filter.upper() != "ALL":
            tokens = [s.strip().upper() for s in status_filter.split(",") if s.strip()]
            if "CALENDAR" in tokens:
                qs = qs.filter(status__in=["CONFIRMED", "APPROVED"])
            elif len(tokens) > 1:
                qs = qs.filter(status__in=tokens)
            elif len(tokens) == 1:
                qs = qs.filter(status=tokens[0])

        qs = qs.order_by("-start_time", "-created_at")
        return Response(AppointmentResponseSerializer(qs, many=True).data, status=status.HTTP_200_OK)

"""
Doctors, Discovery Search, Schedule Config, Holidays, Reviews, AI Assistant,
Platform Stats, and Admin Doctor/Report/Advertisement Views.
"""

import logging
import math
import os
import re
from datetime import date as date_cls, datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.search import SearchQuery
from django.db import IntegrityError, transaction
from django.db.models import Avg, Case, Count, DecimalField, FloatField, IntegerField, Q, Value, When
from django.db.models.functions import Cast, Coalesce, Concat
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole, RestrictAdminMedicalAccess
from accounts.throttles import DoctorSearchRateThrottle
from appointments.services import parse_time_str
from doctors.models import Advertisement, Doctor, DoctorHoliday, DoctorReview, DoctorSchedule
from doctors.permissions import IsDoctorOwner
from doctors.serializers import (
    AdminDoctorUpdateSerializer,
    AdvertisementCreateSerializer,
    AdvertisementResponseSerializer,
    AdvertisementUpdateSerializer,
    DoctorHolidayCreateSerializer,
    DoctorHolidayResponseSerializer,
    DoctorProfileUpdateSerializer,
    DoctorReviewCreateSerializer,
    DoctorReviewResponseSerializer,
    DoctorScheduleConfigSerializer,
    DoctorScheduleUpdateSerializer,
    DoctorSerializer,
    SymptomDescribeRequestSerializer,
)
from notifications.services import create_in_app_notification

logger = logging.getLogger(__name__)

PAGE_SIZE = 5

SYNONYMS: dict[str, list[str]] = {
    "child": ["pediatrics", "pediatrician", "pediatric"],
    "children": ["pediatrics", "pediatrician", "pediatric"],
    "kid": ["pediatrics", "pediatrician", "pediatric"],
    "baby": ["pediatrics", "pediatrician", "neonatal"],
    "heart": ["cardiology", "cardiologist", "cardiac"],
    "skin": ["dermatology", "dermatologist", "dermatologic"],
    "bone": ["orthopedics", "orthopedic", "orthopaedic"],
    "joint": ["orthopedics", "orthopedic"],
    "brain": ["neurology", "neurologist", "neurological"],
    "nerve": ["neurology", "neurologist"],
    "eye": ["ophthalmology", "ophthalmologist"],
    "vision": ["ophthalmology", "ophthalmologist"],
    "ear": ["ent", "otolaryngology", "otolaryngologist"],
    "nose": ["ent", "otolaryngology"],
    "throat": ["ent", "otolaryngology"],
    "women": ["gynecology", "gynecologist", "obstetrics"],
    "pregnancy": ["gynecology", "gynecologist", "obstetrics"],
    "family": ["general", "practice"],
    "gp": ["general", "practice"],
}

POPULAR_QUERIES = [
    {"text": "child specialist", "category": "Specialist", "subtext": "Pediatrics"},
    {"text": "heart doctor", "category": "Specialist", "subtext": "Cardiology"},
    {"text": "skin doctor", "category": "Specialist", "subtext": "Dermatology"},
    {"text": "bone specialist", "category": "Specialist", "subtext": "Orthopedics"},
    {"text": "eye doctor", "category": "Specialist", "subtext": "Ophthalmology"},
    {"text": "ear nose throat (ENT)", "category": "Specialist", "subtext": "ENT"},
    {"text": "brain specialist", "category": "Specialist", "subtext": "Neurology"},
    {"text": "women specialist", "category": "Specialist", "subtext": "Gynecology"},
    {"text": "general practitioner", "category": "Specialist", "subtext": "Family Medicine / GP"},
]

CLINICAL_CATEGORIES = {
    "Cardiology": [
        "chest pain", "heart", "palpitations", "shortness of breath", "breathlessness",
        "dizziness", "blood pressure", "hypertension", "pulse", "arrhythmia", "fluttering",
    ],
    "Pediatrics": [
        "child", "baby", "infant", "toddler", "vaccine", "growth", "pediatric", "teething",
    ],
    "Dermatology": [
        "skin", "rash", "itch", "acne", "mole", "eczema", "dermatitis", "lesion",
        "redness", "scaling", "psoriasis", "spots", "flaking",
    ],
    "Orthopedics": [
        "bone", "joint", "knee", "back pain", "spine", "fracture", "shoulder", "hip",
        "arthritis", "swelling", "stiffness", "sprain", "ligament", "tendon",
    ],
    "Neurology": [
        "headache", "migraine", "numbness", "tingling", "seizure", "tremor", "memory",
        "nerve", "vertigo", "blackout", "confusion", "lightheaded",
    ],
    "ENT": [
        "ear", "throat", "nose", "sinus", "hearing", "tinnitus", "tonsils", "sore throat",
        "congestion", "nasal", "snoring", "hoarseness",
    ],
    "Ophthalmology": [
        "eye", "vision", "blur", "floaters", "dry eyes", "tearing", "cataract", "glaucoma",
        "squint", "red eye", "irritation",
    ],
    "Gynecology": [
        "period", "menstrual", "pregnancy", "pelvic", "ovary", "cramps", "spotting", "hormonal",
    ],
    "General Practice": [
        "fever", "cough", "fatigue", "tiredness", "weakness", "cold", "flu", "chills",
        "stomach", "nausea", "vomiting", "diarrhea", "appetite", "body ache",
    ],
}


def _expand_query(q: str) -> str:
    words = re.findall(r"[a-zA-Z0-9]+", q.lower())
    terms: set[str] = set()
    for word in words:
        terms.add(word)
        if word in SYNONYMS:
            terms.update(SYNONYMS[word])
    safe = [t for t in terms if re.match(r"^[a-zA-Z0-9]+$", t)]
    return " | ".join(safe)


def _resolve_target_doctor_id(request) -> int:
    raw = request.query_params.get("doctor_id")
    if raw is not None:
        try:
            return int(raw)
        except (TypeError, ValueError):
            return 1
    user = getattr(request, "user", None)
    if user and getattr(user, "is_authenticated", False) and user.role == "DOCTOR":
        own = Doctor.objects.filter(user=user).first()
        if own:
            return own.id
    return 1


# ===========================================================================
# 1. PUBLIC DOCTOR DISCOVERY & STATS
# ===========================================================================

class DoctorSearchView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [DoctorSearchRateThrottle]

    @extend_schema(
        tags=["Doctors"],
        summary="Search & List Doctors",
        description=(
            "Public endpoint. Search approved & active doctors using full-text search with "
            "medical synonym expansion, pincode/location, specialization, date, availability_today, "
            "fee range (min_fee/max_fee), minimum rating (min_rating), and minimum experience (min_experience)."
        ),
        parameters=[
            OpenApiParameter("q", str, description="Free-text search query"),
            OpenApiParameter("pincode", str, description="Area pin-code or location filter"),
            OpenApiParameter("specialization", str, description="Specialization filter"),
            OpenApiParameter("available_today", bool, description="Only show doctors available today"),
            OpenApiParameter("date", str, description="Filter doctors available on YYYY-MM-DD"),
            OpenApiParameter("min_fee", float, description="Minimum consultation fee in EUR"),
            OpenApiParameter("max_fee", float, description="Maximum consultation fee in EUR"),
            OpenApiParameter("min_rating", float, description="Minimum rating (e.g. 4.0)"),
            OpenApiParameter("min_experience", int, description="Minimum years of experience"),
            OpenApiParameter("page", int, description="Page number (>= 1)"),
        ],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        q = request.query_params.get("q")
        pincode = request.query_params.get("pincode")
        specialization = request.query_params.get("specialization")
        available_today = str(request.query_params.get("available_today", "false")).lower() in ("true", "1", "yes")
        date_str = request.query_params.get("date")

        def _parse_float(name: str):
            raw = request.query_params.get(name)
            if raw is None or not str(raw).strip():
                return None
            try:
                return float(str(raw).strip())
            except ValueError:
                return None

        def _parse_int(name: str):
            raw = request.query_params.get(name)
            if raw is None or not str(raw).strip():
                return None
            try:
                return int(float(str(raw).strip()))
            except ValueError:
                return None

        min_fee = _parse_float("min_fee")
        max_fee = _parse_float("max_fee")
        min_rating = _parse_float("min_rating")
        min_experience = _parse_int("min_experience")

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page = 1

        qs = Doctor.objects.filter(approval_status="APPROVED").filter(
            Q(user__is_active=True) | Q(user__isnull=True)
        )

        if q and q.strip():
            tsquery_str = _expand_query(q)
            if tsquery_str:
                qs = qs.filter(
                    search_vector=SearchQuery(tsquery_str, config="english", search_type="raw")
                )

        if pincode and pincode.strip():
            p_clean = pincode.strip()
            qs = qs.filter(Q(area_pincode=p_clean) | Q(hospital_address__icontains=p_clean))

        if specialization and specialization.strip():
            qs = qs.filter(specialization__iexact=specialization.strip())

        target_date = None
        if date_str and date_str.strip():
            try:
                target_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
            except ValueError:
                target_date = None
        elif available_today:
            target_date = date_cls.today()

        if target_date:
            availability_sql = """
            (
              EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(doctors.available_slots) AS slot
                WHERE slot::timestamp::date = %s
              )
              OR (
                NOT EXISTS (
                  SELECT 1 FROM doctor_holidays dh
                  WHERE dh.doctor_id = doctors.id AND dh.holiday_date = %s
                )
                AND trim(to_char(%s::date, 'Day')) = ANY(
                  COALESCE(
                    (SELECT ds.working_days FROM doctor_schedules ds WHERE ds.doctor_id = doctors.id),
                    ARRAY['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
                  )
                )
                AND (
                  SELECT COUNT(*) FROM appointments a
                  WHERE a.doctor_id = doctors.id AND a.start_time::date = %s AND a.status IN ('PENDING', 'APPROVED', 'CONFIRMED')
                ) < COALESCE(
                  (SELECT ds.max_daily_appointments FROM doctor_schedules ds WHERE ds.doctor_id = doctors.id),
                  16
                )
              )
            )
            """
            qs = qs.extra(
                where=[availability_sql],
                params=[target_date, target_date, target_date, target_date],
            )

        qs = qs.annotate(
            effective_fee=Case(
                When(consultation_fee__gt=0, then="consultation_fee"),
                default="fees_euro",
                output_field=DecimalField(max_digits=10, decimal_places=2),
            ),
            effective_experience=Case(
                When(years_of_experience__gt=0, then="years_of_experience"),
                default="experience_years",
                output_field=IntegerField(),
            ),
            rating_avg=Avg("reviews__rating"),
            rating_count=Count("reviews"),
            effective_rating=Coalesce(
                Cast(Avg("reviews__rating"), output_field=FloatField()),
                Cast("rating", output_field=FloatField()),
                Value(4.9, output_field=FloatField()),
            ),
        )

        if min_fee is not None:
            qs = qs.filter(effective_fee__gte=Decimal(str(min_fee)))
        if max_fee is not None:
            qs = qs.filter(effective_fee__lte=Decimal(str(max_fee)))
        if min_experience is not None:
            qs = qs.filter(effective_experience__gte=min_experience)
        if min_rating is not None:
            qs = qs.filter(effective_rating__gte=min_rating)

        total = qs.count()
        offset = (page - 1) * PAGE_SIZE
        rows = list(qs.order_by("-experience_years", "fees_euro")[offset : offset + PAGE_SIZE])

        serializer = DoctorSerializer(
            rows,
            many=True,
            context={"default_rating_avg": 4.9, "default_rating_count": 0},
        )
        total_pages = max(1, math.ceil(total / PAGE_SIZE))

        return Response(
            {
                "doctors": serializer.data,
                "total": total,
                "page": page,
                "page_size": PAGE_SIZE,
                "total_pages": total_pages,
            },
            status=status.HTTP_200_OK,
        )


class DoctorSuggestionsView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [DoctorSearchRateThrottle]

    @extend_schema(
        tags=["Doctors"],
        summary="Autocomplete Search Suggestions",
        description="Public endpoint returning autocomplete suggestions matching medical concepts, specializations, doctors, and clinics.",
        parameters=[OpenApiParameter("q", str, required=True, description="Autocomplete prefix")],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        q_raw = request.query_params.get("q")
        if not q_raw or not q_raw.strip():
            return Response(
                {"detail": "Query parameter 'q' must be at least 1 character."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        query = q_raw.strip().lower()
        suggestions: list[dict] = []
        seen: set[str] = set()

        def add_sug(text: str, category: str, subtext: str | None = None):
            key = text.lower()
            if key not in seen:
                seen.add(key)
                suggestions.append({"text": text, "category": category, "subtext": subtext})

        for item in POPULAR_QUERIES:
            if query in item["text"].lower() or query in (item["subtext"] or "").lower():
                add_sug(item["text"], item["category"], item["subtext"])

        specs = (
            Doctor.objects.filter(approval_status="APPROVED", specialization__icontains=query)
            .values_list("specialization", flat=True)
            .distinct()
            .order_by("specialization")[:4]
        )
        for spec in specs:
            add_sug(spec, "Specialization", "Doctor Specialization")

        docs = (
            Doctor.objects.annotate(full_name=Concat("firstname", Value(" "), "lastname"))
            .filter(
                approval_status="APPROVED",
            )
            .filter(
                Q(firstname__icontains=query)
                | Q(lastname__icontains=query)
                | Q(full_name__icontains=query)
            )
            .order_by("-experience_years")[:4]
        )
        for doc in docs:
            add_sug(f"Dr. {doc.firstname} {doc.lastname}", "Doctor", doc.specialization)

        hosps = (
            Doctor.objects.filter(approval_status="APPROVED")
            .filter(Q(hospital_address__icontains=query) | Q(area_pincode__icontains=query))
            .values("hospital_address", "area_pincode")
            .distinct()[:3]
        )
        for row in hosps:
            hosp = row["hospital_address"].split(",")[0]
            add_sug(hosp, "Hospital / Clinic", f"Pin: {row['area_pincode']}")

        return Response({"suggestions": suggestions[:8]}, status=status.HTTP_200_OK)


class ActivePatientsStatView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Platform Statistics"],
        summary="Active Patient Count",
        description="Lightweight public endpoint returning the count of active registered patients.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        count = User.objects.filter(role="PATIENT", is_active=True).count()
        return Response({"count": count}, status=status.HTTP_200_OK)


# ===========================================================================
# 2. DOCTOR MANAGEMENT VIEWS
# ===========================================================================

class DoctorScheduleConfigView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsDoctorOwner]

    @extend_schema(
        tags=["Doctors"],
        summary="Get Schedule Configuration",
        description="Fetch the authenticated doctor's current schedule configuration.",
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: DoctorScheduleConfigSerializer},
    )
    def get(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        sched, _ = DoctorSchedule.objects.get_or_create(doctor=doc)
        return Response(DoctorScheduleConfigSerializer(sched).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Doctors"],
        summary="Update Schedule Configuration",
        description="Update the doctor's schedule configuration (shifts, breaks, duration, limits).",
        request=DoctorScheduleUpdateSerializer,
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: DoctorScheduleConfigSerializer},
    )
    def put(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = DoctorScheduleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        sched, _ = DoctorSchedule.objects.get_or_create(doctor=doc)
        if data.get("working_days") is not None:
            sched.working_days = data["working_days"]
        if data.get("morning_shift_start"):
            sched.morning_shift_start = parse_time_str(data["morning_shift_start"])
        if data.get("morning_shift_end"):
            sched.morning_shift_end = parse_time_str(data["morning_shift_end"])
        if data.get("evening_shift_start"):
            sched.evening_shift_start = parse_time_str(data["evening_shift_start"])
        if data.get("evening_shift_end"):
            sched.evening_shift_end = parse_time_str(data["evening_shift_end"])
        if data.get("appointment_duration") is not None:
            sched.appointment_duration = data["appointment_duration"]
        if data.get("break_time_start"):
            sched.break_time_start = parse_time_str(data["break_time_start"])
        if data.get("break_time_end"):
            sched.break_time_end = parse_time_str(data["break_time_end"])
        if data.get("max_daily_appointments") is not None:
            sched.max_daily_appointments = data["max_daily_appointments"]
        sched.save()

        return Response(DoctorScheduleConfigSerializer(sched).data, status=status.HTTP_200_OK)


class DoctorHolidaysView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsDoctorOwner]

    @extend_schema(
        tags=["Doctors"],
        summary="List Doctor Holidays",
        description="List all scheduled holidays and leave dates for the authenticated doctor.",
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: DoctorHolidayResponseSerializer(many=True)},
    )
    def get(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        holidays = DoctorHoliday.objects.filter(doctor_id=doctor_id).order_by("holiday_date")
        return Response(DoctorHolidayResponseSerializer(holidays, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Doctors"],
        summary="Add Holiday Date",
        description="Add a holiday or clinic-closed date to the doctor's calendar.",
        request=DoctorHolidayCreateSerializer,
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={201: DoctorHolidayResponseSerializer},
    )
    def post(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        serializer = DoctorHolidayCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            holiday = DoctorHoliday.objects.create(
                doctor_id=doctor_id,
                holiday_date=data["holiday_date"],
                reason=data.get("reason") or "Personal Leave / Clinic Closed",
            )
        except IntegrityError:
            return Response(
                {"detail": "This date is already marked as a holiday."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(DoctorHolidayResponseSerializer(holiday).data, status=status.HTTP_201_CREATED)


class DoctorHolidayDeleteView(APIView):
    permission_classes = [IsAuthenticated, RestrictAdminMedicalAccess, IsDoctorOwner]

    @extend_schema(
        tags=["Doctors"],
        summary="Remove Holiday Date",
        description="Remove a holiday date from the doctor's calendar.",
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: OpenApiTypes.OBJECT},
    )
    def delete(self, request, holiday_id: int):
        doctor_id = _resolve_target_doctor_id(request)
        deleted, _ = DoctorHoliday.objects.filter(id=holiday_id, doctor_id=doctor_id).delete()
        if deleted == 0:
            return Response({"detail": "Holiday not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response({"message": "Holiday date removed successfully."}, status=status.HTTP_200_OK)


class DoctorProfileView(APIView):
    def get_permissions(self):
        if self.request.method == "PUT":
            return [IsAuthenticated(), RestrictAdminMedicalAccess(), IsDoctorOwner()]
        return [IsAuthenticated()]

    @extend_schema(
        tags=["Doctors"],
        summary="Get Doctor Profile",
        description="Fetch a doctor's full profile including ratings and review statistics.",
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: DoctorSerializer},
    )
    def get(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        doc = (
            Doctor.objects.filter(id=doctor_id)
            .annotate(rating_avg=Avg("reviews__rating"), rating_count=Count("reviews"))
            .first()
        )
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        data = DoctorSerializer(
            doc,
            context={"default_rating_avg": 4.9, "default_rating_count": doc.rating_count or 12},
        ).data
        return Response(data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Doctors"],
        summary="Update Doctor Profile",
        description="Update the authenticated doctor's qualifications, experience, clinic details, and fees.",
        request=DoctorProfileUpdateSerializer,
        parameters=[OpenApiParameter("doctor_id", int)],
        responses={200: DoctorSerializer},
    )
    def put(self, request):
        doctor_id = _resolve_target_doctor_id(request)
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = DoctorProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        for field in (
            "qualifications",
            "experience_details",
            "clinic_or_hospital_details",
            "fees_euro",
            "phone",
            "hospital_address",
        ):
            if field in data and data[field] is not None:
                setattr(doc, field, data[field])
        if data.get("fees_euro") is not None:
            doc.consultation_fee = data["fees_euro"]
        doc.save()

        return Response(
            DoctorSerializer(doc, context={"default_rating_avg": 4.9, "default_rating_count": 12}).data,
            status=status.HTTP_200_OK,
        )


class DoctorReviewsView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    @extend_schema(
        tags=["Doctors"],
        summary="Get Doctor Reviews",
        description="Public endpoint. Fetch all patient ratings and reviews for a specific doctor.",
        responses={200: DoctorReviewResponseSerializer(many=True)},
    )
    def get(self, request, doctor_id: int):
        reviews = DoctorReview.objects.filter(doctor_id=doctor_id).order_by("-created_at")
        return Response(DoctorReviewResponseSerializer(reviews, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Doctors"],
        summary="Submit Doctor Review",
        description="Submit a rating and review for a doctor. Requires authentication.",
        request=DoctorReviewCreateSerializer,
        responses={201: DoctorReviewResponseSerializer},
    )
    def post(self, request, doctor_id: int):
        serializer = DoctorReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        review = DoctorReview.objects.create(
            doctor_id=doctor_id,
            patient_id=data.get("patient_id") or 1,
            patient_name=data.get("patient_name") or "Anonymous Patient",
            rating=data["rating"],
            review_text=data.get("review_text") or "",
        )
        avg = DoctorReview.objects.filter(doctor_id=doctor_id).aggregate(avg=Avg("rating"))["avg"]
        if avg is not None:
            Doctor.objects.filter(id=doctor_id).update(rating=Decimal(f"{float(avg):.2f}"))
        return Response(DoctorReviewResponseSerializer(review).data, status=status.HTTP_201_CREATED)


# ===========================================================================
# 3. AI ASSISTANT VIEW
# ===========================================================================

class AIDescribeSymptomsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["AI Assistant"],
        summary="Expand Symptom Keywords",
        description="Expands brief symptom notes into a structured clinical narrative with specialization recommendation.",
        request=SymptomDescribeRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = SymptomDescribeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        raw_text = (data.get("keywords") or "").strip()
        if not raw_text:
            return Response(
                {
                    "formatted_description": "Patient did not specify specific symptoms.",
                    "suggested_specialization": "General Practice",
                    "urgency_level": "Standard",
                },
                status=status.HTTP_200_OK,
            )

        lower_kw = raw_text.lower()
        detected_spec = "General Practice"
        highest_matches = 0
        for spec, terms in CLINICAL_CATEGORIES.items():
            matches = sum(1 for term in terms if term in lower_kw)
            if matches > highest_matches:
                highest_matches = matches
                detected_spec = spec

        urgency = "Standard Consultation"
        if any(
            u in lower_kw
            for u in ["severe", "acute", "sudden", "unbearable", "high fever", "chest pain", "difficulty breathing"]
        ):
            urgency = "Priority / Prompt Attention Recommended"

        cleaned_input = re.sub(r"[^\w\s,\.-]", "", raw_text)
        items = [w.strip().capitalize() for w in re.split(r"[,;]+|\band\b", cleaned_input) if w.strip()]
        bullet_points = "\n".join([f"  • {item}" for item in items[:6]]) if items else f"  • {raw_text}"

        demographic_str = ""
        if data.get("patient_age"):
            demographic_str += f" | Age: {data['patient_age']} yrs"
        if data.get("patient_gender"):
            demographic_str += f" | Gender: {data['patient_gender']}"

        duration_str = f"Duration: {data['duration']}" if data.get("duration") else "Reported timeline: Recent onset"

        formatted = (
            f"Chief Complaint & Clinical Summary:\n"
            f"Patient reports the following primary symptoms:\n"
            f"{bullet_points}\n\n"
            f"Assessment Notes:\n"
            f"• Recommended Specialty: {detected_spec}\n"
            f"• Clinical Urgency: {urgency}\n"
            f"• {duration_str}{demographic_str}\n\n"
            f"Patient Note for Doctor: Please evaluate the presented symptoms and advise on necessary diagnostic tests or treatment protocols."
        )

        return Response(
            {
                "formatted_description": formatted,
                "suggested_specialization": detected_spec,
                "urgency_level": urgency,
            },
            status=status.HTTP_200_OK,
        )


# ===========================================================================
# 4. ADMIN DOCTOR MANAGEMENT, REPORTS & ADVERTISEMENTS
# ===========================================================================

class AdminDoctorListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    target_status = "PENDING"

    @extend_schema(
        tags=["Admin"],
        summary="List Doctors by Approval Status",
        description="List doctors filtered by PENDING, APPROVED, or REJECTED status.",
        responses={200: DoctorSerializer(many=True)},
    )
    def get(self, request):
        docs = Doctor.objects.filter(approval_status=self.target_status).order_by("-created_at")
        serializer = DoctorSerializer(
            docs,
            many=True,
            context={"default_rating_avg": 0, "default_rating_count": 0},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminDoctorApproveView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _approve(self, request, doctor_id: int):
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found."}, status=status.HTTP_404_NOT_FOUND)

        document = request.FILES.get("document")
        doc_url = None
        if document and document.name:
            upload_dir = os.path.join(settings.MEDIA_ROOT, "approval_docs")
            os.makedirs(upload_dir, exist_ok=True)
            clean_filename = (
                f"doc_{doctor_id}_{int(datetime.utcnow().timestamp())}_{document.name.replace(' ', '_')}"
            )
            file_path = os.path.join(upload_dir, clean_filename)
            with open(file_path, "wb+") as destination:
                for chunk in document.chunks():
                    destination.write(chunk)
            doc_url = f"/uploads/approval_docs/{clean_filename}"

        with transaction.atomic():
            doc.approval_status = "APPROVED"
            if doc_url:
                doc.approval_document_url = doc_url
            doc.save()

            if doc.user_id:
                User.objects.filter(id=doc.user_id).update(is_active=True)
                create_in_app_notification(
                    doc.user_id,
                    "DOCTOR",
                    "✅ Your doctor profile has been approved! You are now visible to patients.",
                )

        return Response(
            {
                "message": f"Dr. {doc.firstname} {doc.lastname} has been approved.",
                "approval_document_url": doc_url,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Admin"],
        summary="Approve Doctor Registration",
        request=OpenApiTypes.BINARY,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, doctor_id: int):
        return self._approve(request, doctor_id)

    @extend_schema(
        tags=["Admin"],
        summary="Approve Doctor Registration (PATCH)",
        request=OpenApiTypes.BINARY,
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request, doctor_id: int):
        return self._approve(request, doctor_id)


class AdminDoctorRejectView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(tags=["Admin"], summary="Reject Doctor Registration", request=None, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request, doctor_id: int):
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found."}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            doc.approval_status = "REJECTED"
            doc.save()
            if doc.user_id:
                User.objects.filter(id=doc.user_id).update(is_active=False)
                create_in_app_notification(
                    doc.user_id,
                    "DOCTOR",
                    "❌ Your doctor profile registration has been rejected. Please contact support.",
                )

        return Response(
            {"message": f"Dr. {doc.firstname} {doc.lastname} has been rejected."},
            status=status.HTTP_200_OK,
        )


class AdminDoctorEditView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="Edit Doctor Profile (Admin)",
        request=AdminDoctorUpdateSerializer,
        responses={200: DoctorSerializer},
    )
    def put(self, request, doctor_id: int):
        doc = Doctor.objects.filter(id=doctor_id).first()
        if not doc:
            return Response({"detail": "Doctor not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminDoctorUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        for field in (
            "firstname",
            "lastname",
            "phone",
            "hospital_address",
            "area_pincode",
            "degree",
            "specialization",
            "experience_years",
            "fees_euro",
            "qualifications",
            "experience_details",
            "clinic_or_hospital_details",
        ):
            if field in data and data[field] is not None:
                setattr(doc, field, data[field])
        if data.get("fees_euro") is not None:
            doc.consultation_fee = data["fees_euro"]
        if data.get("experience_years") is not None:
            doc.years_of_experience = data["experience_years"]
        doc.save()

        return Response(
            DoctorSerializer(doc, context={"default_rating_avg": 0, "default_rating_count": 0}).data,
            status=status.HTTP_200_OK,
        )


class AdminDoctorReportsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="Doctor Analytics Report",
        description="Aggregate non-medical analytics per doctor: appointment status counts and estimated revenue.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        rows = (
            Doctor.objects.annotate(
                total_appointments=Count("appointments"),
                approved_count=Count("appointments", filter=Q(appointments__status="APPROVED")),
                rejected_count=Count("appointments", filter=Q(appointments__status="REJECTED")),
                pending_count=Count("appointments", filter=Q(appointments__status="PENDING")),
                cancelled_count=Count(
                    "appointments", filter=Q(appointments__status__in=["CANCELLED", "HOLD"])
                ),
            )
            .order_by("-total_appointments", "firstname")
        )

        reports = []
        for doc in rows:
            fees = doc.fees_euro or Decimal("0.00")
            approved = doc.approved_count or 0
            revenue = Decimal(str(approved)) * Decimal(str(fees))
            reports.append(
                {
                    "doctor_id": doc.id,
                    "doctor_name": f"Dr. {doc.firstname} {doc.lastname}",
                    "email": doc.email,
                    "phone": doc.phone,
                    "specialization": doc.specialization,
                    "hospital_address": doc.hospital_address,
                    "fees_euro": fees,
                    "total_appointments": doc.total_appointments or 0,
                    "approved_count": approved,
                    "rejected_count": doc.rejected_count or 0,
                    "pending_count": doc.pending_count or 0,
                    "cancelled_count": doc.cancelled_count or 0,
                    "estimated_revenue": revenue,
                }
            )

        return Response(reports, status=status.HTTP_200_OK)


class AdminAdsListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(tags=["Admin"], summary="List All Advertisements", responses={200: AdvertisementResponseSerializer(many=True)})
    def get(self, request):
        ads = Advertisement.objects.all().order_by("-created_at")
        return Response(AdvertisementResponseSerializer(ads, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Admin"],
        summary="Create Advertisement",
        request=AdvertisementCreateSerializer,
        responses={201: AdvertisementResponseSerializer},
    )
    def post(self, request):
        serializer = AdvertisementCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        ad = Advertisement.objects.create(
            title=data["title"],
            image_url=data["image_url"],
            target_link=data["target_link"],
            placement_location=data["placement_location"],
            is_active=data.get("is_active", False),
        )
        return Response(AdvertisementResponseSerializer(ad).data, status=status.HTTP_201_CREATED)


class AdminAdDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="Update Advertisement",
        request=AdvertisementUpdateSerializer,
        responses={200: AdvertisementResponseSerializer},
    )
    def put(self, request, ad_id: int):
        ad = Advertisement.objects.filter(id=ad_id).first()
        if not ad:
            return Response({"detail": "Advertisement not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdvertisementUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        for field in ("title", "image_url", "target_link", "placement_location", "is_active"):
            if field in data and data[field] is not None:
                setattr(ad, field, data[field])
        ad.save()
        return Response(AdvertisementResponseSerializer(ad).data, status=status.HTTP_200_OK)

    @extend_schema(tags=["Admin"], summary="Delete Advertisement", responses={200: OpenApiTypes.OBJECT})
    def delete(self, request, ad_id: int):
        ad = Advertisement.objects.filter(id=ad_id).first()
        if not ad:
            return Response({"detail": "Advertisement not found."}, status=status.HTTP_404_NOT_FOUND)
        title = ad.title
        ad.delete()
        return Response(
            {"message": f"Advertisement '{title}' deleted successfully."},
            status=status.HTTP_200_OK,
        )


class PublicActiveAdsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Doctors"],
        summary="Get Active Advertisements",
        parameters=[OpenApiParameter("location", str)],
        responses={200: AdvertisementResponseSerializer(many=True)},
    )
    def get(self, request):
        location = request.query_params.get("location")
        qs = Advertisement.objects.filter(is_active=True)
        if location:
            qs = qs.filter(placement_location=location.upper())
        qs = qs.order_by("-created_at")
        return Response(AdvertisementResponseSerializer(qs, many=True).data, status=status.HTTP_200_OK)

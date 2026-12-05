"""
DRF Serializers for Doctors, Schedules, Holidays, Reviews, Admin Reports, Ads, and AI Symptoms.
"""

import json
from rest_framework import serializers


def _format_time_field(val) -> str:
    if val is None:
        return "09:00:00"
    if isinstance(val, str):
        return val
    return val.strftime("%H:%M:%S")


class DoctorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    firstname = serializers.CharField()
    lastname = serializers.CharField()
    email = serializers.CharField()
    phone = serializers.CharField()
    hospital_address = serializers.CharField()
    area_pincode = serializers.CharField()
    dob = serializers.DateField()
    gender = serializers.CharField()
    degree = serializers.CharField()
    specialization = serializers.CharField()
    license_no = serializers.CharField()
    experience_years = serializers.IntegerField()
    years_of_experience = serializers.SerializerMethodField()
    available_slots = serializers.SerializerMethodField()
    fees_euro = serializers.DecimalField(max_digits=10, decimal_places=2)
    consultation_fee = serializers.SerializerMethodField()
    qualifications = serializers.SerializerMethodField()
    experience_details = serializers.SerializerMethodField()
    clinic_or_hospital_details = serializers.SerializerMethodField()
    approval_status = serializers.SerializerMethodField()
    approval_document_url = serializers.CharField(allow_null=True, required=False)
    rating = serializers.SerializerMethodField()
    rating_avg = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    latitude = serializers.FloatField(allow_null=True, required=False)
    longitude = serializers.FloatField(allow_null=True, required=False)

    def get_available_slots(self, obj) -> list:
        slots = getattr(obj, "available_slots", None)
        if isinstance(slots, str):
            try:
                return json.loads(slots)
            except Exception:
                return []
        return slots if isinstance(slots, list) else []

    def get_qualifications(self, obj) -> str:
        return obj.qualifications or "MD, Board Certified Specialist"

    def get_experience_details(self, obj) -> str:
        return obj.experience_details or ""

    def get_clinic_or_hospital_details(self, obj) -> str:
        return obj.clinic_or_hospital_details or ""

    def get_approval_status(self, obj) -> str:
        return obj.approval_status or "APPROVED"

    def get_years_of_experience(self, obj) -> int:
        val = getattr(obj, "years_of_experience", None)
        return int(val if val else (obj.experience_years or 0))

    def get_consultation_fee(self, obj) -> float:
        val = getattr(obj, "consultation_fee", None)
        if val is not None and float(val) > 0:
            return float(val)
        return float(obj.fees_euro or 0)

    def get_rating(self, obj) -> float:
        return self.get_rating_avg(obj)

    def get_rating_avg(self, obj) -> float:
        val = getattr(obj, "rating_avg", None)
        if val is not None:
            return round(float(val), 1)
        stored = getattr(obj, "rating", None)
        if stored is not None:
            return round(float(stored), 1)
        default_avg = self.context.get("default_rating_avg", 4.9)
        return default_avg

    def get_rating_count(self, obj) -> int:
        val = getattr(obj, "rating_count", None)
        if val is not None:
            return int(val)
        return self.context.get("default_rating_count", 0)


class DoctorProfileUpdateSerializer(serializers.Serializer):
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    fees_euro = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class AdminDoctorUpdateSerializer(serializers.Serializer):
    firstname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    lastname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    degree = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_years = serializers.IntegerField(required=False, allow_null=True)
    fees_euro = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class DoctorScheduleConfigSerializer(serializers.Serializer):
    doctor_id = serializers.IntegerField()
    working_days = serializers.ListField(child=serializers.CharField())
    morning_shift_start = serializers.SerializerMethodField()
    morning_shift_end = serializers.SerializerMethodField()
    evening_shift_start = serializers.SerializerMethodField()
    evening_shift_end = serializers.SerializerMethodField()
    appointment_duration = serializers.IntegerField()
    break_time_start = serializers.SerializerMethodField()
    break_time_end = serializers.SerializerMethodField()
    max_daily_appointments = serializers.IntegerField()

    def get_morning_shift_start(self, obj) -> str:
        return _format_time_field(obj.morning_shift_start)

    def get_morning_shift_end(self, obj) -> str:
        return _format_time_field(obj.morning_shift_end)

    def get_evening_shift_start(self, obj) -> str:
        return _format_time_field(obj.evening_shift_start)

    def get_evening_shift_end(self, obj) -> str:
        return _format_time_field(obj.evening_shift_end)

    def get_break_time_start(self, obj) -> str:
        return _format_time_field(obj.break_time_start)

    def get_break_time_end(self, obj) -> str:
        return _format_time_field(obj.break_time_end)


class DoctorScheduleUpdateSerializer(serializers.Serializer):
    working_days = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    morning_shift_start = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    morning_shift_end = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    evening_shift_start = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    evening_shift_end = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    appointment_duration = serializers.IntegerField(min_value=1, max_value=120, required=False, allow_null=True)
    break_time_start = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    break_time_end = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    max_daily_appointments = serializers.IntegerField(min_value=1, max_value=100, required=False, allow_null=True)


class DoctorHolidayCreateSerializer(serializers.Serializer):
    holiday_date = serializers.DateField()
    reason = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="Personal Leave / Clinic Closed")


class DoctorHolidayResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    doctor_id = serializers.IntegerField()
    holiday_date = serializers.DateField()
    reason = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    def get_reason(self, obj) -> str:
        return obj.reason or ""


class DoctorReviewCreateSerializer(serializers.Serializer):
    patient_id = serializers.IntegerField(required=False, allow_null=True, default=1)
    patient_name = serializers.CharField(required=False, max_length=100, default="Anonymous Patient")
    rating = serializers.IntegerField(min_value=1, max_value=5)
    review_text = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=1000)


class DoctorReviewResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    doctor_id = serializers.IntegerField()
    patient_id = serializers.IntegerField(allow_null=True)
    patient_name = serializers.CharField()
    rating = serializers.IntegerField()
    review_text = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()


class AdvertisementCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    image_url = serializers.CharField()
    target_link = serializers.CharField()
    placement_location = serializers.ChoiceField(
        choices=["HOME_BANNER", "SEARCH_SIDEBAR", "HOME_LEFT", "HOME_RIGHT"]
    )
    is_active = serializers.BooleanField(default=False)


class AdvertisementUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    image_url = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    target_link = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    placement_location = serializers.ChoiceField(
        choices=["HOME_BANNER", "SEARCH_SIDEBAR", "HOME_LEFT", "HOME_RIGHT"],
        required=False,
        allow_null=True,
    )
    is_active = serializers.BooleanField(required=False, allow_null=True)


class AdvertisementResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    image_url = serializers.CharField()
    target_link = serializers.CharField()
    placement_location = serializers.CharField()
    is_active = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class SymptomDescribeRequestSerializer(serializers.Serializer):
    keywords = serializers.CharField(allow_blank=True)
    patient_age = serializers.IntegerField(required=False, allow_null=True)
    patient_gender = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    duration = serializers.CharField(required=False, allow_null=True, allow_blank=True)

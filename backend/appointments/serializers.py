"""
DRF Serializers for Appointment Creation, Instant Booking, Status Updates, Rescheduling, and Responses.
"""

import re
from rest_framework import serializers
from appointments.services import calculate_age

_PHONE_PATTERN = re.compile(r"^[+\d\s\-().]+$")


def _extract_raw_phone(attrs: dict, initial_data) -> str:
    """Resolve explicit phone value from `phone_no` or common alias keys (`mobile_number`, `phone`, `phoneNumber`)."""
    candidates = [attrs.get("phone_no")]
    if isinstance(initial_data, dict):
        for alias in ("mobile_number", "phone", "phoneNumber"):
            if alias in initial_data:
                candidates.append(initial_data.get(alias))

    for val in candidates:
        if val is not None:
            trimmed = str(val).strip()
            if trimmed:
                return trimmed
    return ""


def _extract_profile_phone(user) -> str:
    """Resolve stored phone number from authenticated user or linked Patient/Doctor profile."""
    if not user or not getattr(user, "is_authenticated", False):
        return ""
    for attr in ("phone_no", "mobile_number", "phone"):
        val = getattr(user, attr, None)
        if val is not None and str(val).strip():
            return str(val).strip()

    from accounts.models import Patient
    from doctors.models import Doctor

    pat = Patient.objects.filter(user=user).first() or Patient.objects.filter(email=user.email).first()
    if pat and pat.phone and pat.phone.strip():
        return pat.phone.strip()

    doc = Doctor.objects.filter(user=user).first()
    if doc and doc.phone and doc.phone.strip():
        return doc.phone.strip()
    return ""


def _validate_phone_format(phone_str: str) -> None:
    """Accept international phone strings (with +, spaces, hyphens) containing digits."""
    if not _PHONE_PATTERN.fullmatch(phone_str) or sum(c.isdigit() for c in phone_str) < 4:
        raise serializers.ValidationError({"phone_no": ["Enter a valid phone number."]})
    if len(phone_str) > 20:
        raise serializers.ValidationError({"phone_no": ["Ensure this field has no more than 20 characters."]})


class AppointmentCreateSerializer(serializers.Serializer):
    doctor_id = serializers.IntegerField()
    patient_id = serializers.IntegerField(required=False, allow_null=True, default=1)
    booking_type = serializers.ChoiceField(choices=["SELF", "FAMILY"], default="SELF")
    patient_name = serializers.CharField(max_length=200)
    relationship = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    phone_no = serializers.CharField(max_length=32, required=False, allow_null=True, allow_blank=True, default="")
    gender = serializers.CharField(max_length=10)
    dob = serializers.DateField()
    symptoms_description = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    gdpr_consent = serializers.BooleanField(default=False)
    latitude = serializers.FloatField(required=False, allow_null=True, default=None)
    longitude = serializers.FloatField(required=False, allow_null=True, default=None)

    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None

        candidate = _extract_raw_phone(attrs, self.initial_data)
        if not candidate:
            candidate = _extract_profile_phone(user)

        if not candidate:
            raise serializers.ValidationError({"phone_no": ["This field may not be blank."]})

        _validate_phone_format(candidate)
        attrs["phone_no"] = candidate
        return attrs


class InstantBookRequestSerializer(serializers.Serializer):
    doctor_id = serializers.IntegerField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    patient_name = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    phone_no = serializers.CharField(max_length=32, required=False, allow_null=True, allow_blank=True, default="")
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="Other")
    dob = serializers.DateField(required=False, allow_null=True, default=None)
    symptoms_description = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    booking_type = serializers.ChoiceField(choices=["SELF", "FAMILY"], default="SELF")
    relationship = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    gdpr_consent = serializers.BooleanField(default=True)

    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None
        is_auth_user = bool(user and getattr(user, "is_authenticated", False))

        candidate = _extract_raw_phone(attrs, self.initial_data)
        if candidate:
            _validate_phone_format(candidate)
            attrs["phone_no"] = candidate
        elif is_auth_user:
            profile_phone = _extract_profile_phone(user)
            if not profile_phone:
                raise serializers.ValidationError({"phone_no": ["This field may not be blank."]})
            attrs["phone_no"] = profile_phone
        elif attrs.get("patient_name"):
            raise serializers.ValidationError({"phone_no": ["This field may not be blank."]})
        else:
            attrs["phone_no"] = ""
        return attrs


class AppointmentStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["PENDING", "CONFIRMED", "APPROVED", "REJECTED", "HOLD", "CANCELLED"])
    doctor_comment = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    rejection_reason = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)


class RescheduleRequestSerializer(serializers.Serializer):
    new_start_time = serializers.DateTimeField()
    new_end_time = serializers.DateTimeField()


class AppointmentResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    doctor_id = serializers.IntegerField()
    doctor_name = serializers.SerializerMethodField()
    doctor_specialization = serializers.SerializerMethodField()
    hospital_address = serializers.SerializerMethodField()
    patient_id = serializers.IntegerField(allow_null=True)
    booking_type = serializers.CharField()
    patient_name = serializers.CharField()
    relationship = serializers.CharField(allow_null=True)
    phone_no = serializers.CharField()
    gender = serializers.CharField()
    dob = serializers.DateField()
    age = serializers.SerializerMethodField()
    symptoms_description = serializers.CharField(allow_null=True)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    status = serializers.CharField()
    calendar_sequence = serializers.IntegerField(default=0)
    doctor_comment = serializers.CharField(allow_null=True)
    rejection_reason = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    def get_doctor_name(self, obj) -> str | None:
        if obj.doctor:
            return f"Dr. {obj.doctor.firstname} {obj.doctor.lastname}"
        return None

    def get_doctor_specialization(self, obj) -> str | None:
        return obj.doctor.specialization if obj.doctor else None

    def get_hospital_address(self, obj) -> str | None:
        return obj.doctor.hospital_address if obj.doctor else None

    def get_age(self, obj) -> int | None:
        return calculate_age(obj.dob) if obj.dob else None

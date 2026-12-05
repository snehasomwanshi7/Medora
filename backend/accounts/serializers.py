"""
DRF Serializers for Authentication, OTP, Social Onboarding, Profiles, and Admin User CRUD.
"""

from rest_framework import serializers


class RegisterRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    password = serializers.CharField(min_length=6, max_length=128, write_only=True)
    role = serializers.ChoiceField(choices=["ADMIN", "DOCTOR", "PATIENT"])

    # Patient fields
    firstname = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    lastname = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    home_address = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    dob = serializers.DateField(required=False, allow_null=True, default=None)
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="Other")

    # Doctor fields
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    degree = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    license_no = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    experience_years = serializers.IntegerField(required=False, allow_null=True, default=0)
    fees_euro = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True, default=0
    )
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")


class LoginRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    password = serializers.CharField(max_length=128)


class LoginResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    user_id = serializers.IntegerField()
    email = serializers.CharField()
    role = serializers.CharField()
    is_active = serializers.BooleanField()
    profile_id = serializers.IntegerField(allow_null=True)
    display_name = serializers.CharField(allow_null=True)
    phone = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    phone_no = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    mobile_number = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    dob = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    gender = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class OTPSendRequestSerializer(serializers.Serializer):
    mobile_number = serializers.CharField(min_length=7, max_length=20)


class OTPVerifyRequestSerializer(serializers.Serializer):
    mobile_number = serializers.CharField(min_length=7, max_length=20)
    otp = serializers.CharField(min_length=6, max_length=6)


class OTPVerifyResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    user_id = serializers.IntegerField()
    email = serializers.CharField()
    role = serializers.CharField()
    is_active = serializers.BooleanField()
    profile_id = serializers.IntegerField(allow_null=True)
    display_name = serializers.CharField(allow_null=True)
    phone = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    phone_no = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    mobile_number = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    is_new_user = serializers.BooleanField(default=False)


class ResetPasswordRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    new_password = serializers.CharField(min_length=6, max_length=128)


class SocialLoginRequestSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=["GOOGLE", "APPLE", "FACEBOOK"])
    token = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    id_token = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    email = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    firstname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    lastname = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class CompleteRegistrationRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    role = serializers.ChoiceField(choices=["ADMIN", "DOCTOR", "PATIENT"])
    temp_token = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    provider = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    firstname = serializers.CharField(max_length=100)
    lastname = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=20)
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="Other")
    dob = serializers.DateField(required=False, allow_null=True, default=None)
    home_address = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")

    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    degree = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    license_no = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    experience_years = serializers.IntegerField(required=False, allow_null=True, default=0)
    fees_euro = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True, default="0.00"
    )
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="")


class ProfileUpdateRequestSerializer(serializers.Serializer):
    firstname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    lastname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    dob = serializers.DateField(required=False, allow_null=True)
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    home_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    whatsapp_notifications_enabled = serializers.BooleanField(required=False, allow_null=True)


class UserCreateRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    password = serializers.CharField(min_length=6, max_length=128)
    role = serializers.ChoiceField(choices=["ADMIN", "DOCTOR", "PATIENT"])
    firstname = serializers.CharField(max_length=100)
    lastname = serializers.CharField(max_length=100)
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True, default="Other")
    dob = serializers.DateField(required=False, allow_null=True)
    home_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    degree = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    license_no = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_years = serializers.IntegerField(required=False, allow_null=True, default=0)
    fees_euro = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True, default="0.00"
    )
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    disable_reason_message = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class UserUpdateRequestSerializer(serializers.Serializer):
    email = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    password = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    role = serializers.ChoiceField(choices=["ADMIN", "DOCTOR", "PATIENT"], required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False, allow_null=True)
    disable_reason_message = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    firstname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    lastname = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    gender = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    dob = serializers.DateField(required=False, allow_null=True)
    home_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    hospital_address = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    area_pincode = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    degree = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    specialization = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    license_no = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_years = serializers.IntegerField(required=False, allow_null=True)
    fees_euro = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    qualifications = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    experience_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    clinic_or_hospital_details = serializers.CharField(required=False, allow_null=True, allow_blank=True)

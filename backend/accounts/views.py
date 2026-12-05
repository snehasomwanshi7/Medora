"""
Authentication, OTP, Social Auth, Profile & Admin User CRUD Views.
Maintains strict route, schema, status code, and JWT parity with FastAPI.
"""

import logging
import secrets
import threading
import time as time_module
from datetime import date, datetime
from decimal import Decimal

import jwt
from django.conf import settings
from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import create_jwt
from accounts.hashers import hash_password, verify_password
from accounts.models import Patient, User
from accounts.permissions import IsAdminRole
from accounts.serializers import (
    CompleteRegistrationRequestSerializer,
    LoginRequestSerializer,
    LoginResponseSerializer,
    OTPSendRequestSerializer,
    OTPVerifyRequestSerializer,
    OTPVerifyResponseSerializer,
    ProfileUpdateRequestSerializer,
    RegisterRequestSerializer,
    ResetPasswordRequestSerializer,
    SocialLoginRequestSerializer,
    UserCreateRequestSerializer,
    UserUpdateRequestSerializer,
)
from accounts.throttles import LoginRateThrottle, OtpRateThrottle, RegisterRateThrottle
from appointments.models import Appointment
from compliance.audit import get_client_ip, log_audit_event
from compliance.models import UserConsent
from doctors.models import Doctor, DoctorSchedule
from notifications.services import create_in_app_notification, send_otp_sms, submit_background_task

logger = logging.getLogger(__name__)

MAX_FAILED_ATTEMPTS = 2

# ---------------------------------------------------------------------------
# Thread-safe in-process OTP fallback store (used when REDIS_URL is empty)
# ---------------------------------------------------------------------------
_OTP_STORE: dict[str, dict] = {}
_OTP_LOCK = threading.Lock()


def _store_otp(mobile: str, otp: str) -> None:
    try:
        if settings.REDIS_URL:
            import redis
            r = redis.from_url(settings.REDIS_URL)
            r.setex(f"otp:{mobile}", settings.OTP_EXPIRY_SECONDS, otp)
            return
    except Exception:
        pass
    with _OTP_LOCK:
        _OTP_STORE[mobile] = {
            "otp": otp,
            "expires_at": time_module.time() + settings.OTP_EXPIRY_SECONDS,
        }


def _verify_and_consume_otp(mobile: str, otp: str) -> bool:
    try:
        if settings.REDIS_URL:
            import redis
            r = redis.from_url(settings.REDIS_URL)
            stored = r.get(f"otp:{mobile}")
            if stored and stored.decode() == otp:
                r.delete(f"otp:{mobile}")
                return True
            return False
    except Exception:
        pass
    with _OTP_LOCK:
        entry = _OTP_STORE.get(mobile)
        if not entry:
            return False
        if time_module.time() > entry["expires_at"]:
            del _OTP_STORE[mobile]
            return False
        if entry["otp"] != otp:
            return False
        del _OTP_STORE[mobile]
        return True


def _get_profile_summary(user: User) -> tuple[int | None, str]:
    """Resolve (profile_id, display_name) for any User role."""
    if user.role == "DOCTOR":
        doc = Doctor.objects.filter(user=user).first()
        if doc:
            return doc.id, f"Dr. {doc.firstname} {doc.lastname}".strip()
    elif user.role == "PATIENT":
        pat = Patient.objects.filter(user=user).first()
        if pat:
            return pat.id, f"{pat.firstname} {pat.lastname}".strip()
    elif user.role == "ADMIN":
        return None, "Admin"
    return None, user.email


def _set_jwt_cookie(response: Response, token: str) -> None:
    """Set HttpOnly df_token cookie identical to FastAPI auth flow."""
    response.set_cookie(
        key="df_token",
        value=token,
        httponly=True,
        samesite="Lax",
        secure=not settings.IS_DEV,
        max_age=settings.JWT_EXPIRY_MINUTES * 60,
    )


def _extract_social_identity(data: dict) -> tuple[str | None, str, str]:
    email = data.get("email")
    firstname = data.get("firstname") or ""
    lastname = data.get("lastname") or ""
    raw_token = data.get("id_token") or data.get("token")
    if raw_token:
        try:
            decoded = jwt.decode(raw_token, options={"verify_signature": False})
            email = decoded.get("email") or email
            firstname = decoded.get("given_name") or decoded.get("first_name") or firstname
            lastname = decoded.get("family_name") or decoded.get("last_name") or lastname
            if not firstname and "name" in decoded:
                parts = decoded["name"].split(" ", 1)
                firstname = parts[0]
                if len(parts) > 1:
                    lastname = parts[1]
        except Exception as exc:
            logger.warning(f"Could not parse social token: {exc}")
    return email, firstname, lastname


def _build_admin_user_dict(u: User, doc: Doctor | None, pat: Patient | None) -> dict:
    """Format User + linked Doctor/Patient details into FastAPI's UserResponse JSON."""
    payload = {
        "id": u.id,
        "email": u.email,
        "role": u.role,
        "is_active": u.is_active,
        "disable_reason_message": u.disable_reason_message,
        "failed_login_attempts": u.failed_login_attempts,
        "created_at": u.created_at,
        "profile_id": None,
        "display_name": u.email,
        "approval_status": None,
        "firstname": None,
        "lastname": None,
        "phone": None,
        "gender": None,
        "dob": None,
        "home_address": None,
        "hospital_address": None,
        "area_pincode": None,
        "degree": None,
        "specialization": None,
        "license_no": None,
        "experience_years": None,
        "fees_euro": None,
        "qualifications": None,
        "experience_details": None,
        "clinic_or_hospital_details": None,
    }
    if u.role == "DOCTOR" and doc:
        payload.update(
            {
                "profile_id": doc.id,
                "firstname": doc.firstname,
                "lastname": doc.lastname,
                "display_name": f"Dr. {doc.firstname} {doc.lastname}",
                "approval_status": doc.approval_status,
                "phone": doc.phone,
                "gender": doc.gender,
                "dob": doc.dob,
                "hospital_address": doc.hospital_address,
                "area_pincode": doc.area_pincode,
                "degree": doc.degree,
                "specialization": doc.specialization,
                "license_no": doc.license_no,
                "experience_years": doc.experience_years,
                "fees_euro": doc.fees_euro,
                "qualifications": doc.qualifications,
                "experience_details": doc.experience_details,
                "clinic_or_hospital_details": doc.clinic_or_hospital_details,
            }
        )
    elif u.role == "PATIENT" and pat:
        payload.update(
            {
                "profile_id": pat.id,
                "firstname": pat.firstname,
                "lastname": pat.lastname,
                "display_name": f"{pat.firstname} {pat.lastname}",
                "phone": pat.phone,
                "gender": pat.gender,
                "dob": pat.dob,
                "home_address": pat.home_address,
                "area_pincode": pat.area_pincode,
            }
        )
    elif u.role == "ADMIN":
        payload["display_name"] = "System Administrator"
    return payload


# ===========================================================================
# AUTHENTICATION VIEWS
# ===========================================================================

class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Register New User",
        description=(
            "Register a new Patient or Doctor account. "
            "Patients are activated immediately; Doctors require admin approval before login."
        ),
        request=RegisterRequestSerializer,
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = RegisterRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        email_clean = data["email"].lower().strip()
        role = data["role"]

        if User.objects.filter(email=email_clean).exists():
            return Response({"detail": "Email already registered."}, status=status.HTTP_409_CONFLICT)

        if role == "ADMIN":
            return Response(
                {"detail": "Admin accounts cannot be self-registered."},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_active = role == "PATIENT"
        pw_hash = hash_password(data["password"])

        profile_id = None
        firstname = (data.get("firstname") or "").strip()
        lastname = (data.get("lastname") or "").strip()

        with transaction.atomic():
            user = User.objects.create(
                email=email_clean,
                password_hash=pw_hash,
                role=role,
                is_active=is_active,
            )

            if role == "PATIENT":
                pat = Patient.objects.create(
                    user=user,
                    firstname=firstname,
                    lastname=lastname,
                    email=email_clean,
                    phone=(data.get("phone") or "").strip(),
                    home_address=data.get("home_address") or "",
                    area_pincode=data.get("area_pincode") or "",
                    dob=data.get("dob") or date.today(),
                    gender=data.get("gender") or "Other",
                )
                profile_id = pat.id
            elif role == "DOCTOR":
                doc = Doctor.objects.create(
                    user=user,
                    firstname=firstname,
                    lastname=lastname,
                    email=email_clean,
                    phone=(data.get("phone") or "").strip(),
                    hospital_address=data.get("hospital_address") or "",
                    area_pincode=data.get("area_pincode") or "",
                    dob=data.get("dob") or date.today(),
                    gender=data.get("gender") or "Other",
                    degree=data.get("degree") or "",
                    specialization=data.get("specialization") or "General Practice",
                    license_no=data.get("license_no") or "",
                    experience_years=data.get("experience_years") or 0,
                    fees_euro=data.get("fees_euro") or Decimal("0.00"),
                    qualifications=data.get("qualifications") or "",
                    experience_details=data.get("experience_details") or "",
                    clinic_or_hospital_details=data.get("clinic_or_hospital_details") or "",
                    approval_status="PENDING",
                )
                profile_id = doc.id
                display_name = f"Dr. {firstname} {lastname}".strip()
                DoctorSchedule.objects.get_or_create(doctor=doc)

                for admin_user in User.objects.filter(role="ADMIN"):
                    create_in_app_notification(
                        admin_user.id,
                        "ADMIN",
                        f"🆕 New doctor registration: {display_name} ({data.get('specialization') or 'General'}) is awaiting approval.",
                    )

        msg = (
            "Registration submitted. Your profile is pending admin approval."
            if role == "DOCTOR"
            else "Registration successful."
        )
        return Response(
            {
                "message": msg,
                "user_id": user.id,
                "profile_id": profile_id,
                "role": role,
                "is_active": is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="User Login",
        description=(
            "Authenticate with email and password. Returns a JWT access token. "
            "Implements 2-attempt lockout (HTTP 423) and 5 req/min IP rate limit."
        ),
        request=LoginRequestSerializer,
        responses={200: LoginResponseSerializer},
    )
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email_clean = serializer.validated_data["email"].lower().strip()
        password = serializer.validated_data["password"]
        client_ip = get_client_ip(request)

        user = User.objects.filter(email=email_clean).first()
        if not user:
            log_audit_event(
                actor_user_id=None,
                actor_role=None,
                action="LOGIN_FAILED",
                target_resource_id=email_clean,
                result="ERROR",
                ip_address=client_ip,
                details={"reason": "User not found"},
            )
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="LOGIN_FAILED",
                target_resource_id=email_clean,
                result="BLOCKED",
                ip_address=client_ip,
                details={"reason": "Account locked due to too many failed attempts"},
            )
            return Response(
                {"detail": "Account locked due to too many failed login attempts. Please reset your password."},
                status=423,
            )

        if not verify_password(password, user.password_hash):
            new_attempts = user.failed_login_attempts + 1
            User.objects.filter(id=user.id).update(failed_login_attempts=new_attempts)
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="LOGIN_FAILED",
                target_resource_id=email_clean,
                result="ERROR",
                ip_address=client_ip,
                details={"reason": "Invalid password", "attempts": new_attempts},
            )
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            doc = Doctor.objects.filter(user=user).first()
            if doc and doc.approval_status == "PENDING":
                return Response(
                    {"detail": "Your doctor profile is pending admin approval."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            custom_msg = user.disable_reason_message or "Account is deactivated. Please contact support."
            return Response({"detail": custom_msg}, status=status.HTTP_403_FORBIDDEN)

        User.objects.filter(id=user.id).update(failed_login_attempts=0)

        profile_id, display_name = _get_profile_summary(user)
        me_payload = _serialize_me(user)
        token = create_jwt(user.id, user.email, user.role)

        logger.info(
            f"User authentication successful: email={user.email}, role={user.role}, user_id={user.id}"
        )

        log_audit_event(
            actor_user_id=user.id,
            actor_role=user.role,
            action="LOGIN",
            target_resource_id=email_clean,
            result="SUCCESS",
            ip_address=client_ip,
            details={},
        )

        response = Response(
            {
                "token": token,
                "user_id": user.id,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
                "profile_id": profile_id,
                "display_name": display_name or user.email,
                "phone": me_payload.get("phone", ""),
                "phone_no": me_payload.get("phone", ""),
                "mobile_number": me_payload.get("phone", ""),
                "dob": me_payload.get("dob"),
                "gender": me_payload.get("gender"),
            },
            status=status.HTTP_200_OK,
        )
        _set_jwt_cookie(response, token)
        return response


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Reset Password",
        description="Reset a user's password by email and clear the failed login attempt counter.",
        request=ResetPasswordRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = ResetPasswordRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip()
        new_password = serializer.validated_data["new_password"]

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            return Response(
                {"detail": "No account found with that email."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not user.is_active:
            log_audit_event(
                actor_user_id=user.id,
                actor_role=user.role,
                action="LOGIN_FAILED",
                target_resource_id=email,
                result="BLOCKED",
                ip_address=get_client_ip(request),
                details={"reason": "Account is deactivated or pending approval"},
            )
            return Response(
                {"detail": "Account is deactivated or pending approval."},
                status=status.HTTP_403_FORBIDDEN,
            )

        pw_hash = hash_password(new_password)
        User.objects.filter(id=user.id).update(password_hash=pw_hash, failed_login_attempts=0)
        return Response(
            {"message": "Password has been reset successfully. You can now log in."},
            status=status.HTTP_200_OK,
        )


def _sync_whatsapp_preference(request, user: User, pat: Patient | None, enabled: bool) -> None:
    """Persist WhatsApp notification opt-in/out on User + Patient and log immutable UserConsent on toggle."""
    prev_val = bool(pat.whatsapp_notifications_enabled) if pat is not None else bool(user.whatsapp_notifications_enabled)
    now_dt = datetime.now()

    user.whatsapp_notifications_enabled = bool(enabled)
    if enabled and not prev_val:
        user.whatsapp_opt_in_at = now_dt
    elif enabled and user.whatsapp_opt_in_at is None:
        user.whatsapp_opt_in_at = now_dt
    user.save(update_fields=["whatsapp_notifications_enabled", "whatsapp_opt_in_at"])

    if pat is not None:
        pat.whatsapp_notifications_enabled = bool(enabled)
        if enabled and not prev_val:
            pat.whatsapp_opt_in_at = now_dt
        elif enabled and pat.whatsapp_opt_in_at is None:
            pat.whatsapp_opt_in_at = now_dt
        pat.save(update_fields=["whatsapp_notifications_enabled", "whatsapp_opt_in_at"])

    has_existing = UserConsent.objects.filter(user=user, consent_type="WHATSAPP_NOTIFICATIONS").exists()
    if bool(enabled) != prev_val or not has_existing:
        UserConsent.objects.create(
            user=user,
            consent_type="WHATSAPP_NOTIFICATIONS",
            is_granted=bool(enabled),
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT"),
        )


def _serialize_me(user: User) -> dict:
    profile_id, display_name = _get_profile_summary(user)
    phone = ""
    dob_str = None
    gender_val = None
    whatsapp_enabled = bool(user.whatsapp_notifications_enabled)
    whatsapp_opt_in_at = user.whatsapp_opt_in_at

    if user.role == "PATIENT":
        pat = Patient.objects.filter(user=user).first()
        if pat:
            phone = pat.phone or ""
            dob_str = str(pat.dob) if pat.dob else None
            gender_val = pat.gender or None
            whatsapp_enabled = bool(pat.whatsapp_notifications_enabled)
            whatsapp_opt_in_at = pat.whatsapp_opt_in_at or whatsapp_opt_in_at
    elif user.role == "DOCTOR":
        doc = Doctor.objects.filter(user=user).first()
        if doc:
            phone = doc.phone or ""
            dob_str = str(doc.dob) if doc.dob else None
            gender_val = doc.gender or None

    return {
        "user_id": user.id,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "profile_id": profile_id,
        "display_name": display_name or user.email,
        "phone": phone,
        "phone_no": phone,
        "mobile_number": phone,
        "dob": dob_str,
        "gender": gender_val,
        "whatsapp_notifications_enabled": whatsapp_enabled,
        "whatsapp_opt_in_at": whatsapp_opt_in_at.isoformat() if whatsapp_opt_in_at else None,
    }


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Authentication"],
        summary="Get Current User",
        description="Returns the currently authenticated user's profile info, role, WhatsApp opt-in status, and linked profile ID.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        return Response(_serialize_me(request.user), status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Authentication"],
        summary="Update Current User Settings",
        description="Partially update the current user's profile fields such as mobile number or WhatsApp notification opt-in.",
        request=ProfileUpdateRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request):
        serializer = ProfileUpdateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        pat = Patient.objects.filter(user=user).first() if user.role == "PATIENT" else None

        if pat is not None:
            for field in ("firstname", "lastname", "phone", "home_address", "area_pincode", "dob", "gender"):
                if field in data and data[field] is not None:
                    setattr(pat, field, data[field])
            pat.save()
        elif user.role == "DOCTOR":
            doc = Doctor.objects.filter(user=user).first()
            if doc and data.get("phone") is not None:
                doc.phone = data["phone"]
                doc.save()

        if "whatsapp_notifications_enabled" in data and data["whatsapp_notifications_enabled"] is not None:
            _sync_whatsapp_preference(request, user, pat, bool(data["whatsapp_notifications_enabled"]))

        return Response(_serialize_me(user), status=status.HTTP_200_OK)


class SocialLoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Social Login (Google / Apple / Facebook)",
        description=(
            "Authenticate via social provider. Returns JWT (200) for existing users, "
            "or 202 Accepted with `requires_onboarding=True` for new users."
        ),
        request=SocialLoginRequestSerializer,
        responses={200: OpenApiTypes.OBJECT, 202: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = SocialLoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        email, firstname, lastname = _extract_social_identity(data)
        if not email:
            return Response(
                {"detail": "Social authentication failed: no email address provided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email_clean = email.lower().strip()
        user = User.objects.filter(email=email_clean).first()

        if user:
            if not user.is_active:
                if user.role == "DOCTOR":
                    doc = Doctor.objects.filter(user=user).first()
                    if doc and doc.approval_status == "PENDING":
                        return Response(
                            {"detail": "Your doctor profile is pending admin approval."},
                            status=status.HTTP_403_FORBIDDEN,
                        )
                return Response(
                    {"detail": "Account is deactivated. Contact admin."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            User.objects.filter(id=user.id).update(failed_login_attempts=0)
            profile_id, display_name = _get_profile_summary(user)
            token = create_jwt(user.id, user.email, user.role)

            return Response(
                {
                    "requires_onboarding": False,
                    "token": token,
                    "user_id": user.id,
                    "email": user.email,
                    "role": user.role,
                    "is_active": user.is_active,
                    "profile_id": profile_id,
                    "display_name": display_name or user.email,
                    "firstname": None,
                    "lastname": None,
                    "provider": data["provider"],
                    "temp_token": None,
                    "message": None,
                },
                status=status.HTTP_200_OK,
            )

        temp_token = create_jwt(0, email_clean, "ONBOARDING")
        return Response(
            {
                "requires_onboarding": True,
                "token": None,
                "user_id": None,
                "email": email_clean,
                "role": None,
                "is_active": None,
                "profile_id": None,
                "display_name": None,
                "firstname": firstname,
                "lastname": lastname,
                "provider": data["provider"],
                "temp_token": temp_token,
                "message": "New user detected. Please complete your onboarding profile.",
            },
            status=status.HTTP_202_ACCEPTED,
        )


class CompleteRegistrationView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Complete Onboarding Registration",
        description="Finalize registration for social login users and create Patient or Doctor profile.",
        request=CompleteRegistrationRequestSerializer,
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = CompleteRegistrationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        email_clean = data["email"].lower().strip()
        if User.objects.filter(email=email_clean).exists():
            return Response(
                {"detail": "An account with this email already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        role = data["role"]
        if role == "ADMIN":
            return Response(
                {"detail": "Admin accounts cannot be self-registered."},
                status=status.HTTP_403_FORBIDDEN,
            )

        pw_hash = hash_password(secrets.token_urlsafe(32))
        is_active = role != "DOCTOR"
        firstname = data["firstname"].strip()
        lastname = data["lastname"].strip()

        profile_id = None
        display_name = None
        token = None

        with transaction.atomic():
            user = User.objects.create(
                email=email_clean,
                password_hash=pw_hash,
                role=role,
                is_active=is_active,
            )

            if role == "PATIENT":
                pat = Patient.objects.create(
                    user=user,
                    firstname=firstname,
                    lastname=lastname,
                    email=email_clean,
                    phone=data["phone"].strip(),
                    home_address=data.get("home_address") or "",
                    area_pincode=data.get("area_pincode") or "",
                    dob=data.get("dob") or date.today(),
                    gender=data.get("gender") or "Other",
                )
                profile_id = pat.id
                display_name = f"{firstname} {lastname}".strip()
                token = create_jwt(user.id, email_clean, "PATIENT")
            elif role == "DOCTOR":
                doc = Doctor.objects.create(
                    user=user,
                    firstname=firstname,
                    lastname=lastname,
                    email=email_clean,
                    phone=data["phone"].strip(),
                    hospital_address=data.get("hospital_address") or "",
                    area_pincode=data.get("area_pincode") or "",
                    dob=data.get("dob") or date.today(),
                    gender=data.get("gender") or "Other",
                    degree=data.get("degree") or "MBBS",
                    specialization=data.get("specialization") or "General Practice",
                    license_no=data.get("license_no") or f"LIC-{secrets.token_hex(4).upper()}",
                    experience_years=data.get("experience_years") or 0,
                    fees_euro=data.get("fees_euro") or Decimal("0.00"),
                    qualifications=data.get("qualifications") or "MD, Board Certified Specialist",
                    experience_details=data.get("experience_details") or "",
                    clinic_or_hospital_details=data.get("clinic_or_hospital_details") or "",
                    approval_status="PENDING",
                )
                profile_id = doc.id
                display_name = f"Dr. {firstname} {lastname}".strip()
                DoctorSchedule.objects.get_or_create(doctor=doc)
                for admin_user in User.objects.filter(role="ADMIN"):
                    create_in_app_notification(
                        admin_user.id,
                        "ADMIN",
                        f"🆕 New doctor registration: {display_name} ({data.get('specialization') or 'General'}) is awaiting approval.",
                    )

        return Response(
            {
                "message": (
                    "Registration successful."
                    if is_active
                    else "Registration submitted. Your doctor profile is pending admin approval."
                ),
                "token": token,
                "user_id": user.id,
                "profile_id": profile_id,
                "email": email_clean,
                "role": role,
                "is_active": is_active,
                "display_name": display_name or email_clean,
            },
            status=status.HTTP_201_CREATED,
        )


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Authentication"],
        summary="Get Profile for Editing",
        description="Fetch the current authenticated user's editable profile details.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        user = request.user
        profile_data = {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "whatsapp_notifications_enabled": bool(user.whatsapp_notifications_enabled),
            "whatsapp_opt_in_at": user.whatsapp_opt_in_at.isoformat() if user.whatsapp_opt_in_at else None,
        }
        if user.role == "PATIENT":
            pat = Patient.objects.filter(user=user).first()
            if pat:
                profile_data.update(
                    {
                        "profile_id": pat.id,
                        "firstname": pat.firstname,
                        "lastname": pat.lastname,
                        "phone": pat.phone,
                        "dob": str(pat.dob) if pat.dob else "",
                        "gender": pat.gender,
                        "home_address": pat.home_address,
                        "area_pincode": pat.area_pincode,
                        "whatsapp_notifications_enabled": bool(pat.whatsapp_notifications_enabled),
                        "whatsapp_opt_in_at": (
                            (pat.whatsapp_opt_in_at or user.whatsapp_opt_in_at).isoformat()
                            if (pat.whatsapp_opt_in_at or user.whatsapp_opt_in_at)
                            else None
                        ),
                    }
                )
        elif user.role == "DOCTOR":
            doc = Doctor.objects.filter(user=user).first()
            if doc:
                profile_data.update(
                    {
                        "profile_id": doc.id,
                        "firstname": doc.firstname,
                        "lastname": doc.lastname,
                        "phone": doc.phone,
                        "dob": str(doc.dob) if doc.dob else "",
                        "gender": doc.gender,
                        "hospital_address": doc.hospital_address,
                        "area_pincode": doc.area_pincode,
                        "specialization": doc.specialization,
                        "degree": doc.degree,
                        "license_no": doc.license_no,
                        "experience_years": doc.experience_years,
                        "fees_euro": float(doc.fees_euro),
                        "qualifications": doc.qualifications,
                        "clinic_or_hospital_details": doc.clinic_or_hospital_details,
                    }
                )
        return Response(profile_data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Authentication"],
        summary="Update Profile Details",
        description="Update the authenticated user's personal, professional, and WhatsApp notification preferences.",
        request=ProfileUpdateRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def put(self, request):
        serializer = ProfileUpdateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        pat = Patient.objects.filter(user=user).first() if user.role == "PATIENT" else None

        if pat is not None:
            for field in ("firstname", "lastname", "phone", "home_address", "area_pincode", "dob", "gender"):
                if field in data and data[field] is not None:
                    setattr(pat, field, data[field])
            pat.save()
        elif user.role == "DOCTOR":
            doc = Doctor.objects.filter(user=user).first()
            if doc:
                for field in (
                    "firstname",
                    "lastname",
                    "phone",
                    "hospital_address",
                    "area_pincode",
                    "dob",
                    "gender",
                    "specialization",
                    "qualifications",
                    "clinic_or_hospital_details",
                ):
                    if field in data and data[field] is not None:
                        setattr(doc, field, data[field])
                doc.save()

        if "whatsapp_notifications_enabled" in data and data["whatsapp_notifications_enabled"] is not None:
            _sync_whatsapp_preference(request, user, pat, bool(data["whatsapp_notifications_enabled"]))

        return Response(
            {
                "message": "Profile details updated successfully.",
                "whatsapp_notifications_enabled": bool(
                    pat.whatsapp_notifications_enabled if pat is not None else user.whatsapp_notifications_enabled
                ),
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Authentication"],
        summary="Partially Update Profile Details",
        description="Partially update the authenticated user's profile details and WhatsApp opt-in.",
        request=ProfileUpdateRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request):
        return self.put(request)


class SendOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [OtpRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Send Mobile OTP",
        description="Generate and dispatch a 6-digit OTP to the given mobile number with 5-minute TTL.",
        request=OTPSendRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = OTPSendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mobile_number = serializer.validated_data["mobile_number"]

        otp_code = str(secrets.randbelow(900000) + 100000)
        _store_otp(mobile_number, otp_code)

        submit_background_task(send_otp_sms, mobile_number, otp_code)

        logger.info(f"[OTP] Sent to {mobile_number[:4]}*** (OTP hidden)")
        return Response(
            {
                "message": "OTP sent successfully. Please check your SMS.",
                "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
            },
            status=status.HTTP_200_OK,
        )


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [OtpRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Verify Mobile OTP",
        description="Validate 6-digit OTP. Logs in existing Patient or auto-creates a new active Patient account and returns JWT.",
        request=OTPVerifyRequestSerializer,
        responses={200: OTPVerifyResponseSerializer},
    )
    def post(self, request):
        serializer = OTPVerifyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mobile_number = serializer.validated_data["mobile_number"]
        otp = serializer.validated_data["otp"]

        if not _verify_and_consume_otp(mobile_number, otp):
            return Response(
                {"detail": "Invalid or expired OTP. Please request a new code."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        is_new_user = False
        pat = Patient.objects.select_related("user").filter(phone=mobile_number, user__isnull=False).first()

        if pat and pat.user:
            user = pat.user
            user_id = user.id
            profile_id = pat.id
            email = user.email
            display_name = f"{pat.firstname} {pat.lastname}".strip()
            role = "PATIENT"
        else:
            is_new_user = True
            email_clean = f"mobile_{secrets.token_hex(6)}@docfinder.otp"
            pw_hash = hash_password(secrets.token_urlsafe(24))
            with transaction.atomic():
                user = User.objects.create(
                    email=email_clean,
                    password_hash=pw_hash,
                    role="PATIENT",
                    is_active=True,
                )
                pat = Patient.objects.create(
                    user=user,
                    firstname="Patient",
                    lastname=mobile_number[-4:],
                    email=email_clean,
                    phone=mobile_number,
                    home_address="",
                    area_pincode="",
                    dob=date.today(),
                    gender="Other",
                )
            user_id = user.id
            profile_id = pat.id
            email = email_clean
            display_name = f"Patient {mobile_number[-4:]}"
            role = "PATIENT"

        token = create_jwt(user_id, email, role)
        logger.info(
            f"[OTP] Login successful for mobile {mobile_number[:4]}***, user_id={user_id}, new={is_new_user}"
        )

        response = Response(
            {
                "token": token,
                "user_id": user_id,
                "email": email,
                "role": role,
                "is_active": True,
                "profile_id": profile_id,
                "display_name": display_name,
                "phone": mobile_number,
                "phone_no": mobile_number,
                "mobile_number": mobile_number,
                "is_new_user": is_new_user,
            },
            status=status.HTTP_200_OK,
        )
        _set_jwt_cookie(response, token)
        return response


# ===========================================================================
# ADMIN USER MANAGEMENT VIEWS
# ===========================================================================

class AdminUsersListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="List All Users",
        description="List all users with complete linked profile information. Supports filtering by role.",
        parameters=[OpenApiParameter("role", str, description="Filter by ADMIN, DOCTOR, or PATIENT")],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        role_param = request.query_params.get("role")
        users_qs = User.objects.all().order_by("-created_at")
        if role_param and role_param.upper() in ("ADMIN", "DOCTOR", "PATIENT"):
            users_qs = users_qs.filter(role=role_param.upper())

        users_list = list(users_qs)
        user_ids = [u.id for u in users_list]
        doctors_by_uid = {d.user_id: d for d in Doctor.objects.filter(user_id__in=user_ids)}
        patients_by_uid = {p.user_id: p for p in Patient.objects.filter(user_id__in=user_ids)}

        results = [
            _build_admin_user_dict(u, doctors_by_uid.get(u.id), patients_by_uid.get(u.id))
            for u in users_list
        ]
        return Response(results, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Admin"],
        summary="Create User (Admin)",
        description="Admin creates a new Patient or Doctor user. Doctor accounts are pre-approved.",
        request=UserCreateRequestSerializer,
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        serializer = UserCreateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        email_clean = data["email"].lower().strip()
        if User.objects.filter(email=email_clean).exists():
            return Response(
                {"detail": "A user with this email address already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        pw_hash = hash_password(data["password"])
        user_role = data["role"]
        doc = None
        pat = None

        with transaction.atomic():
            user = User.objects.create(
                email=email_clean,
                password_hash=pw_hash,
                role=user_role,
                is_active=True,
                disable_reason_message=data.get("disable_reason_message"),
            )
            if user_role == "PATIENT":
                pat = Patient.objects.create(
                    user=user,
                    firstname=data["firstname"],
                    lastname=data["lastname"],
                    email=email_clean,
                    phone=data.get("phone") or "+49-30-0000000",
                    home_address=data.get("home_address") or "Standard Address, Berlin",
                    area_pincode=data.get("area_pincode") or "10117",
                    dob=data.get("dob") or date(1995, 1, 1),
                    gender=data.get("gender") or "Other",
                )
            elif user_role == "DOCTOR":
                license_no = data.get("license_no") or f"LIC-{user.id:04d}-{int(datetime.utcnow().timestamp()) % 10000}"
                doc = Doctor.objects.create(
                    user=user,
                    firstname=data["firstname"],
                    lastname=data["lastname"],
                    email=email_clean,
                    phone=data.get("phone") or "+49-30-0000000",
                    hospital_address=data.get("hospital_address") or "City Medical Center, Berlin",
                    area_pincode=data.get("area_pincode") or "10117",
                    dob=data.get("dob") or date(1985, 1, 1),
                    gender=data.get("gender") or "Male",
                    degree=data.get("degree") or "MBBS, MD",
                    specialization=data.get("specialization") or "General Medicine",
                    license_no=license_no,
                    experience_years=data.get("experience_years") or 5,
                    fees_euro=data.get("fees_euro") or Decimal("80.00"),
                    qualifications=data.get("qualifications") or "Board Certified Specialist",
                    experience_details=data.get("experience_details") or "Extensive clinical experience.",
                    clinic_or_hospital_details=data.get("clinic_or_hospital_details") or "Modern clinic facilities.",
                    approval_status="APPROVED",
                )
                DoctorSchedule.objects.get_or_create(doctor=doc)

        return Response(_build_admin_user_dict(user, doc, pat), status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="Update User (Admin)",
        description="Admin updates user record and associated patient/doctor profile.",
        request=UserUpdateRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def put(self, request, user_id: int):
        user = User.objects.filter(id=user_id).first()
        if not user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = UserUpdateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        email = data["email"].lower().strip() if data.get("email") else user.email
        is_active = data["is_active"] if data.get("is_active") is not None else user.is_active
        role = data.get("role") or user.role

        with transaction.atomic():
            user.email = email
            user.role = role
            user.is_active = is_active
            if data.get("password"):
                user.password_hash = hash_password(data["password"])
            if "disable_reason_message" in data and data["disable_reason_message"] is not None:
                user.disable_reason_message = data["disable_reason_message"]
            user.save()

            if role == "PATIENT":
                pat = Patient.objects.filter(user=user).first()
                if pat:
                    pat.email = email
                    for field in ("firstname", "lastname", "phone", "home_address", "area_pincode", "dob", "gender"):
                        if field in data and data[field] is not None:
                            setattr(pat, field, data[field])
                    pat.save()
            elif role == "DOCTOR":
                doc = Doctor.objects.filter(user=user).first()
                if doc:
                    doc.email = email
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
                    doc.save()

        doc = Doctor.objects.filter(user=user).first()
        pat = Patient.objects.filter(user=user).first()
        return Response(_build_admin_user_dict(user, doc, pat), status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Admin"],
        summary="Delete User",
        description="Soft-deletes users with appointment history, hard-deletes otherwise.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def delete(self, request, user_id: int):
        user = User.objects.filter(id=user_id).first()
        if not user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        if user.id == request.user.id:
            return Response(
                {"detail": "Cannot delete your own admin account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        has_appointments = False
        if user.role == "DOCTOR":
            doc = Doctor.objects.filter(user=user).first()
            if doc and Appointment.objects.filter(doctor=doc).exists():
                has_appointments = True
        elif user.role == "PATIENT":
            pat = Patient.objects.filter(user=user).first()
            if pat and Appointment.objects.filter(patient=pat).exists():
                has_appointments = True

        if has_appointments:
            User.objects.filter(id=user_id).update(is_active=False)
            if user.role == "DOCTOR":
                Doctor.objects.filter(user=user).update(approval_status="REJECTED")
            return Response(
                {
                    "message": (
                        f"User {user.email} has existing appointments. Soft-deleted (deactivated) "
                        "to maintain historical records."
                    ),
                    "soft_delete": True,
                    "is_active": False,
                },
                status=status.HTTP_200_OK,
            )

        with transaction.atomic():
            if user.role == "DOCTOR":
                Doctor.objects.filter(user=user).delete()
            elif user.role == "PATIENT":
                Patient.objects.filter(user=user).delete()
            user.delete()

        return Response(
            {
                "message": f"User {user.email} and linked profile have been permanently deleted.",
                "soft_delete": False,
            },
            status=status.HTTP_200_OK,
        )


class AdminToggleUserStatusView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(
        tags=["Admin"],
        summary="Toggle User Active Status",
        description="Toggle a user's is_active status between active and deactivated.",
        request=None,
        responses={200: OpenApiTypes.OBJECT},
    )
    def patch(self, request, user_id: int):
        user = User.objects.filter(id=user_id).first()
        if not user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        if user.id == request.user.id:
            return Response(
                {"detail": "Cannot deactivate your own admin account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_status = not user.is_active
        User.objects.filter(id=user_id).update(is_active=new_status)
        status_text = "activated" if new_status else "deactivated"
        return Response(
            {"message": f"User has been {status_text}.", "is_active": new_status},
            status=status.HTTP_200_OK,
        )

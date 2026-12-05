"""
Custom PyJWT DRF Authentication & Bcrypt Django Auth Backend.

Preserves exact JWT claims (`user_id`, `email`, `role`, `exp`, `iat`),
HTTP status codes (401 on missing/expired/invalid, 403 on inactive),
and raw PostgreSQL bcrypt compatibility.
"""

from datetime import datetime, timedelta, timezone
import jwt
from django.conf import settings
from django.contrib.auth.backends import BaseBackend
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from accounts.models import User


def create_jwt(user_id: int, email: str, role: str) -> str:
    """Create a signed JWT token matching FastAPI claims structure."""
    now_utc = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "role": role,
        "exp": now_utc + timedelta(minutes=settings.JWT_EXPIRY_MINUTES),
        "iat": now_utc,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_jwt(token: str) -> dict:
    """Decode and verify a JWT token."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])


class EmailBcryptBackend(BaseBackend):
    """Django authentication backend validating against PostgreSQL `$2b$` bcrypt hashes."""

    def authenticate(self, request, username=None, email=None, password=None, **kwargs):
        lookup_email = (email or username or "").lower().strip()
        if not lookup_email or not password:
            return None
        user = User.objects.filter(email__iexact=lookup_email).first()
        if user and user.check_password(password):
            return user
        return None

    def get_user(self, user_id):
        return User.objects.filter(pk=user_id).first()


class PyJWTAuthentication(BaseAuthentication):
    """
    DRF Custom BaseAuthentication decoding `Authorization: Bearer <token>` via PyJWT.
    """

    keyword = "Bearer"

    def authenticate_header(self, request) -> str:
        # Returning a non-None header ensures DRF responds with HTTP 401 (not 403)
        return f'{self.keyword} realm="api"'

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != self.keyword.lower():
            raise AuthenticationFailed("Invalid authentication token.")

        token = parts[1]
        try:
            payload = decode_jwt(token)
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Token has expired. Please log in again.")
        except jwt.InvalidTokenError:
            raise AuthenticationFailed("Invalid authentication token.")

        user_id = payload.get("user_id")
        if not user_id:
            raise AuthenticationFailed("Invalid token payload.")

        user = User.objects.filter(id=user_id).first()
        if not user:
            raise AuthenticationFailed("User not found.")

        if not user.is_active:
            raise PermissionDenied("Account is deactivated. Contact admin.")

        return (user, payload)


class OptionalPyJWTAuthentication(PyJWTAuthentication):
    """
    Same as PyJWTAuthentication, but returns None on missing or invalid tokens
    for endpoints that accept both authenticated and guest callers (e.g. instant-book).
    """

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except (AuthenticationFailed, PermissionDenied):
            return None

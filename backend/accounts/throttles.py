"""
DRF Rate Limiting Throttle Classes matching legacy FastAPI limits:
- Login: 5 req/min per IP
- Register: 5 req/min per IP
- OTP send/verify: 5 req/min per IP
- Doctor search & suggestions: 60 req/min per IP
- General API: 200 req/min per IP
"""

from rest_framework.throttling import SimpleRateThrottle


class IPBasedRateThrottle(SimpleRateThrottle):
    """Base IP-keyed throttle regardless of auth state."""

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class LoginRateThrottle(IPBasedRateThrottle):
    scope = "login"


class RegisterRateThrottle(IPBasedRateThrottle):
    scope = "register"


class OtpRateThrottle(IPBasedRateThrottle):
    scope = "otp"


class DoctorSearchRateThrottle(IPBasedRateThrottle):
    scope = "doctor_search"


class GeneralRateThrottle(IPBasedRateThrottle):
    scope = "general"

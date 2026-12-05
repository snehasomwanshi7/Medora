"""URL patterns for Accounts & Admin User Management."""

from django.urls import re_path
from accounts.views import (
    AdminToggleUserStatusView,
    AdminUserDetailView,
    AdminUsersListCreateView,
    CompleteRegistrationView,
    LoginView,
    MeView,
    ProfileView,
    RegisterView,
    ResetPasswordView,
    SendOTPView,
    SocialLoginView,
    VerifyOTPView,
)

urlpatterns = [
    re_path(r"^api/auth/register/?$", RegisterView.as_view(), name="auth-register"),
    re_path(r"^api/auth/login/?$", LoginView.as_view(), name="auth-login"),
    re_path(r"^api/auth/reset-password/?$", ResetPasswordView.as_view(), name="auth-reset-password"),
    re_path(r"^api/auth/me/?$", MeView.as_view(), name="auth-me"),
    re_path(r"^api/users/me/?$", MeView.as_view(), name="users-me"),
    re_path(r"^api/auth/social/?$", SocialLoginView.as_view(), name="auth-social"),
    re_path(
        r"^api/auth/complete-registration/?$",
        CompleteRegistrationView.as_view(),
        name="auth-complete-registration",
    ),
    re_path(r"^api/auth/profile/?$", ProfileView.as_view(), name="auth-profile"),
    re_path(r"^api/auth/send-otp/?$", SendOTPView.as_view(), name="auth-send-otp"),
    re_path(r"^api/auth/verify-otp/?$", VerifyOTPView.as_view(), name="auth-verify-otp"),
    # Admin user CRUD
    re_path(r"^api/admin/users/?$", AdminUsersListCreateView.as_view(), name="admin-users-list"),
    re_path(
        r"^api/admin/users/(?P<user_id>\d+)/toggle-status/?$",
        AdminToggleUserStatusView.as_view(),
        name="admin-users-toggle-status",
    ),
    re_path(
        r"^api/admin/users/(?P<user_id>\d+)/?$",
        AdminUserDetailView.as_view(),
        name="admin-users-detail",
    ),
]

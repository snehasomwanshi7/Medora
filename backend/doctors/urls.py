"""URL patterns for Doctors, Discovery Search, Schedules, Holidays, Reviews, AI, Stats & Ads."""

from django.urls import re_path
from doctors.views import (
    AIDescribeSymptomsView,
    ActivePatientsStatView,
    AdminAdDetailView,
    AdminAdsListCreateView,
    AdminDoctorApproveView,
    AdminDoctorEditView,
    AdminDoctorListView,
    AdminDoctorRejectView,
    AdminDoctorReportsView,
    DoctorHolidayDeleteView,
    DoctorHolidaysView,
    DoctorProfileView,
    DoctorReviewsView,
    DoctorScheduleConfigView,
    DoctorSearchView,
    DoctorSuggestionsView,
    PublicActiveAdsView,
)

urlpatterns = [
    # Doctor Discovery & Stats
    re_path(r"^api/doctors/search/?$", DoctorSearchView.as_view(), name="doctors-search-alias"),
    re_path(r"^api/doctors/suggestions/?$", DoctorSuggestionsView.as_view(), name="doctors-suggestions"),
    re_path(r"^api/doctors/?$", DoctorSearchView.as_view(), name="doctors-list"),
    re_path(r"^api/stats/active-patients/?$", ActivePatientsStatView.as_view(), name="stats-active-patients"),
    # Doctor Management & Reviews
    re_path(r"^api/doctor/schedule-config/?$", DoctorScheduleConfigView.as_view(), name="doctor-schedule-config"),
    re_path(r"^api/doctor/holidays/(?P<holiday_id>\d+)/?$", DoctorHolidayDeleteView.as_view(), name="doctor-holiday-delete"),
    re_path(r"^api/doctor/holidays/?$", DoctorHolidaysView.as_view(), name="doctor-holidays"),
    re_path(r"^api/doctor/profile/?$", DoctorProfileView.as_view(), name="doctor-profile"),
    re_path(r"^api/doctors/(?P<doctor_id>\d+)/reviews/?$", DoctorReviewsView.as_view(), name="doctor-reviews"),
    # AI Symptom Assistant
    re_path(r"^api/ai/describe-symptoms/?$", AIDescribeSymptomsView.as_view(), name="ai-describe-symptoms"),
    # Admin Doctor & Report Management
    re_path(r"^api/admin/doctors/pending/?$", AdminDoctorListView.as_view(target_status="PENDING"), name="admin-doctors-pending"),
    re_path(r"^api/admin/doctors/approved/?$", AdminDoctorListView.as_view(target_status="APPROVED"), name="admin-doctors-approved"),
    re_path(r"^api/admin/doctors/rejected/?$", AdminDoctorListView.as_view(target_status="REJECTED"), name="admin-doctors-rejected"),
    re_path(r"^api/admin/doctors/(?P<doctor_id>\d+)/approve/?$", AdminDoctorApproveView.as_view(), name="admin-doctors-approve"),
    re_path(r"^api/admin/doctors/(?P<doctor_id>\d+)/reject/?$", AdminDoctorRejectView.as_view(), name="admin-doctors-reject"),
    re_path(r"^api/admin/doctors/(?P<doctor_id>\d+)/?$", AdminDoctorEditView.as_view(), name="admin-doctors-edit"),
    re_path(r"^api/admin/reports/doctors/?$", AdminDoctorReportsView.as_view(), name="admin-reports-doctors"),
    # Advertisements
    re_path(r"^api/admin/ads/(?P<ad_id>\d+)/?$", AdminAdDetailView.as_view(), name="admin-ads-detail"),
    re_path(r"^api/admin/ads/?$", AdminAdsListCreateView.as_view(), name="admin-ads-list"),
    re_path(r"^api/ads/?$", PublicActiveAdsView.as_view(), name="public-ads"),
]

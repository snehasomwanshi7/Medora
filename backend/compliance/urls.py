"""URL patterns for GDPR Data Export & Anonymization."""

from django.urls import re_path
from compliance.views import PatientAnonymizeView, PatientExportDataView

urlpatterns = [
    re_path(r"^api/patients/me/export-data/?$", PatientExportDataView.as_view(), name="patient-export-data"),
    re_path(r"^api/patients/me/anonymize/?$", PatientAnonymizeView.as_view(), name="patient-anonymize"),
]

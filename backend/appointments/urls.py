"""URL patterns for Appointments & Dynamic Schedule Slots."""

from django.urls import re_path
from appointments.views import (
    AppointmentCancelView,
    AppointmentRescheduleView,
    AppointmentStatusUpdateView,
    AppointmentsCreateView,
    DoctorAppointmentsListView,
    DoctorDynamicScheduleView,
    DoctorInboxCountView,
    InstantBookView,
    PatientAppointmentsListView,
)

urlpatterns = [
    re_path(
        r"^api/doctors/(?P<doctor_id>\d+)/schedule/?$",
        DoctorDynamicScheduleView.as_view(),
        name="doctor-dynamic-schedule",
    ),
    re_path(r"^api/appointments/instant-book/?$", InstantBookView.as_view(), name="appointments-instant-book"),
    re_path(
        r"^api/appointments/(?P<appointment_id>\d+)/status/?$",
        AppointmentStatusUpdateView.as_view(),
        name="appointment-status-update",
    ),
    re_path(
        r"^api/appointments/(?P<appointment_id>\d+)/cancel/?$",
        AppointmentCancelView.as_view(),
        name="appointment-cancel",
    ),
    re_path(
        r"^api/appointments/(?P<appointment_id>\d+)/reschedule/?$",
        AppointmentRescheduleView.as_view(),
        name="appointment-reschedule",
    ),
    re_path(r"^api/appointments/?$", AppointmentsCreateView.as_view(), name="appointments-create"),
    re_path(r"^api/doctor/appointments/?$", DoctorAppointmentsListView.as_view(), name="doctor-appointments"),
    re_path(r"^api/doctor/inbox-count/?$", DoctorInboxCountView.as_view(), name="doctor-inbox-count"),
    re_path(r"^api/patient/appointments/?$", PatientAppointmentsListView.as_view(), name="patient-appointments"),
]

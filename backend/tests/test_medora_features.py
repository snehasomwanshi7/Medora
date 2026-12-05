"""
Comprehensive Test Suite for Medora Features:
- Auto-confirmed bookings (standard + instant book) & doctor calendar scoping
- WhatsApp opt-in + immutable UserConsent audit trail
- Search filters (min_fee, max_fee, min_rating, min_experience)
- AI notification copy GDPR Art. 9 PII stripping & timeout fallback
- RFC 5545 .ics calendar invites & sequence versioning
- Reschedule end-to-end loop (email + .ics + opt-in WhatsApp)
"""

import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import requests
from django.db import connection
from django.test import TransactionTestCase, override_settings
from icalendar import Calendar
from rest_framework.test import APIClient

from accounts.authentication import create_jwt
from accounts.hashers import hash_password
from accounts.models import Patient, User
from appointments.models import Appointment
from compliance.models import UserConsent
from doctors.models import Doctor, DoctorSchedule
from services.calendar_ics import build_google_calendar_url, generate_appointment_ics
from services.notification_ai import generate_notification_copy, sanitize_ai_context
from services.whatsapp_service import send_whatsapp_notification


def _next_monday() -> date:
    today = date.today()
    days_ahead = (7 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + timedelta(days=days_ahead)


def _create_search_vector(doc: Doctor) -> None:
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE doctors
                SET search_vector =
                    setweight(to_tsvector('english', COALESCE(specialization, '')), 'A') ||
                    setweight(to_tsvector('english', COALESCE(firstname || ' ' || lastname, '')), 'B') ||
                    setweight(to_tsvector('english', COALESCE(degree, '')), 'C') ||
                    setweight(to_tsvector('english', COALESCE(hospital_address, '')), 'D')
                WHERE id = %s
                """,
                [doc.id],
            )


class MedoraCoreFeaturesTestCase(TransactionTestCase):
    """Uses TransactionTestCase so transaction.on_commit callbacks fire naturally on every HTTP request."""

    def setUp(self):
        self.client = APIClient()

        self.patient_user = User.objects.create(
            email="patient.medora@example.de",
            password_hash=hash_password("Patient@123"),
            role="PATIENT",
            is_active=True,
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            firstname="Lena",
            lastname="Becker",
            email="patient.medora@example.de",
            phone="+491701234567",
            home_address="Torstrasse 10, Berlin",
            area_pincode="10119",
            dob=date(1992, 5, 14),
            gender="Female",
        )

        self.doc_user_a = User.objects.create(
            email="dr.anna@medora.de",
            password_hash=hash_password("Doctor@123"),
            role="DOCTOR",
            is_active=True,
        )
        self.doc_a = Doctor.objects.create(
            user=self.doc_user_a,
            firstname="Anna",
            lastname="Müller",
            email="dr.anna@medora.de",
            phone="+49301111111",
            hospital_address="Charitéplatz 1, Berlin",
            area_pincode="10117",
            dob=date(1980, 3, 10),
            gender="Female",
            degree="MD, FESC",
            specialization="Cardiology",
            license_no="MED-DOC-001",
            experience_years=14,
            years_of_experience=14,
            fees_euro=Decimal("95.00"),
            consultation_fee=Decimal("95.00"),
            rating=Decimal("4.80"),
            approval_status="APPROVED",
            latitude=52.5260,
            longitude=13.3777,
        )
        DoctorSchedule.objects.create(
            doctor=self.doc_a,
            working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            morning_shift_start=time(8, 0),
            morning_shift_end=time(13, 0),
            evening_shift_start=time(14, 0),
            evening_shift_end=time(22, 0),
            appointment_duration=30,
            break_time_start=time(13, 0),
            break_time_end=time(14, 0),
            max_daily_appointments=20,
        )
        _create_search_vector(self.doc_a)

        self.doc_user_b = User.objects.create(
            email="dr.bruno@medora.de",
            password_hash=hash_password("Doctor@123"),
            role="DOCTOR",
            is_active=True,
        )
        self.doc_b = Doctor.objects.create(
            user=self.doc_user_b,
            firstname="Bruno",
            lastname="Keller",
            email="dr.bruno@medora.de",
            phone="+49302222222",
            hospital_address="Hauptstrasse 40, Berlin",
            area_pincode="10115",
            dob=date(1986, 7, 20),
            gender="Male",
            degree="MD",
            specialization="Dermatology",
            license_no="MED-DOC-002",
            experience_years=4,
            years_of_experience=4,
            fees_euro=Decimal("45.00"),
            consultation_fee=Decimal("45.00"),
            rating=Decimal("3.70"),
            approval_status="APPROVED",
        )
        _create_search_vector(self.doc_b)

    def _auth(self, user: User) -> dict:
        token = create_jwt(user.id, user.email, user.role)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    # 1. Auto-Approved Bookings (Standard + Instant Book) & Doctor Calendar Scoping
    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("appointments.views.send_booking_confirmation")
    def test_booking_auto_confirmed_and_visible_on_doctor_calendar(self, mock_confirm, mock_bg):
        monday = _next_monday()
        start_dt = datetime.combine(monday, time(10, 0))
        end_dt = datetime.combine(monday, time(10, 30))

        res = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doc_a.id,
                "booking_type": "SELF",
                "patient_name": "Lena Becker",
                "phone_no": "+491701234567",
                "gender": "Female",
                "dob": "1992-05-14",
                "symptoms_description": "Annual routine checkup",
                "start_time": start_dt.isoformat(),
                "end_time": end_dt.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["status"], "CONFIRMED")
        self.assertEqual(res.data["calendar_sequence"], 0)
        self.assertTrue(mock_confirm.called)
        call_kw = mock_confirm.call_args.kwargs
        self.assertEqual(call_kw["calendar_sequence"], 0)
        self.assertFalse(call_kw["whatsapp_notifications_enabled"])

        # Double booking same slot -> 409 Conflict
        dup = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doc_a.id,
                "booking_type": "SELF",
                "patient_name": "Another Patient",
                "phone_no": "+49170999888",
                "gender": "Male",
                "dob": "1990-01-01",
                "start_time": start_dt.isoformat(),
                "end_time": end_dt.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(dup.status_code, 409)

        # Doctor A calendar shows CONFIRMED appointment
        cal_res = self.client.get(
            f"/api/doctor/appointments?status=CALENDAR&doctor_id={self.doc_a.id}",
            **self._auth(self.doc_user_a),
        )
        self.assertEqual(cal_res.status_code, 200)
        self.assertEqual(len(cal_res.data), 1)
        self.assertEqual(cal_res.data[0]["status"], "CONFIRMED")
        self.assertEqual(cal_res.data[0]["patient_name"], "Lena Becker")

        # Doctor B is strictly blocked from viewing Doctor A's calendar (IDOR protection)
        idor_res = self.client.get(
            f"/api/doctor/appointments?status=CALENDAR&doctor_id={self.doc_a.id}",
            **self._auth(self.doc_user_b),
        )
        self.assertEqual(idor_res.status_code, 403)

    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("appointments.views.send_booking_confirmation")
    def test_instant_book_auto_confirmed_when_slot_available(self, mock_confirm, mock_bg):
        # Set evening_shift_end near midnight so a valid future slot exists today regardless of local time
        now_dt = datetime.now()
        sched = DoctorSchedule.objects.get(doctor=self.doc_a)
        sched.evening_shift_end = time(23, 59)
        sched.save()

        # Coordinates very close to Berlin clinic (travel time ~10 min); if before 23:00 there is a slot > travel_time
        if now_dt.hour < 22:
            res = self.client.post(
                "/api/appointments/instant-book",
                {
                    "doctor_id": self.doc_a.id,
                    "latitude": 52.5265,
                    "longitude": 13.3780,
                    "symptoms_description": "Quick checkup",
                    "gdpr_consent": True,
                },
                format="json",
                **self._auth(self.patient_user),
            )
            self.assertEqual(res.status_code, 201, res.content)
            self.assertEqual(res.data["status"], "CONFIRMED")
            self.assertEqual(res.data["calendar_sequence"], 0)
            self.assertTrue(mock_confirm.called)

    # 2. WhatsApp Opt-In + Immutable UserConsent Audit
    def test_whatsapp_opt_in_and_consent_audit(self):
        me_before = self.client.get("/api/users/me", **self._auth(self.patient_user))
        self.assertEqual(me_before.status_code, 200)
        self.assertFalse(me_before.data["whatsapp_notifications_enabled"])

        # Toggle ON via PATCH /api/users/me
        patch_on = self.client.patch(
            "/api/users/me",
            {"whatsapp_notifications_enabled": True, "phone": "+491709991122"},
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(patch_on.status_code, 200)
        self.assertTrue(patch_on.data["whatsapp_notifications_enabled"])
        self.assertIsNotNone(patch_on.data["whatsapp_opt_in_at"])
        self.assertEqual(patch_on.data["phone"], "+491709991122")

        consents = UserConsent.objects.filter(
            user=self.patient_user, consent_type="WHATSAPP_NOTIFICATIONS"
        ).order_by("id")
        self.assertEqual(consents.count(), 1)
        self.assertTrue(consents.first().is_granted)

        # Toggle OFF via PUT /api/auth/profile
        put_off = self.client.put(
            "/api/auth/profile",
            {"whatsapp_notifications_enabled": False},
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(put_off.status_code, 200)
        self.assertFalse(put_off.data["whatsapp_notifications_enabled"])

        consents_after = UserConsent.objects.filter(
            user=self.patient_user, consent_type="WHATSAPP_NOTIFICATIONS"
        ).order_by("id")
        self.assertEqual(consents_after.count(), 2)
        self.assertEqual([c.is_granted for c in consents_after], [True, False])

    # 3. Doctor Search Filters (min_fee, max_fee, min_rating, min_experience)
    def test_doctor_search_fee_rating_experience_filters(self):
        # High fee & rating & experience should match doc_a (95 EUR, 4.8 rating, 14 yrs), exclude doc_b (45 EUR, 3.7, 4 yrs)
        res = self.client.get("/api/doctors/search?min_fee=80&max_fee=120&min_rating=4.5&min_experience=10")
        self.assertEqual(res.status_code, 200)
        ids = [d["id"] for d in res.data["doctors"]]
        self.assertIn(self.doc_a.id, ids)
        self.assertNotIn(self.doc_b.id, ids)

        # Max fee = 60 matches doc_b, excludes doc_a
        res_budget = self.client.get("/api/doctors/search?max_fee=60")
        self.assertEqual(res_budget.status_code, 200)
        ids_budget = [d["id"] for d in res_budget.data["doctors"]]
        self.assertIn(self.doc_b.id, ids_budget)
        self.assertNotIn(self.doc_a.id, ids_budget)

    # 4. End-to-End Reschedule Loop (Auto-Confirmed, SEQUENCE +1, Email/.ics + Opt-in WhatsApp)
    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("notifications.services.send_whatsapp_notification")
    @patch("notifications.services._send_email_sync")
    def test_reschedule_increments_sequence_and_dispatches_ics_and_whatsapp(self, mock_email, mock_wa, mock_bg):
        # Opt patient into WhatsApp notifications
        self.client.patch(
            "/api/users/me",
            {"whatsapp_notifications_enabled": True},
            format="json",
            **self._auth(self.patient_user),
        )

        monday = _next_monday()
        start_dt = datetime.combine(monday, time(10, 0))
        end_dt = datetime.combine(monday, time(10, 30))

        create_res = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doc_a.id,
                "booking_type": "SELF",
                "patient_name": "Lena Becker",
                "phone_no": "+491701234567",
                "gender": "Female",
                "dob": "1992-05-14",
                "symptoms_description": "Private clinical symptoms should never go to calendar or AI",
                "start_time": start_dt.isoformat(),
                "end_time": end_dt.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(create_res.status_code, 201)
        appt_id = create_res.data["id"]

        # Ensure initial .ics sent with SEQUENCE:0 and opt-in WhatsApp dispatched
        self.assertTrue(mock_email.called)
        init_ics = Calendar.from_ical(mock_email.call_args.kwargs["ics_bytes"])
        init_event = [c for c in init_ics.walk() if c.name == "VEVENT"][0]
        self.assertEqual(int(init_event["SEQUENCE"]), 0)
        self.assertEqual(str(init_event["UID"]), f"appointment-{appt_id}@medora.app")
        self.assertNotIn("Private clinical symptoms", str(init_event["SUMMARY"]))
        self.assertTrue(mock_wa.called)

        mock_email.reset_mock()
        mock_wa.reset_mock()

        # Reschedule to next day
        tuesday = monday + timedelta(days=1)
        new_start = datetime.combine(tuesday, time(11, 0))
        new_end = datetime.combine(tuesday, time(11, 30))

        resched_res = self.client.patch(
            f"/api/appointments/{appt_id}/reschedule",
            {"new_start_time": new_start.isoformat(), "new_end_time": new_end.isoformat()},
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(resched_res.status_code, 200, resched_res.content)
        self.assertEqual(resched_res.data["status"], "CONFIRMED")
        self.assertEqual(resched_res.data["calendar_sequence"], 1)

        # Patient email receives SEQUENCE:1 with identical UID; WhatsApp receives full reschedule URL
        patient_email_calls = [c for c in mock_email.call_args_list if c.args[0] == "patient.medora@example.de"]
        self.assertEqual(len(patient_email_calls), 1)
        resched_ics = Calendar.from_ical(patient_email_calls[0].kwargs["ics_bytes"])
        resched_event = [c for c in resched_ics.walk() if c.name == "VEVENT"][0]
        self.assertEqual(int(resched_event["SEQUENCE"]), 1)
        self.assertEqual(str(resched_event["UID"]), f"appointment-{appt_id}@medora.app")

        self.assertTrue(mock_wa.called)
        self.assertEqual(mock_wa.call_args.kwargs["event_type"], "APPOINTMENT_RESCHEDULED")
        self.assertTrue(mock_wa.call_args.kwargs["whatsapp_notifications_enabled"])


class ServiceUnitTests(TransactionTestCase):
    """Focused tests for AI PII guardrail, ICS RFC 5545 validity, and WhatsApp gating."""

    def test_ai_sanitizer_strips_all_pii_and_symptoms(self):
        sanitized = sanitize_ai_context(
            {
                "event_type": "BOOKING_CONFIRMED",
                "doctor_name": "Dr. Anna Müller",
                "formatted_date": "Monday, 15 June 2026",
                "formatted_time": "10:00",
                "clinic_name": "Charite Berlin",
                "clinic_address": "Charitéplatz 1, Berlin",
                "language": "de",
                "patient_name": "Secret Patient Name",
                "phone": "+491701234567",
                "email": "secret@example.com",
                "symptoms": "Severe chest tightness",
                "specialization": "Cardiology",
            }
        )
        self.assertNotIn("patient_name", sanitized)
        self.assertNotIn("phone", sanitized)
        self.assertNotIn("email", sanitized)
        self.assertNotIn("symptoms", sanitized)
        self.assertNotIn("specialization", sanitized)
        self.assertEqual(sanitized["doctor_name"], "Anna Müller")
        self.assertEqual(sanitized["language"], "de")

    @override_settings(AI_NOTIFICATIONS_ENABLED=True, AI_API_KEY="fake-key", AI_PROVIDER="openai")
    @patch("services.notification_ai.requests.post")
    def test_ai_outbound_payload_contains_zero_pii_and_handles_timeout(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "email_subject": "Medora: Confirmed Visit",
                                "email_intro": "Please bring photo ID and arrive 10 minutes early.",
                                "whatsapp_summary": "Medora: Your slot is confirmed. Manage here:",
                            }
                        )
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        copy_res = generate_notification_copy(
            {
                "event_type": "BOOKING_CONFIRMED",
                "doctor_name": "Dr. Anna Müller",
                "formatted_date": "Monday, 15 June 2026",
                "formatted_time": "10:00",
                "clinic_name": "Charite Berlin",
                "clinic_address": "Charitéplatz 1",
                "language": "en",
                "patient_name": "DO_NOT_LEAK_NAME",
                "symptoms_description": "DO_NOT_LEAK_SYMPTOMS",
                "patient_phone": "DO_NOT_LEAK_PHONE",
            }
        )
        self.assertEqual(copy_res["email_subject"], "Medora: Confirmed Visit")
        self.assertLessEqual(mock_post.call_args.kwargs["timeout"], 3.0)
        sent_body = json.dumps(mock_post.call_args.kwargs["json"])
        self.assertNotIn("DO_NOT_LEAK_NAME", sent_body)
        self.assertNotIn("DO_NOT_LEAK_SYMPTOMS", sent_body)
        self.assertNotIn("DO_NOT_LEAK_PHONE", sent_body)

        # Timeout gracefully falls back to localized static template
        mock_post.side_effect = requests.exceptions.Timeout("Timed out")
        fallback_es = generate_notification_copy(
            {
                "event_type": "APPOINTMENT_RESCHEDULED",
                "doctor_name": "Anna Müller",
                "formatted_date": "16 June 2026",
                "formatted_time": "11:00",
                "clinic_name": "Medora Clinic",
                "clinic_address": "Berlin",
                "language": "es",
            }
        )
        self.assertIn("Medora Cita Actualizada", fallback_es["email_subject"])

    def test_ics_generator_and_google_calendar_url(self):
        ics_bytes = generate_appointment_ics(
            appointment_id=42,
            doctor_name="Dr. Anna Müller",
            start_time=datetime(2026, 6, 15, 10, 0),
            end_time=datetime(2026, 6, 15, 10, 30),
            clinic_address="Charitéplatz 1, Berlin",
            calendar_sequence=2,
            patient_email="patient@example.de",
            frontend_url="https://medora.example.com",
        )
        cal = Calendar.from_ical(ics_bytes)
        self.assertEqual(str(cal["METHOD"]), "REQUEST")
        event = [c for c in cal.walk() if c.name == "VEVENT"][0]
        self.assertEqual(str(event["UID"]), "appointment-42@medora.app")
        self.assertEqual(int(event["SEQUENCE"]), 2)
        self.assertEqual(str(event["SUMMARY"]), "Medora Appointment - Dr. Anna Müller")
        self.assertIn("https://medora.example.com/patient/appointments/42/reschedule", str(event["DESCRIPTION"]))

        gcal_url = build_google_calendar_url(
            appointment_id=42,
            doctor_name="Anna Müller",
            start_time=datetime(2026, 6, 15, 10, 0),
            end_time=datetime(2026, 6, 15, 10, 30),
            clinic_address="Berlin",
            frontend_url="https://medora.example.com",
        )
        self.assertIn("calendar.google.com/calendar/render", gcal_url)
        self.assertIn("20260615T100000Z", gcal_url)

    def test_whatsapp_service_respects_opt_in_and_reschedule_url(self):
        skipped = send_whatsapp_notification(
            to_phone="+49170111222",
            whatsapp_notifications_enabled=False,
            event_type="BOOKING_CONFIRMED",
            appointment_id=99,
            doctor_name="Anna Müller",
            formatted_date="2026-06-15",
            formatted_time="10:00",
        )
        self.assertFalse(skipped["sent"])
        self.assertTrue(skipped["skipped"])

        dispatched = send_whatsapp_notification(
            to_phone="+49170111222",
            whatsapp_notifications_enabled=True,
            event_type="APPOINTMENT_RESCHEDULED",
            appointment_id=99,
            doctor_name="Anna Müller",
            formatted_date="2026-06-16",
            formatted_time="11:30",
            frontend_url="https://medora.app",
        )
        self.assertTrue(dispatched["sent"])
        self.assertEqual(dispatched["reschedule_url"], "https://medora.app/patient/appointments/99/reschedule")
        self.assertIn("https://medora.app/patient/appointments/99/reschedule", dispatched["message"])

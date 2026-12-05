"""
Regression & Integration Tests for `phone_no` Validation and Profile Fallback
on Manual Booking (`POST /api/appointments`) and Instant Book (`POST /api/appointments/instant-book`).
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TransactionTestCase
from rest_framework.test import APIClient

from accounts.authentication import create_jwt
from accounts.hashers import hash_password
from accounts.models import Patient, User
from doctors.models import Doctor, DoctorSchedule


def _next_weekday() -> date:
    today = date.today()
    for offset in range(1, 8):
        cand = today + timedelta(days=offset)
        if cand.weekday() < 5:
            return cand
    return today + timedelta(days=1)


class _MorningNowDatetime(datetime):
    """Deterministic datetime returning 07:30 local today so Instant Book tests pass at any hour."""

    @classmethod
    def now(cls, tz=None):
        base = datetime.combine(date.today(), time(7, 30))
        if tz is not None:
            return base.replace(tzinfo=tz)
        return base


class BookingPhoneValidationTests(TransactionTestCase):
    def setUp(self):
        self.client = APIClient()

        self.patient_user = User.objects.create(
            email="max.mustermann@example.de",
            password_hash=hash_password("Patient@123"),
            role="PATIENT",
            is_active=True,
        )
        self.patient = Patient.objects.create(
            user=self.patient_user,
            firstname="Max",
            lastname="Mustermann",
            email="max.mustermann@example.de",
            phone="+49-30-5555001",
            home_address="Unter den Linden 1, Berlin",
            area_pincode="10117",
            dob=date(1990, 5, 15),
            gender="Male",
        )

        # User with NO phone stored on profile
        self.no_phone_user = User.objects.create(
            email="nophone.patient@example.de",
            password_hash=hash_password("Patient@123"),
            role="PATIENT",
            is_active=True,
        )
        self.no_phone_patient = Patient.objects.create(
            user=self.no_phone_user,
            firstname="No",
            lastname="Phone",
            email="nophone.patient@example.de",
            phone="",
            home_address="Berlin",
            area_pincode="10117",
            dob=date(1994, 4, 20),
            gender="Other",
        )

        self.doc_user = User.objects.create(
            email="anna.muller@hospital.de",
            password_hash=hash_password("Doctor@123"),
            role="DOCTOR",
            is_active=True,
        )
        self.doctor = Doctor.objects.create(
            user=self.doc_user,
            firstname="Anna",
            lastname="Müller",
            email="anna.muller@hospital.de",
            phone="+49-30-1234001",
            hospital_address="Charitéplatz 1, Berlin",
            area_pincode="10117",
            dob=date(1978, 3, 15),
            gender="Female",
            degree="MD, DCH",
            specialization="Pediatrics",
            license_no="DE-PED-TEST-01",
            experience_years=18,
            years_of_experience=18,
            fees_euro=Decimal("85.00"),
            consultation_fee=Decimal("85.00"),
            rating=Decimal("4.90"),
            approval_status="APPROVED",
            latitude=52.5253,
            longitude=13.3789,
        )
        DoctorSchedule.objects.create(
            doctor=self.doctor,
            working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            morning_shift_start=time(9, 0),
            morning_shift_end=time(13, 0),
            evening_shift_start=time(14, 0),
            evening_shift_end=time(22, 0),
            appointment_duration=30,
            break_time_start=time(13, 0),
            break_time_end=time(14, 0),
            max_daily_appointments=20,
        )

    def _auth(self, user: User) -> dict:
        token = create_jwt(user.id, user.email, user.role)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("appointments.views.send_booking_confirmation")
    def test_manual_booking_explicit_international_phone_no(self, _mock_confirm, _mock_bg):
        target_day = _next_weekday()
        start_dt = datetime.combine(target_day, time(10, 0))
        end_dt = datetime.combine(target_day, time(10, 30))

        res = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor.id,
                "patient_id": self.patient.id,
                "booking_type": "SELF",
                "patient_name": "Max Mustermann",
                "phone_no": "+49-30-5555001",
                "gender": "Male",
                "dob": "1990-05-15",
                "symptoms_description": "Annual checkup",
                "start_time": start_dt.isoformat(),
                "end_time": end_dt.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["status"], "CONFIRMED")
        self.assertEqual(res.data["phone_no"], "+49-30-5555001")

    @patch("appointments.views.datetime", _MorningNowDatetime)
    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("appointments.views.send_booking_confirmation")
    def test_instant_booking_explicit_international_phone_no(self, _mock_confirm, _mock_bg):
        res = self.client.post(
            "/api/appointments/instant-book",
            {
                "doctor_id": self.doctor.id,
                "latitude": 52.5250,
                "longitude": 13.3795,
                "patient_name": "Max Mustermann",
                "phone_no": "+49-30-5555001",
                "gender": "Male",
                "dob": "1990-05-15",
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["status"], "CONFIRMED")
        self.assertEqual(res.data["phone_no"], "+49-30-5555001")

    @patch("appointments.views.datetime", _MorningNowDatetime)
    @patch("appointments.views.submit_background_task", side_effect=lambda fn, *a, **kw: fn(*a, **kw))
    @patch("appointments.views.send_booking_confirmation")
    def test_profile_phone_fallback_on_blank_and_omitted_phone(self, _mock_confirm, _mock_bg):
        target_day = _next_weekday()

        # 1. Manual booking with blank phone_no=""
        slot1_start = datetime.combine(target_day, time(11, 0))
        res_blank_manual = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor.id,
                "patient_name": "Max Mustermann",
                "phone_no": "",
                "gender": "Male",
                "dob": "1990-05-15",
                "start_time": slot1_start.isoformat(),
                "end_time": (slot1_start + timedelta(minutes=30)).isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res_blank_manual.status_code, 201, res_blank_manual.content)
        self.assertEqual(res_blank_manual.data["phone_no"], "+49-30-5555001")

        # 2. Manual booking with phone_no omitted completely
        slot2_start = datetime.combine(target_day, time(11, 30))
        res_omitted_manual = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor.id,
                "patient_name": "Max Mustermann",
                "gender": "Male",
                "dob": "1990-05-15",
                "start_time": slot2_start.isoformat(),
                "end_time": (slot2_start + timedelta(minutes=30)).isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res_omitted_manual.status_code, 201, res_omitted_manual.content)
        self.assertEqual(res_omitted_manual.data["phone_no"], "+49-30-5555001")

        # 3. Instant Book with phone_no=""
        res_blank_instant = self.client.post(
            "/api/appointments/instant-book",
            {
                "doctor_id": self.doctor.id,
                "latitude": 52.5250,
                "longitude": 13.3795,
                "patient_name": "Max Mustermann",
                "phone_no": "",
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res_blank_instant.status_code, 201, res_blank_instant.content)
        self.assertEqual(res_blank_instant.data["phone_no"], "+49-30-5555001")

        # 4. Instant Book with phone_no omitted completely
        res_omitted_instant = self.client.post(
            "/api/appointments/instant-book",
            {
                "doctor_id": self.doctor.id,
                "latitude": 52.5250,
                "longitude": 13.3795,
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.patient_user),
        )
        self.assertEqual(res_omitted_instant.status_code, 201, res_omitted_instant.content)
        self.assertEqual(res_omitted_instant.data["phone_no"], "+49-30-5555001")

    def test_negative_validation_when_no_profile_phone_and_blank_phone_no(self):
        target_day = _next_weekday()
        slot_start = datetime.combine(target_day, time(15, 0))

        # Manual booking -> 400 Bad Request
        res_manual = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor.id,
                "patient_name": "No Phone",
                "phone_no": "",
                "gender": "Other",
                "dob": "1994-04-20",
                "start_time": slot_start.isoformat(),
                "end_time": (slot_start + timedelta(minutes=30)).isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.no_phone_user),
        )
        self.assertEqual(res_manual.status_code, 400)
        self.assertIn("phone_no", res_manual.data)
        self.assertIn("This field may not be blank.", res_manual.data["detail"])

        # Instant Book -> 400 Bad Request
        res_instant = self.client.post(
            "/api/appointments/instant-book",
            {
                "doctor_id": self.doctor.id,
                "latitude": 52.5250,
                "longitude": 13.3795,
                "phone_no": "",
                "gdpr_consent": True,
            },
            format="json",
            **self._auth(self.no_phone_user),
        )
        self.assertEqual(res_instant.status_code, 400)
        self.assertIn("phone_no", res_instant.data)
        self.assertIn("This field may not be blank.", res_instant.data["detail"])

    def test_login_includes_phone_and_unauth_instant_book_keeps_401(self):
        login_res = self.client.post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.data["phone"], "+49-30-5555001")
        self.assertEqual(login_res.data["phone_no"], "+49-30-5555001")

        # Unauthenticated Instant Book without details still returns 401
        unauth = self.client.post(
            "/api/appointments/instant-book",
            {"doctor_id": self.doctor.id, "latitude": 52.5250, "longitude": 13.3795},
            format="json",
        )
        self.assertEqual(unauth.status_code, 401)

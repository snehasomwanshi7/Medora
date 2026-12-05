"""
Unit Tests for Instant Booking & Travel-Time Validation (Django + DRF Backend).
Framework: Python unittest
Covers:
  1. Haversine distance and estimated travel time calculations.
  2. Clinic coordinate resolution and fallbacks.
  3. DRF serializer validations (InstantBookRequestSerializer & AppointmentCreateSerializer).
  4. Chronological slot selection logic and travel-time validation rule.
  5. Live API endpoints (POST /api/appointments/instant-book and POST /api/appointments).
"""

import json
import os
import sys
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()

from appointments.models import BookingType
from appointments.serializers import AppointmentCreateSerializer, InstantBookRequestSerializer
from appointments.services import (
    CLINIC_COORDINATES,
    DOCTOR_DEFAULT_COORDINATES,
    estimate_travel_time_minutes,
    get_doctor_coordinates,
    haversine_distance_km,
)
from doctors.models import Doctor


class TestHaversineAndTravelTime(unittest.TestCase):
    """Test suite for Haversine distance and travel-time calculation formulas."""

    def setUp(self):
        self.charite_lat = 52.5253
        self.charite_lon = 13.3789
        self.alexanderplatz_lat = 52.5219
        self.alexanderplatz_lon = 13.4132
        self.munich_lat = 48.1351
        self.munich_lon = 11.5820

    def test_haversine_short_distance(self):
        dist = haversine_distance_km(
            self.charite_lat,
            self.charite_lon,
            self.alexanderplatz_lat,
            self.alexanderplatz_lon,
        )
        self.assertAlmostEqual(dist, 2.35, delta=0.3)

    def test_haversine_long_distance(self):
        dist = haversine_distance_km(
            self.charite_lat,
            self.charite_lon,
            self.munich_lat,
            self.munich_lon,
        )
        self.assertGreater(dist, 450.0)
        self.assertLess(dist, 550.0)

    def test_zero_distance(self):
        dist = haversine_distance_km(
            self.charite_lat,
            self.charite_lon,
            self.charite_lat,
            self.charite_lon,
        )
        self.assertEqual(dist, 0.0)

    def test_estimate_travel_time_includes_speed_and_buffer(self):
        travel_time, _distance = estimate_travel_time_minutes(
            self.charite_lat,
            self.charite_lon,
            self.alexanderplatz_lat,
            self.alexanderplatz_lon,
            average_speed_kmh=35.0,
            buffer_minutes=10.0,
        )
        self.assertAlmostEqual(travel_time, 14.0, delta=1.5)
        self.assertGreaterEqual(travel_time, 10.0)


class TestDoctorCoordinatesResolution(unittest.TestCase):
    """Test suite for doctor clinic coordinates lookup and fallback hierarchy."""

    def test_direct_row_coordinates(self):
        row = {"latitude": 52.1234, "longitude": 13.5678, "area_pincode": "10117"}
        coords = get_doctor_coordinates(row)
        self.assertEqual(coords, (52.1234, 13.5678))

    def test_postal_code_fallback(self):
        row = {"latitude": None, "longitude": None, "area_pincode": "10117"}
        self.assertEqual(get_doctor_coordinates(row), (52.5253, 13.3789))

        row_muc = {"latitude": None, "longitude": None, "area_pincode": "81377"}
        self.assertEqual(get_doctor_coordinates(row_muc), (48.1118, 11.4705))

    def test_doctor_id_fallback(self):
        row = {"id": 1, "latitude": None, "longitude": None, "area_pincode": "unknown"}
        self.assertEqual(get_doctor_coordinates(row), (52.5253, 13.3789))

    def test_hospital_address_city_string_fallback(self):
        row = {"id": 999, "hospital_address": "Munich Central Clinic, Bavaria"}
        self.assertEqual(get_doctor_coordinates(row), (48.1351, 11.5820))


class TestSerializerModelsValidation(unittest.TestCase):
    """Test suite for DRF request serializers with coordinates and instant booking."""

    def test_instant_book_request_valid(self):
        payload = {
            "doctor_id": 1,
            "latitude": 52.5200,
            "longitude": 13.4050,
            "patient_name": "Max Mustermann",
            "phone_no": "+49-30-5555001",
        }
        ser = InstantBookRequestSerializer(data=payload)
        self.assertTrue(ser.is_valid(), ser.errors)
        data = ser.validated_data
        self.assertEqual(data["doctor_id"], 1)
        self.assertEqual(data["latitude"], 52.5200)
        self.assertEqual(data["longitude"], 13.4050)
        self.assertEqual(data["booking_type"], BookingType.SELF)
        self.assertTrue(data["gdpr_consent"])

    def test_instant_book_request_missing_coordinates_raises_error(self):
        ser = InstantBookRequestSerializer(data={"doctor_id": 1})
        self.assertFalse(ser.is_valid())

    def test_appointment_create_optional_coordinates(self):
        now = datetime.now()
        with_coords = AppointmentCreateSerializer(
            data={
                "doctor_id": 1,
                "patient_id": 1,
                "patient_name": "Max",
                "phone_no": "+4912345678",
                "gender": "Male",
                "dob": "1990-01-01",
                "start_time": (now + timedelta(days=1)).isoformat(),
                "end_time": (now + timedelta(days=1, minutes=30)).isoformat(),
                "gdpr_consent": True,
                "latitude": 52.5200,
                "longitude": 13.4050,
            }
        )
        self.assertTrue(with_coords.is_valid(), with_coords.errors)
        self.assertEqual(with_coords.validated_data["latitude"], 52.5200)

        without_coords = AppointmentCreateSerializer(
            data={
                "doctor_id": 1,
                "patient_id": 1,
                "patient_name": "Max",
                "phone_no": "+4912345678",
                "gender": "Male",
                "dob": "1990-01-01",
                "start_time": (now + timedelta(days=1)).isoformat(),
                "end_time": (now + timedelta(days=1, minutes=30)).isoformat(),
                "gdpr_consent": True,
            }
        )
        self.assertTrue(without_coords.is_valid(), without_coords.errors)
        self.assertIsNone(without_coords.validated_data["latitude"])


class TestSlotValidationRuleLogic(unittest.TestCase):
    """Test suite for the core validation rule: (Slot Start - Now) > Estimated Travel Time."""

    def test_slot_selection_rule_satisfies_travel_time(self):
        now = datetime.now()
        travel_time_minutes = 20.0
        slot_start = now + timedelta(minutes=45)
        self.assertTrue(((slot_start - now).total_seconds() / 60.0) > travel_time_minutes)

    def test_slot_selection_rule_rejects_insufficient_time(self):
        now = datetime.now()
        travel_time_minutes = 30.0
        slot_start = now + timedelta(minutes=15)
        self.assertFalse(((slot_start - now).total_seconds() / 60.0) > travel_time_minutes)

    def test_chronological_first_valid_slot_chosen(self):
        now = datetime.now()
        travel_time_minutes = 25.0
        slots = [
            (now + timedelta(minutes=10), now + timedelta(minutes=40)),
            (now + timedelta(minutes=20), now + timedelta(minutes=50)),
            (now + timedelta(minutes=35), now + timedelta(minutes=65)),
            (now + timedelta(minutes=70), now + timedelta(minutes=100)),
        ]
        chosen = None
        for start, end in slots:
            if (start - now).total_seconds() / 60.0 > travel_time_minutes:
                chosen = (start, end)
                break
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen[0], slots[2][0])


class TestEndpointsLive(unittest.TestCase):
    """Test suite executing HTTP assertions against live Django backend."""

    BASE_URL = "http://localhost:8000"

    @classmethod
    def setUpClass(cls):
        cls.server_online = False
        try:
            req = urllib.request.Request(f"{cls.BASE_URL}/openapi.json")
            with urllib.request.urlopen(req, timeout=3) as resp:
                cls.server_online = resp.status == 200
        except Exception:
            cls.server_online = False

    def _post(self, path, data, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(
            f"{self.BASE_URL}{path}",
            data=json.dumps(data).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_openapi_schema_contains_instant_book(self):
        if not self.server_online:
            self.skipTest("Live backend not running on http://localhost:8000")
        req = urllib.request.Request(f"{self.BASE_URL}/openapi.json")
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            paths = data.get("paths", {})
            self.assertIn("/api/appointments/instant-book", paths)
            self.assertIn("post", paths["/api/appointments/instant-book"])

    def test_instant_book_unauthenticated_without_details_returns_401(self):
        if not self.server_online:
            self.skipTest("Live backend not running")
        status_code, res = self._post(
            "/api/appointments/instant-book",
            {"doctor_id": 1, "latitude": 52.5200, "longitude": 13.4050},
        )
        self.assertEqual(status_code, 401)
        self.assertIn("Patient identification is required", res.get("detail", ""))

    def test_instant_book_insufficient_travel_time_returns_400(self):
        if not self.server_online:
            self.skipTest("Live backend not running")
        _, login_res = self._post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
        )
        token = login_res.get("token")
        self.assertIsNotNone(token)

        status_code, res = self._post(
            "/api/appointments/instant-book",
            {"doctor_id": 1, "latitude": 48.1351, "longitude": 11.5820, "gdpr_consent": True},
            token=token,
        )
        self.assertEqual(status_code, 400)
        self.assertEqual(
            res.get("detail"),
            "No instant slots available that allow enough travel time.",
        )

    def test_manual_booking_insufficient_travel_time_returns_400(self):
        if not self.server_online:
            self.skipTest("Live backend not running")
        _, login_res = self._post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
        )
        token = login_res.get("token")
        now = datetime.now()
        slot_too_soon = now + timedelta(minutes=5)
        hamburg_lat, hamburg_lon = 53.5511, 9.9937

        status_code, res = self._post(
            "/api/appointments",
            {
                "doctor_id": 1,
                "patient_id": 1,
                "booking_type": "SELF",
                "patient_name": "Max Mustermann",
                "phone_no": "+49-30-5555001",
                "gender": "Male",
                "dob": "1990-05-15",
                "start_time": slot_too_soon.isoformat(),
                "end_time": (slot_too_soon + timedelta(minutes=30)).isoformat(),
                "gdpr_consent": True,
                "latitude": hamburg_lat,
                "longitude": hamburg_lon,
            },
            token=token,
        )
        self.assertEqual(status_code, 400)
        self.assertIn("Selected slot does not allow enough travel time", res.get("detail", ""))

    def test_manual_booking_without_coordinates_bypasses_check(self):
        if not self.server_online:
            self.skipTest("Live backend not running")
        _, login_res = self._post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
        )
        token = login_res.get("token")
        future_slot = (datetime.now() + timedelta(days=4)).replace(
            hour=11, minute=0, second=0, microsecond=0
        )
        status_code, _res = self._post(
            "/api/appointments",
            {
                "doctor_id": 1,
                "patient_id": 1,
                "booking_type": "SELF",
                "patient_name": "Max Mustermann",
                "phone_no": "+49-30-5555001",
                "gender": "Male",
                "dob": "1990-05-15",
                "start_time": future_slot.isoformat(),
                "end_time": (future_slot + timedelta(minutes=30)).isoformat(),
                "gdpr_consent": True,
            },
            token=token,
        )
        self.assertIn(status_code, (201, 409))


if __name__ == "__main__":
    unittest.main()

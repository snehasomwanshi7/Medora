"""
Comprehensive Django + DRF Parity & Security Test Suite.
Runs against an isolated Django test PostgreSQL database without modifying existing data.
"""

from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from accounts.authentication import create_jwt
from accounts.hashers import hash_password, verify_password
from accounts.models import Patient, User
from appointments.models import Appointment
from compliance.models import AuditLog, UserConsent
from doctors.models import Advertisement, Doctor, DoctorReview, DoctorSchedule
from notifications.models import Notification


class BasePlatformTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

        # Seed Admin
        self.admin_user = User.objects.create(
            email="admin@docfinder.de",
            password_hash=hash_password("Admin@123"),
            role="ADMIN",
            is_active=True,
        )

        # Seed Patient 1 & Patient 2
        self.patient_user = User.objects.create(
            email="max.mustermann@example.de",
            password_hash=hash_password("Patient@123"),
            role="PATIENT",
            is_active=True,
        )
        self.patient1 = Patient.objects.create(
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

        self.other_patient_user = User.objects.create(
            email="other.patient@example.de",
            password_hash=hash_password("Patient@123"),
            role="PATIENT",
            is_active=True,
        )
        self.patient2 = Patient.objects.create(
            user=self.other_patient_user,
            firstname="Other",
            lastname="Patient",
            email="other.patient@example.de",
            phone="+49-30-5555999",
            home_address="Berlin",
            area_pincode="10117",
            dob=date(1992, 1, 1),
            gender="Female",
        )

        # Seed Doctor 1 & Doctor 2
        self.doctor_user = User.objects.create(
            email="anna.muller@hospital.de",
            password_hash=hash_password("Doctor@123"),
            role="DOCTOR",
            is_active=True,
        )
        self.doctor1 = Doctor.objects.create(
            user=self.doctor_user,
            firstname="Anna",
            lastname="Müller",
            email="anna.muller@hospital.de",
            phone="+49-30-1234001",
            hospital_address="Charité Universitätsmedizin, Berlin",
            area_pincode="10117",
            dob=date(1978, 3, 15),
            gender="Female",
            degree="MD, DCH",
            specialization="Pediatrics",
            license_no="DE-PED-10001",
            experience_years=18,
            fees_euro="85.00",
            approval_status="APPROVED",
        )
        DoctorSchedule.objects.create(
            doctor=self.doctor1,
            working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        )

        self.other_doctor_user = User.objects.create(
            email="markus.schmidt@hospital.de",
            password_hash=hash_password("Doctor@123"),
            role="DOCTOR",
            is_active=True,
        )
        self.doctor2 = Doctor.objects.create(
            user=self.other_doctor_user,
            firstname="Markus",
            lastname="Schmidt",
            email="markus.schmidt@hospital.de",
            phone="+49-30-1234002",
            hospital_address="Deutsches Herzzentrum, Berlin",
            area_pincode="13353",
            dob=date(1970, 7, 22),
            gender="Male",
            degree="MD",
            specialization="Cardiology",
            license_no="DE-CAR-10002",
            experience_years=25,
            fees_euro="120.00",
            approval_status="APPROVED",
        )
        DoctorSchedule.objects.create(doctor=self.doctor2)

    def auth_headers(self, user: User) -> dict:
        token = create_jwt(user.id, user.email, user.role)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


class TestModelsAndBcryptCompatibility(BasePlatformTestCase):
    def test_model_table_names_and_defaults(self):
        self.assertEqual(User._meta.db_table, "users")
        self.assertEqual(Doctor._meta.db_table, "doctors")
        self.assertEqual(Patient._meta.db_table, "patients")
        self.assertEqual(Appointment._meta.db_table, "appointments")
        self.assertEqual(Advertisement._meta.db_table, "advertisements")
        self.assertEqual(UserConsent._meta.db_table, "user_consents")
        self.assertEqual(AuditLog._meta.db_table, "audit_logs")

        ad = Advertisement(
            title="Promo",
            image_url="https://example.com/a.png",
            target_link="https://example.com",
            placement_location="HOME_BANNER",
        )
        self.assertFalse(ad.is_active)

        doc_user = User(email="newdoc@test.de", password_hash="x", role="DOCTOR")
        pat_user = User(email="newpat@test.de", password_hash="x", role="PATIENT")
        self.assertFalse(doc_user.is_active)
        self.assertTrue(pat_user.is_active)

    def test_raw_fastapi_bcrypt_hashes_verify(self):
        # Exact hash from db/init.sql for Admin@123
        admin_hash = "$2b$12$cPXXFfwJAJNQRN2GjtwiHubvpMMytW9DQw6l3axrhhBdZVsQQ2qoW"
        self.assertTrue(verify_password("Admin@123", admin_hash))
        self.assertFalse(verify_password("WrongPass", admin_hash))


class TestAuthOTPAndTrailingSlashParity(BasePlatformTestCase):
    def test_login_lockout_and_me_routes_no_redirect(self):
        # Missing/wrong password 2 times -> 423 Locked
        r1 = self.client.post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "wrong"},
            format="json",
        )
        self.assertEqual(r1.status_code, 401)
        r2 = self.client.post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "wrong"},
            format="json",
        )
        self.assertEqual(r2.status_code, 401)
        r3 = self.client.post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
            format="json",
        )
        self.assertEqual(r3.status_code, 423)

        # Reset password unlocks
        reset_res = self.client.post(
            "/api/auth/reset-password",
            {"email": "max.mustermann@example.de", "new_password": "Patient@123"},
            format="json",
        )
        self.assertEqual(reset_res.status_code, 200)

        login_res = self.client.post(
            "/api/auth/login",
            {"email": "max.mustermann@example.de", "password": "Patient@123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        token = login_res.json()["token"]

        # Both /api/users/me and /api/auth/me (and trailing slashes) return 200 without 301
        for path in ("/api/users/me", "/api/users/me/", "/api/auth/me", "/api/auth/me/"):
            me_res = self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {token}")
            self.assertEqual(me_res.status_code, 200)
            self.assertEqual(me_res.json()["email"], "max.mustermann@example.de")

    @patch("notifications.services.send_otp_sms")
    def test_otp_send_and_verify_auto_creates_patient(self, _mock_sms):
        mobile = "+4917612345678"
        with patch("accounts.views.secrets.randbelow", return_value=111111):
            send_res = self.client.post("/api/auth/send-otp", {"mobile_number": mobile}, format="json")
        self.assertEqual(send_res.status_code, 200)

        # Wrong OTP -> 401
        bad_res = self.client.post(
            "/api/auth/verify-otp",
            {"mobile_number": mobile, "otp": "000000"},
            format="json",
        )
        self.assertEqual(bad_res.status_code, 401)

        # Valid OTP (randbelow=111111 + 100000 = 211111) -> 200 + auto-created active Patient
        ok_res = self.client.post(
            "/api/auth/verify-otp",
            {"mobile_number": mobile, "otp": "211111"},
            format="json",
        )
        self.assertEqual(ok_res.status_code, 200)
        body = ok_res.json()
        self.assertTrue(body["is_new_user"])
        self.assertTrue(body["is_active"])
        self.assertEqual(body["role"], "PATIENT")
        self.assertIn("token", body)


class TestDiscoveryAndSecurityHeaders(BasePlatformTestCase):
    def test_doctor_search_synonym_and_date_filter(self):
        # Search with medical synonym & date filter
        today_str = date.today().strftime("%Y-%m-%d")
        res = self.client.get(f"/api/doctors/search?q=child&date={today_str}&pincode=10117")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["doctors"][0]["firstname"], "Anna")

        stats = self.client.get("/api/stats/active-patients")
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()["count"], 2)

    def test_conditional_csp_and_openapi_and_cors(self):
        # Strict CSP on /api/*
        api_res = self.client.get("/api/health", HTTP_ORIGIN="http://localhost:3000")
        self.assertEqual(api_res.status_code, 200)
        self.assertIn("script-src 'self' 'unsafe-inline';", api_res["Content-Security-Policy"])
        self.assertNotIn("unpkg.com", api_res["Content-Security-Policy"])
        self.assertEqual(api_res["Access-Control-Allow-Origin"], "http://localhost:3000")

        # LAN IP CORS allowed in dev
        lan_res = self.client.get("/api/health", HTTP_ORIGIN="http://192.168.1.42:3000")
        self.assertEqual(lan_res["Access-Control-Allow-Origin"], "http://192.168.1.42:3000")

        # Relaxed CSP on /docs, /redoc, /openapi.json
        for doc_path in ("/docs", "/redoc", "/openapi.json"):
            doc_res = self.client.get(doc_path)
            self.assertEqual(doc_res.status_code, 200)
            self.assertIn("unpkg.com", doc_res["Content-Security-Policy"])

        schema_res = self.client.get("/openapi.json")
        schema = schema_res.json()
        self.assertIn("/api/appointments/instant-book", schema["paths"])
        self.assertIn("BearerAuth", schema["components"]["securitySchemes"])


class TestIDORGdprAndBookingFlow(BasePlatformTestCase):
    @patch("notifications.services._send_email_sync")
    @patch("notifications.services._send_sms_sync")
    def test_booking_reschedule_cancel_idor_and_gdpr(self, _mock_sms, _mock_email):
        future_start = (datetime.now() + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        future_end = future_start + timedelta(minutes=30)

        # 1. Admin blocked from booking -> 403 + ACCESS_BLOCKED
        admin_res = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor1.id,
                "patient_id": self.patient1.id,
                "booking_type": "SELF",
                "patient_name": "Admin",
                "phone_no": "+49123456",
                "gender": "Male",
                "dob": "1990-01-01",
                "start_time": future_start.isoformat(),
                "end_time": future_end.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self.auth_headers(self.admin_user),
        )
        self.assertEqual(admin_res.status_code, 403)
        self.assertTrue(AuditLog.objects.filter(action="ACCESS_BLOCKED", actor_user=self.admin_user).exists())

        # 2. Patient1 books appointment -> 201 + UserConsent + AuditLog
        book_res = self.client.post(
            "/api/appointments",
            {
                "doctor_id": self.doctor1.id,
                "patient_id": self.patient1.id,
                "booking_type": "SELF",
                "patient_name": "Max Mustermann",
                "phone_no": "+49-30-5555001",
                "gender": "Male",
                "dob": "1990-05-15",
                "symptoms_description": "Persistent fever",
                "start_time": future_start.isoformat(),
                "end_time": future_end.isoformat(),
                "gdpr_consent": True,
            },
            format="json",
            **self.auth_headers(self.patient_user),
        )
        self.assertEqual(book_res.status_code, 201)
        appt_id = book_res.json()["id"]
        self.assertTrue(
            UserConsent.objects.filter(
                user=self.patient_user, consent_type="HEALTH_DATA_PROCESSING_ART9", is_granted=True
            ).exists()
        )

        # 3. IDOR check: Patient2 trying to cancel Patient1's appointment -> 403 + ACCESS_BLOCKED
        idor_cancel = self.client.patch(
            f"/api/appointments/{appt_id}/cancel",
            **self.auth_headers(self.other_patient_user),
        )
        self.assertEqual(idor_cancel.status_code, 403)
        self.assertTrue(
            AuditLog.objects.filter(
                action="ACCESS_BLOCKED",
                actor_user=self.other_patient_user,
                target_resource_id=f"appointment_{appt_id}",
            ).exists()
        )

        # 4. IDOR check: Doctor2 trying to access Doctor1's schedule config -> 403 + ACCESS_BLOCKED
        idor_doc = self.client.get(
            f"/api/doctor/schedule-config?doctor_id={self.doctor1.id}",
            **self.auth_headers(self.other_doctor_user),
        )
        self.assertEqual(idor_doc.status_code, 403)
        self.assertTrue(
            AuditLog.objects.filter(action="ACCESS_BLOCKED", actor_user=self.other_doctor_user).exists()
        )

        # 5. Reschedule by Patient1 -> 200
        new_start = future_start + timedelta(days=1)
        new_end = new_start + timedelta(minutes=30)
        resched_res = self.client.patch(
            f"/api/appointments/{appt_id}/reschedule",
            {"new_start_time": new_start.isoformat(), "new_end_time": new_end.isoformat()},
            format="json",
            **self.auth_headers(self.patient_user),
        )
        self.assertEqual(resched_res.status_code, 200)

        # 6. Cancel by Patient1 -> 200
        cancel_res = self.client.patch(
            f"/api/appointments/{appt_id}/cancel",
            **self.auth_headers(self.patient_user),
        )
        self.assertEqual(cancel_res.status_code, 200)
        self.assertEqual(cancel_res.json()["status"], "CANCELLED")

        # 7. GDPR Export + Anonymize
        exp_res = self.client.get("/api/patients/me/export-data", **self.auth_headers(self.patient_user))
        self.assertEqual(exp_res.status_code, 200)
        self.assertEqual(exp_res.json()["user_account"]["email"], "max.mustermann@example.de")

        anon_res = self.client.post("/api/patients/me/anonymize", **self.auth_headers(self.patient_user))
        self.assertEqual(anon_res.status_code, 200)
        self.patient_user.refresh_from_db()
        self.assertFalse(self.patient_user.is_active)
        self.assertIn("@anonymized.docfinder", self.patient_user.email)


class TestAdminDoctorFeaturesThrottlingAndLimits(BasePlatformTestCase):
    def test_admin_user_doctor_approval_ads_and_reports(self):
        # Register new pending doctor (is_active=False by default)
        reg_res = self.client.post(
            "/api/auth/register",
            {
                "email": "pending.doc@hospital.de",
                "password": "Doctor@123",
                "role": "DOCTOR",
                "firstname": "Clara",
                "lastname": "Vogel",
                "phone": "+49-30-9999000",
                "hospital_address": "Munich Clinic",
                "area_pincode": "81377",
                "degree": "MD",
                "specialization": "Dermatology",
                "license_no": "DE-DER-99001",
                "experience_years": 9,
                "fees_euro": "90.00",
            },
            format="json",
        )
        self.assertEqual(reg_res.status_code, 201)
        self.assertFalse(reg_res.json()["is_active"])
        doc_id = reg_res.json()["profile_id"]

        # Pending login blocked -> 403
        pre_login = self.client.post(
            "/api/auth/login",
            {"email": "pending.doc@hospital.de", "password": "Doctor@123"},
            format="json",
        )
        self.assertEqual(pre_login.status_code, 403)

        # Admin lists pending & approves
        pend = self.client.get("/api/admin/doctors/pending", **self.auth_headers(self.admin_user))
        self.assertEqual(pend.status_code, 200)
        self.assertTrue(any(d["id"] == doc_id for d in pend.json()))

        app_res = self.client.post(
            f"/api/admin/doctors/{doc_id}/approve",
            **self.auth_headers(self.admin_user),
        )
        self.assertEqual(app_res.status_code, 200)

        # Approved doctor can now log in
        post_login = self.client.post(
            "/api/auth/login",
            {"email": "pending.doc@hospital.de", "password": "Doctor@123"},
            format="json",
        )
        self.assertEqual(post_login.status_code, 200)

        # Ads CRUD (default is_active=False)
        ad_res = self.client.post(
            "/api/admin/ads",
            {
                "title": "Lab Discount",
                "image_url": "https://example.com/ad.jpg",
                "target_link": "https://example.com",
                "placement_location": "HOME_BANNER",
            },
            format="json",
            **self.auth_headers(self.admin_user),
        )
        self.assertEqual(ad_res.status_code, 201)
        self.assertFalse(ad_res.json()["is_active"])

        # Reports
        rep_res = self.client.get("/api/admin/reports/doctors", **self.auth_headers(self.admin_user))
        self.assertEqual(rep_res.status_code, 200)
        self.assertTrue(len(rep_res.json()) >= 2)

    def test_doctor_holidays_schedule_reviews_status_and_ai(self):
        # Dynamic schedule
        sched_res = self.client.get(f"/api/doctors/{self.doctor1.id}/schedule")
        self.assertEqual(sched_res.status_code, 200)
        self.assertIn("morning_slots", sched_res.json())

        # Doctor holiday create + duplicate 409
        h_date = (date.today() + timedelta(days=10)).isoformat()
        h1 = self.client.post(
            f"/api/doctor/holidays?doctor_id={self.doctor1.id}",
            {"holiday_date": h_date, "reason": "Conference"},
            format="json",
            **self.auth_headers(self.doctor_user),
        )
        self.assertEqual(h1.status_code, 201)
        h2 = self.client.post(
            f"/api/doctor/holidays?doctor_id={self.doctor1.id}",
            {"holiday_date": h_date, "reason": "Conference"},
            format="json",
            **self.auth_headers(self.doctor_user),
        )
        self.assertEqual(h2.status_code, 409)

        # AI Symptom expand
        ai_res = self.client.post(
            "/api/ai/describe-symptoms",
            {"keywords": "severe chest pain, shortness of breath", "patient_age": 45},
            format="json",
        )
        self.assertEqual(ai_res.status_code, 200)
        self.assertEqual(ai_res.json()["suggested_specialization"], "Cardiology")

    def test_login_rate_limiting_returns_429(self):
        cache.clear()
        for i in range(5):
            res = self.client.post(
                "/api/auth/login",
                {"email": f"nobody{i}@example.com", "password": "wrong"},
                format="json",
            )
            self.assertEqual(res.status_code, 401)
        throttled = self.client.post(
            "/api/auth/login",
            {"email": "nobody6@example.com", "password": "wrong"},
            format="json",
        )
        self.assertEqual(throttled.status_code, 429)

    def test_social_login_and_payload_size_limit(self):
        soc = self.client.post(
            "/api/auth/social",
            {"provider": "GOOGLE", "email": "socialnew@gmail.com", "firstname": "Sam", "lastname": "Lee"},
            format="json",
        )
        self.assertEqual(soc.status_code, 202)
        self.assertTrue(soc.json()["requires_onboarding"])

        # Content-Length > 2MB -> 413
        big_res = self.client.post(
            "/api/ai/describe-symptoms",
            data='{"keywords": "fever"}',
            content_type="application/json",
            CONTENT_LENGTH=str(3 * 1024 * 1024),
        )
        self.assertEqual(big_res.status_code, 413)

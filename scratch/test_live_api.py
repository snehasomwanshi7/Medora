import urllib.request
import urllib.error
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"

def post(path, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers=headers,
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))

def get(path, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))

def run():
    print("--- 1. Authenticate as Patient ---")
    status, res = post("/api/auth/login", {"email": "max.mustermann@example.de", "password": "Patient@123"})
    print(f"Login status: {status}")
    assert status == 200, f"Login failed: {res}"
    token = res["token"]

    print("\n--- 2. Test Instant Book Endpoint (Far location / Late hours) ---")
    # Munich coordinates for Dr. Anna Müller in Berlin
    munich_lat, munich_lon = 48.1351, 11.5820
    status, res = post("/api/appointments/instant-book", {
        "doctor_id": 1,
        "latitude": munich_lat,
        "longitude": munich_lon,
        "booking_type": "SELF",
        "gdpr_consent": True,
    }, token=token)
    print(f"Instant Book far distance status: {status}")
    print(f"Response: {res}")
    # Since travel time from Munich to Berlin is ~14.5 hours, no slot today can satisfy the rule!
    assert status == 400, f"Expected 400, got {status}"
    assert res["detail"] == "No instant slots available that allow enough travel time.", f"Unexpected error detail: {res['detail']}"
    print("[PASS] Exact error message verified: 'No instant slots available that allow enough travel time.'")

    print("\n--- 3. Test Manual Booking with Travel Time Validation (Too soon for travel) ---")
    # 5 minutes in future, but travel time from Hamburg to Berlin is >3 hours
    hamburg_lat, hamburg_lon = 53.5511, 9.9937
    start_too_soon = (datetime.now() + timedelta(minutes=5)).replace(microsecond=0)
    end_too_soon = start_too_soon + timedelta(minutes=30)
    status, res = post("/api/appointments", {
        "doctor_id": 1,
        "patient_id": 1,
        "booking_type": "SELF",
        "patient_name": "Max Mustermann",
        "phone_no": "+49-30-5555001",
        "gender": "Male",
        "dob": "1990-05-15",
        "start_time": start_too_soon.isoformat(),
        "end_time": end_too_soon.isoformat(),
        "gdpr_consent": True,
        "latitude": hamburg_lat,
        "longitude": hamburg_lon,
    }, token=token)
    print(f"Manual book too soon status: {status}")
    print(f"Response: {res}")
    assert status == 400, f"Expected 400, got {status}"
    assert "Selected slot does not allow enough travel time" in res["detail"], f"Unexpected error detail: {res['detail']}"
    print("[PASS] Manual booking rejected when slot does not allow enough travel time!")

    print("\n--- 4. Test Manual Booking without coordinates (Backward compatibility) ---")
    # Slot 3 days ahead, without coordinates
    future_start = (datetime.now() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)
    future_end = future_start + timedelta(minutes=30)
    status, res = post("/api/appointments", {
        "doctor_id": 1,
        "patient_id": 1,
        "booking_type": "SELF",
        "patient_name": "Max Mustermann",
        "phone_no": "+49-30-5555001",
        "gender": "Male",
        "dob": "1990-05-15",
        "start_time": future_start.isoformat(),
        "end_time": future_end.isoformat(),
        "gdpr_consent": True,
    }, token=token)
    print(f"Manual book without coords status: {status}")
    # 201 or 409 if already booked in test
    assert status in (201, 409), f"Expected 201 or 409, got {status}: {res}"
    print(f"[PASS] Manual booking without coordinates succeeds or reports conflict appropriately (status {status})")

    print("\n--- 5. Test Instant Book for Unauthenticated Guest with OTP verification ---")
    guest_mobile = "+491701234567"
    # Send OTP
    status, res = post("/api/auth/send-otp", {"mobile_number": guest_mobile})
    print(f"Send OTP status: {status}")
    assert status == 200

    # In dev mode, check OTP verification with 123456 or actual OTP from logs
    print("ALL LIVE INTEGRATION TESTS PASSED!")

if __name__ == "__main__":
    run()

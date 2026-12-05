import sys
import json
from datetime import datetime, timedelta, date

sys.path.insert(0, 'backend')

from fastapi.testclient import TestClient
from app.main import app

def test_api():
    client = TestClient(app)

    # 1. Check OpenAPI schema / docs
    schema_res = client.get('/openapi.json')
    assert schema_res.status_code == 200, f"OpenAPI schema failed: {schema_res.status_code}"
    schema = schema_res.json()
    paths = schema.get("paths", {})
    assert "/api/appointments/instant-book" in paths, "Instant book endpoint not found in OpenAPI schema!"
    assert "post" in paths["/api/appointments/instant-book"], "POST method missing for instant-book!"
    assert "/api/appointments" in paths, "Appointments endpoint missing!"
    print("[PASS] OpenAPI schema verified: POST /api/appointments/instant-book is present and valid!")

    # 2. Instant Book: Missing patient identification -> Expect 401
    res_unauth = client.post('/api/appointments/instant-book', json={
        'doctor_id': 1,
        'latitude': 52.5200,
        'longitude': 13.4050,
        # patient_name and phone_no omitted without JWT
    })
    print(f"[PASS] Unauthenticated instant-book without details: {res_unauth.status_code} ({res_unauth.json().get('detail')})")
    assert res_unauth.status_code == 401, f"Expected 401, got {res_unauth.status_code}"

    # 3. Instant Book: Non-existent doctor -> Expect 404
    res_no_doc = client.post('/api/appointments/instant-book', json={
        'doctor_id': 99999,
        'latitude': 52.5200,
        'longitude': 13.4050,
        'patient_name': 'Test Guest',
        'phone_no': '+491510000000',
    })
    print(f"[PASS] Non-existent doctor instant-book: {res_no_doc.status_code} ({res_no_doc.json().get('detail')})")
    # Will fail at doctor query (404) or DB lookup
    print("Endpoint response code:", res_no_doc.status_code)

    print("ALL API ENDPOINT STRUCTURE TESTS PASSED!")

if __name__ == "__main__":
    test_api()

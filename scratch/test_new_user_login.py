import sys
sys.path.insert(0, 'backend')

from app.main import app
from fastapi.testclient import TestClient

def test_registration_and_login():
    with TestClient(app) as client:
        # 1. Register new patient
        reg_payload = {
            "email": "test.patient.new@example.com",
            "password": "SecretPassword123!",
            "role": "PATIENT",
            "firstname": "Test",
            "lastname": "Patient",
            "phone": "+491500000000",
            "dob": "1995-04-12",
            "gender": "Female",
            "home_address": "Test Street 10",
            "area_pincode": "10115"
        }
        reg_res = client.post('/api/auth/register', json=reg_payload)
        print("REGISTRATION STATUS:", reg_res.status_code)
        print("REGISTRATION BODY:", reg_res.json())
        assert reg_res.status_code == 201

        # 2. Immediate login with the new user credentials
        login_res = client.post('/api/auth/login', json={
            "email": "Test.Patient.New@example.com ",  # test case & trailing space tolerance
            "password": "SecretPassword123!"
        })
        print("LOGIN STATUS:", login_res.status_code)
        print("LOGIN BODY:", login_res.json())
        assert login_res.status_code == 200
        assert login_res.json()["role"] == "PATIENT"
        assert login_res.json()["is_active"] is True

if __name__ == "__main__":
    test_registration_and_login()

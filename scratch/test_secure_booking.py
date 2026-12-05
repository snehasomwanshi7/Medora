import asyncio
import sys
from datetime import datetime, timedelta

sys.path.insert(0, 'backend')

from app.database import create_pool
from app.main import app
from fastapi.testclient import TestClient

async def run():
    pool = await create_pool()
    with TestClient(app) as client:
        # 1. Unauthenticated Request -> Expect 401 Unauthorized
        res_unauth = client.post('/api/appointments', json={
            'doctor_id': 1,
            'booking_type': 'SELF',
            'patient_name': 'Anonymous User',
            'phone_no': '+4912345678',
            'gender': 'Male',
            'dob': '1990-01-01',
            'start_time': (datetime.utcnow() + timedelta(days=2)).isoformat(),
            'end_time': (datetime.utcnow() + timedelta(days=2, minutes=30)).isoformat()
        })
        print("1. Unauthenticated Booking Status (Expected 401):", res_unauth.status_code)

        # 2. Login as ADMIN -> Expect 403 Forbidden
        admin_login = client.post('/api/auth/login', json={'email': 'admin@docfinder.de', 'password': 'Admin@123'})
        admin_token = admin_login.json().get('token')

        res_admin = client.post('/api/appointments', json={
            'doctor_id': 1,
            'booking_type': 'SELF',
            'patient_name': 'Admin User',
            'phone_no': '+4912345678',
            'gender': 'Male',
            'dob': '1990-01-01',
            'start_time': (datetime.utcnow() + timedelta(days=2)).isoformat(),
            'end_time': (datetime.utcnow() + timedelta(days=2, minutes=30)).isoformat()
        }, headers={'Authorization': f'Bearer {admin_token}'})
        print("2. Admin Booking Status (Expected 403):", res_admin.status_code, res_admin.json())

        # 3. Login as PATIENT -> Expect 201 Created
        patient_login = client.post('/api/auth/login', json={'email': 'max.mustermann@example.de', 'password': 'Patient@123'})
        patient_token = patient_login.json().get('token')

        res_patient = client.post('/api/appointments', json={
            'doctor_id': 1,
            'booking_type': 'SELF',
            'patient_name': 'Max Mustermann',
            'phone_no': '+4912345678',
            'gender': 'Male',
            'dob': '1990-01-01',
            'start_time': (datetime.utcnow() + timedelta(days=3)).isoformat(),
            'end_time': (datetime.utcnow() + timedelta(days=3, minutes=30)).isoformat()
        }, headers={'Authorization': f'Bearer {patient_token}'})
        print("3. Patient Booking Status (Expected 201):", res_patient.status_code)
        if res_patient.status_code == 201:
            print("Appointment Response Patient ID:", res_patient.json().get('patient_id'))

if __name__ == "__main__":
    asyncio.run(run())

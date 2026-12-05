import asyncio
import sys
sys.path.insert(0, 'backend')

from app.database import create_pool
from app.main import app
from fastapi.testclient import TestClient

async def run():
    pool = await create_pool()
    with TestClient(app) as client:
        login_res = client.post('/api/auth/login', json={'email': 'admin@docfinder.de', 'password': 'Admin@123'})
        print("Login Status:", login_res.status_code)
        print("Login Body:", login_res.json())
        token = login_res.json().get('token')

        res = client.post('/api/admin/users', json={
            'email': 'newdoc@example.com',
            'password': 'Password123!',
            'role': 'DOCTOR',
            'firstname': 'New',
            'lastname': 'Doctor',
            'phone': '+4912345678',
            'specialization': 'Cardiology'
        }, headers={'Authorization': f'Bearer {token}'})
        print("Create User Status:", res.status_code)
        print("Create User Response:", res.json())

if __name__ == "__main__":
    asyncio.run(run())

import asyncio
import sys
import bcrypt
sys.path.insert(0, 'backend')

from app.database import create_pool
from app.main import app
from fastapi.testclient import TestClient

async def check():
    pool = await create_pool()
    user = await pool.fetchrow("SELECT * FROM users WHERE email = $1", "anna.muller@hospital.de")
    print("USER ROW:", dict(user) if user else "NOT FOUND")

    if user:
        doc = await pool.fetchrow("SELECT * FROM doctors WHERE user_id = $1", user["id"])
        print("DOCTOR ROW:", dict(doc) if doc else "NOT FOUND")

        hash_str = user["password_hash"]
        print("PASSWORD MATCH Doctor@123:", bcrypt.checkpw(b"Doctor@123", hash_str.encode("utf-8")))

    with TestClient(app) as client:
        res = client.post('/api/auth/login', json={'email': 'anna.muller@hospital.de', 'password': 'Doctor@123'})
        print("LOGIN STATUS:", res.status_code)
        print("LOGIN RESPONSE:", res.json())

if __name__ == "__main__":
    asyncio.run(check())

import sys
sys.path.insert(0, 'backend')

# pyrefly: ignore [missing-import]
from app.main import app
from fastapi.testclient import TestClient

def check():
    with TestClient(app) as client:
        res = client.post('/api/auth/login', json={'email': 'admin@docfinder.de', 'password': 'Admin@123'})
        print("ADMIN LOGIN STATUS:", res.status_code)
        print("ADMIN LOGIN RESPONSE:", res.json())

if __name__ == "__main__":
    check()

import asyncio
import sys

sys.path.insert(0, 'backend')

from app.database import create_pool
from app.routers.auth import hash_password, verify_password

async def main():
    pool = await create_pool()
    
    # 1. Generate clean verified hash for Admin@123
    admin_pass = "Admin@123"
    admin_hash = hash_password(admin_pass)
    print("New Admin Hash:", admin_hash)
    print("Self check:", verify_password(admin_pass, admin_hash))

    patient_pass = "Patient@123"
    patient_hash = hash_password(patient_pass)

    doctor_pass = "Doctor@123"
    doctor_hash = hash_password(doctor_pass)

    # 2. Update users in DB directly
    async with pool.acquire() as conn:
        # Reset Admin account
        res_admin = await conn.execute(
            """
            UPDATE users 
            SET password_hash = $1, is_active = TRUE, failed_login_attempts = 0, disable_reason_message = NULL
            WHERE email = 'admin@docfinder.de'
            """,
            admin_hash
        )
        print("Updated Admin:", res_admin)

        # Reset Patient account
        res_pat = await conn.execute(
            """
            UPDATE users 
            SET password_hash = $1, is_active = TRUE, failed_login_attempts = 0, disable_reason_message = NULL
            WHERE email = 'max.mustermann@example.de'
            """,
            patient_hash
        )
        print("Updated Patient:", res_pat)

        # Reset Doctor accounts
        res_doc = await conn.execute(
            """
            UPDATE users 
            SET password_hash = $1, is_active = TRUE, failed_login_attempts = 0, disable_reason_message = NULL
            WHERE role = 'DOCTOR'
            """,
            doctor_hash
        )
        print("Updated Doctors:", res_doc)

        # Print admin user row
        row = await conn.fetchrow("SELECT id, email, role, is_active, failed_login_attempts, password_hash FROM users WHERE email = 'admin@docfinder.de'")
        print("Admin DB Record:", dict(row) if row else "NOT FOUND")

        if row:
            is_valid = verify_password("Admin@123", row["password_hash"])
            print("Password Verification against DB row:", is_valid)

if __name__ == "__main__":
    asyncio.run(main())

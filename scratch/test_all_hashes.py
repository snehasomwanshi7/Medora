import bcrypt

admin_h = "$2b$12$LJ3m4ys3Lk8WY9qGzQIJUeKxPvRvnXs.7MpGqBv1FhVKdES3CYXbW"
patient_h = "$2b$12$8kV7fXJLMz3v2pYQR6NwAOgR5Yx1ZkMh2pW8JtLqd.rYvN3iMv7oS"
doctor_h = "$2b$12$wN5p7Tq8LxK2vRfYJmHsA.Qd3Gx9ZhV1pW6yMcBn4sI0jF8eKtXu"

print("Admin@123 match init.sql:", bcrypt.checkpw(b"Admin@123", admin_h.encode()))
print("Patient@123 match init.sql:", bcrypt.checkpw(b"Patient@123", patient_h.encode()))
print("Doctor@123 match init.sql:", bcrypt.checkpw(b"Doctor@123", doctor_h.encode()))

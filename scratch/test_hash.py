import bcrypt

h = "$2b$12$wN5p7Tq8LxK2vRfYJmHsA.Qd3Gx9ZhV1pW6yMcBn4sI0jF8eKtXu"
print("Hash len:", len(h))
try:
    res = bcrypt.checkpw(b"Doctor@123", h.encode('utf-8'))
    print("Doctor@123 matches init.sql hash?", res)
except Exception as e:
    print("Error checking pw:", e)

# Generate fresh hash for Doctor@123
fresh = bcrypt.hashpw(b"Doctor@123", bcrypt.gensalt()).decode('utf-8')
print("Fresh hash for Doctor@123:", fresh)
print("Fresh matches Doctor@123?", bcrypt.checkpw(b"Doctor@123", fresh.encode('utf-8')))

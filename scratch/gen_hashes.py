import bcrypt

def gen(pw):
    h = bcrypt.hashpw(pw.encode('utf-8'), bcrypt.gensalt(12)).decode('utf-8')
    assert bcrypt.checkpw(pw.encode('utf-8'), h.encode('utf-8'))
    return h

print("Admin@123:", gen("Admin@123"))
print("Patient@123:", gen("Patient@123"))
print("Doctor@123:", gen("Doctor@123"))

"""
Bcrypt Password Hashing Utilities & Custom Django Password Hasher.

Maintains 100% hash parity with raw PostgreSQL `$2b$12$...` bcrypt hashes
created by the legacy FastAPI backend.
"""

import bcrypt
from django.contrib.auth.hashers import BasePasswordHasher, check_password as django_check_password
from django.utils.crypto import constant_time_compare


def hash_password(plain: str) -> str:
    """Hash a plaintext password into raw bcrypt format (`$2b$12$...`)."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verify plaintext password against raw `$2b$`/`$2a$`/`$2y$` bcrypt or Django-prefixed hash."""
    if not plain or not hashed:
        return False
    try:
        if hashed.startswith(("$2b$", "$2a$", "$2y$")):
            return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
        return django_check_password(plain, hashed)
    except Exception:
        return False


class RawBCryptPasswordHasher(BasePasswordHasher):
    """
    Custom Django password hasher supporting raw bcrypt hashes (`$2b$...`)
    as well as Django's prefixed format when wrapped via `raw_bcrypt$`.
    """

    algorithm = "raw_bcrypt"
    rounds = 12

    def salt(self):
        return bcrypt.gensalt(rounds=self.rounds).decode("ascii")

    def encode(self, password, salt):
        hashed = bcrypt.hashpw(password.encode("utf-8"), salt.encode("ascii")).decode("ascii")
        return f"{self.algorithm}${hashed}"

    def decode(self, encoded):
        algorithm, data = encoded.split("$", 1)
        assert algorithm == self.algorithm
        return {"algorithm": algorithm, "hash": data}

    def verify(self, password, encoded):
        raw_hash = encoded.split("$", 1)[1] if encoded.startswith(f"{self.algorithm}$") else encoded
        try:
            computed = bcrypt.hashpw(password.encode("utf-8"), raw_hash.encode("utf-8")).decode("utf-8")
            return constant_time_compare(computed, raw_hash)
        except Exception:
            return False

    def safe_summary(self, encoded):
        return {"algorithm": self.algorithm, "hash": "******"}

    def harden_runtime(self, password, encoded):
        pass

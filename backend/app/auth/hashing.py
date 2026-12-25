import base64
import hashlib
import bcrypt


def _prepare(password: str) -> bytes:
    # bcrypt reads 72 bytes at most, so long (or Tamil) passwords are digested first
    return base64.b64encode(hashlib.sha256(password.encode()).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt()).decode()


def verify(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(_prepare(password), hashed.encode())


DUMMY = hash_password("no such user")         # keeps the timing equal when the email is unknown

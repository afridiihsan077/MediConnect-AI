"""Password hashing and JWT token utilities."""
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

ROLE_PATIENT = "patient"
ROLE_DOCTOR = "doctor"
ROLE_HOSPITAL_STAFF = "hospital_staff"
ROLE_SUPER_ADMIN = "super_admin"
ALL_ROLES = (ROLE_PATIENT, ROLE_DOCTOR, ROLE_HOSPITAL_STAFF, ROLE_SUPER_ADMIN)

# bcrypt only hashes the first 72 bytes
_MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:_MAX_PASSWORD_BYTES], bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:_MAX_PASSWORD_BYTES], hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": subject, "role": role, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(subject: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": subject, "role": role, "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict | None:
    """Return the token payload, or None if invalid/expired."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


__all__ = [
    "hash_password", "verify_password",
    "create_access_token", "create_refresh_token", "decode_token",
    "ROLE_PATIENT", "ROLE_DOCTOR", "ROLE_HOSPITAL_STAFF", "ROLE_SUPER_ADMIN", "ALL_ROLES",
]

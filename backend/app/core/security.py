"""Mat khau, JWT, ma hoa cot. Moi thu lien quan bi mat o dung mot file."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

# ---------------------------------------------------------------- mat khau

# Do dai mat khau toi thieu. MOT so cho ca he thong: schema tao user, schema doi
# mat khau va script bootstrap truoc day moi cho mot nguong rieng (8 va 10), nen
# bootstrap bat 10 ky tu roi nguoi dung doi ngay sang 8 — luat chat hon thanh ra
# chi la mot buoc lam kho luc khoi tao.
MIN_PASSWORD_LENGTH = 10


def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode(), bcrypt.gensalt()).decode()


def verify_password(raw: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(raw.encode(), hashed.encode())
    except ValueError:
        return False


# ---------------------------------------------------------------- JWT


def create_access_token(subject: int | str, extra: dict[str, Any] | None = None) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_ttl_hours)).timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_alg)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_alg])
    except jwt.PyJWTError:
        return None


# ---------------------------------------------------------------- API key

def new_api_key() -> tuple[str, str, str]:
    """Tra ve (key_hien_mot_lan, prefix_luu_de_nhan_dien, hash_luu_DB)."""
    raw = "dp_" + secrets.token_urlsafe(32)
    return raw, raw[:11], hash_api_key(raw)


def hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------- ma hoa cot
#
# Token Facebook / credential GA4 KHONG BAO GIO luu dang thuong.
# Khong co FERNET_KEY -> suy ra khoa tu SECRET_KEY de dev chay duoc,
# nhung canh bao o startup vi doi SECRET_KEY se lam mat toan bo token.


def _fernet() -> Fernet:
    key = settings.fernet_key.strip()
    if not key:
        digest = hashlib.sha256(settings.secret_key.encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(value: str | None) -> str | None:
    if not value:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return None


def mask(value: str | None, keep: int = 4) -> str | None:
    """Hien thi bi mat cho nguoi dung ma khong tiet lo. API khong bao gio tra ban go."""
    if not value:
        return None
    if len(value) <= keep * 2:
        return "•" * len(value)
    return f"{value[:keep]}{'•' * 8}{value[-keep:]}"

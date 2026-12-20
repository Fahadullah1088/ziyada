"""Buyer OTP sessions and staff passwords. Access tokens are ES256. Refresh tokens rotate."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import DATA_DIR, session_scope
from .models import Bidder, RefreshToken, User, new_id, utcnow

PEPPER = os.environ.get("ZIYADA_PEPPER", "ziyada-demo-pepper-not-for-production")
ACCESS_MINUTES = 15
REFRESH_DAYS = 30
hasher = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)
_private = None
_public_pem = None


def identity_hash(value: str) -> str:
    return hmac.new(PEPPER.encode(), value.strip().encode(), hashlib.sha256).hexdigest()


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _keys():
    global _private, _public_pem
    if _private is not None:
        return _private
    path = DATA_DIR / "jwt-ec.pem"
    if path.exists():
        _private = serialization.load_pem_private_key(path.read_bytes(), password=None)
    else:
        _private = ec.generate_private_key(ec.SECP256R1())
        path.write_bytes(
            _private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    _public_pem = _private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return _private


def issue_access(principal_type: str, principal_id: str, aud: str, roles: list[str], extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": principal_id,
        "aud": aud,
        "typ": principal_type,
        "roles": roles,
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_MINUTES),
        "jti": new_id(),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, _keys(), algorithm="ES256")


def issue_refresh(session: Session, principal_type: str, principal_id: str, family_id: str | None = None) -> str:
    raw = secrets.token_urlsafe(32)
    family = family_id or new_id()
    session.add(
        RefreshToken(
            family_id=family,
            principal_type=principal_type,
            principal_id=principal_id,
            token_hash=sha256(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_DAYS),
        )
    )
    return raw


def rotate_refresh(session: Session, raw: str) -> tuple[str, str, str]:
    row = session.query(RefreshToken).filter_by(token_hash=sha256(raw)).one_or_none()
    now = datetime.now(timezone.utc)
    if row is None or row.expires_at.replace(tzinfo=row.expires_at.tzinfo or timezone.utc) < now:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHENTICATED"})
    if row.used_at is not None or row.revoked:
        session.query(RefreshToken).filter_by(family_id=row.family_id).update({"revoked": True})
        raise HTTPException(status_code=401, detail={"code": "REFRESH_REUSED"})
    row.used_at = now
    return row.principal_type, row.principal_id, issue_refresh(session, row.principal_type, row.principal_id, row.family_id)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def hash_password(password: str) -> str:
    return hasher.hash(password)


def current_totp(secret: str) -> str:
    return pyotp.TOTP(secret).now()


def check_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=1)


@dataclass
class Principal:
    type: str
    id: str
    aud: str
    roles: list[str]
    distributor_id: str | None = None


def _decode(token: str) -> Principal:
    try:
        payload = jwt.decode(token, _keys().public_key(), algorithms=["ES256"], audience=["buyer", "ops", "consignor"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHENTICATED"}) from exc
    return Principal(
        type=payload["typ"],
        id=payload["sub"],
        aud=payload["aud"],
        roles=list(payload.get("roles") or []),
        distributor_id=payload.get("distributorId"),
    )


def optional_principal(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Principal | None:
    if credentials is None:
        return None
    try:
        return _decode(credentials.credentials)
    except HTTPException:
        return None


def require_principal(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Principal:
    if credentials is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHENTICATED"})
    return _decode(credentials.credentials)


def require_roles(*roles: str):
    def checker(principal: Principal = Depends(require_principal)) -> Principal:
        if not any(role in principal.roles for role in roles):
            raise HTTPException(status_code=403, detail={"code": "FORBIDDEN"})
        return principal

    return checker


def client_ip(x_forwarded_for: str | None = Header(default=None)) -> str:
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return "local"


def staff_token(session: Session, user: User) -> dict:
    roles = [row.role for row in user.roles]
    aud = "consignor" if user.kind == "CONSIGNOR" else "ops"
    access = issue_access(user.kind.lower(), user.id, aud, roles, {"distributorId": user.distributor_id})
    refresh = issue_refresh(session, user.kind.lower(), user.id)
    return {"accessToken": access, "refreshToken": refresh, "roles": roles, "displayName": user.display_name_en}


def buyer_token(session: Session, bidder: Bidder) -> dict:
    access = issue_access("bidder", bidder.id, "buyer", ["R-BUY"] if bidder.type == "RETAIL" else ["R-FLT"])
    refresh = issue_refresh(session, "bidder", bidder.id)
    return {"accessToken": access, "refreshToken": refresh, "bidderId": bidder.id, "status": bidder.status}

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Dict, Optional

PRIMARY_ADMIN_EMAIL = os.getenv("PRIMARY_ADMIN_EMAIL", "omarrabbaa515@gmail.com").strip().lower()
JWT_SECRET = os.getenv("JWT_SECRET_KEY", "novapath_jwt_secret_key").strip()

_DEMO_USERS: Dict[str, Dict[str, str]] = {
    PRIMARY_ADMIN_EMAIL: {
        "email": PRIMARY_ADMIN_EMAIL,
        "password_hash": hashlib.sha256("Admin@2026".encode("utf-8")).hexdigest(),
        "role": "super_admin",
    },
    "client_build@novapath.local": {
        "email": "client_build@novapath.local",
        "password_hash": hashlib.sha256("Build@2026".encode("utf-8")).hexdigest(),
        "role": "build_user",
    },
    "client_free@novapath.local": {
        "email": "client_free@novapath.local",
        "password_hash": hashlib.sha256("Free@2026".encode("utf-8")).hexdigest(),
        "role": "free_user",
    },
}


class AccessDeniedError(PermissionError):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def verify_credentials(email: str, password: str) -> Optional[Dict[str, object]]:
    norm_email = email.strip().lower()
    user = _DEMO_USERS.get(norm_email)
    if not user:
        return None
    digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(user["password_hash"], digest):
        return None
    return {
        "email": norm_email,
        "role": user["role"],
        "is_primary_admin": norm_email == PRIMARY_ADMIN_EMAIL and user["role"] == "super_admin",
    }


def issue_session_token(email: str, role: str, ttl_seconds: int = 86400) -> str:
    payload = {
        "sub": email.strip().lower(),
        "role": role,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(JWT_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_session_token(token: str) -> Dict[str, object]:
    if not token or "." not in token:
        raise AccessDeniedError(401, "Invalid session token")
    b64, sig = token.split(".", 1)
    expected = hmac.new(JWT_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise AccessDeniedError(401, "Invalid token signature")
    padded = b64 + "=" * (-len(b64) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise AccessDeniedError(401, "Session expired")
    return payload


def require_primary_super_admin(authorization: Optional[str] = None) -> Dict[str, object]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AccessDeniedError(401, "Bearer token required")
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_session_token(token)
    email = str(claims.get("sub", "")).strip().lower()
    role = str(claims.get("role", "")).strip()

    if role != "super_admin" or email != PRIMARY_ADMIN_EMAIL:
        raise AccessDeniedError(
            403,
            "Access denied: restricted to the Primary Super Admin account only.",
        )
    return {
        "email": email,
        "role": role,
        "is_primary_admin": True,
    }

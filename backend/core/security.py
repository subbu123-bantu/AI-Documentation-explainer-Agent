import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.config import JWT_SECRET_KEY, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_DAYS
from backend.models.user import User
from backend.models.token import TokenBlacklist, LoginAudit, ApiKey as ApiKeyModel

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ─── Password ───

MIN_PASSWORD_LENGTH = 8


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def validate_password(password: str) -> str | None:
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
    if not re.search(r"[A-Za-z]", password):
        return "Password must contain at least one letter"
    if not re.search(r"\d", password):
        return "Password must contain at least one number"
    return None


# ─── JWT ───


def _jti() -> str:
    return uuid4().hex


def create_access_token(data: dict, device_fingerprint: str = "") -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({
        "exp": expire, "type": "access", "jti": _jti(),
        "dfp": hashlib.sha256(device_fingerprint.encode()).hexdigest()[:16] if device_fingerprint else "",
    })
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def create_refresh_token(data: dict, device_fingerprint: str = "") -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({
        "exp": expire, "type": "refresh", "jti": _jti(),
        "dfp": hashlib.sha256(device_fingerprint.encode()).hexdigest()[:16] if device_fingerprint else "",
    })
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except JWTError:
        return {}


def extract_bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    return authorization.split(" ", 1)[1]


def _is_token_blacklisted(jti: str, db: Session) -> bool:
    return db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first() is not None


def blacklist_token(jti: str, token_type: str, user_id: int, expires_at: datetime, db: Session):
    entry = TokenBlacklist(jti=jti, token_type=token_type, user_id=user_id, expires_at=expires_at)
    db.add(entry)


def get_user_from_token(token: str, db: Session):
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid access token")
    jti = payload.get("jti")
    if jti and _is_token_blacklisted(jti, db):
        raise HTTPException(status_code=401, detail="Token has been revoked")
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def verify_token_fingerprint(payload: dict, device_fingerprint: str) -> bool:
    expected = payload.get("dfp", "")
    if not expected:
        return True
    actual = hashlib.sha256(device_fingerprint.encode()).hexdigest()[:16] if device_fingerprint else ""
    return hmac.compare_digest(expected, actual)


# ─── Login Audit ───


def record_login_audit(
    db: Session,
    user_id: int | None,
    action: str,
    ip_address: str | None = None,
    device_fingerprint: str | None = None,
    user_agent: str | None = None,
    success: bool = True,
    detail: str | None = None,
):
    entry = LoginAudit(
        user_id=user_id,
        action=action,
        ip_address=ip_address,
        device_fingerprint=device_fingerprint,
        user_agent=user_agent,
        success=success,
        detail=detail,
    )
    db.add(entry)
    db.commit()


# ─── DB-Backed Rate Limiting ───


class DBRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int, action: str):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.action = action
        self._memory: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str, db: Session | None = None) -> None:
        if db:
            cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.window_seconds)
            count = db.query(LoginAudit).filter(
                LoginAudit.action == self.action,
                LoginAudit.ip_address == key,
                LoginAudit.timestamp >= cutoff,
            ).count()
            if count >= self.max_requests:
                raise HTTPException(
                    status_code=429,
                    detail=f"Too many requests. Try again later.",
                )
        else:
            now = time.time()
            cutoff = now - self.window_seconds
            self._memory[key] = [t for t in self._memory[key] if t > cutoff]
            if len(self._memory[key]) >= self.max_requests:
                raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
            self._memory[key].append(now)


login_limiter = DBRateLimiter(max_requests=5, window_seconds=60, action="login")
register_limiter = DBRateLimiter(max_requests=3, window_seconds=300, action="register")


# ─── API Keys ───


def generate_api_key() -> tuple[str, str, str]:
    prefix = "dag_" + secrets.token_hex(4)
    raw = prefix + "_" + secrets.token_hex(32)
    key_hash = hashlib.sha256(raw.encode()).hexdigest()
    return raw, key_hash, prefix


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def resolve_api_key(raw_key: str, db: Session) -> User | None:
    key_hash = hash_api_key(raw_key)
    api_key = db.query(ApiKeyModel).filter(
        ApiKeyModel.key_hash == key_hash, ApiKeyModel.is_active == True
    ).first()
    if not api_key:
        return None
    api_key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return db.query(User).filter(User.id == api_key.user_id, User.is_active == True).first()


# ─── Security Headers Middleware ───


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Cache-Control"] = "no-store"
        return response

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text

from backend.models.base import Base


class TokenBlacklist(Base):
    __tablename__ = "token_blacklist"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jti = Column(String(128), unique=True, nullable=False, index=True)
    token_type = Column(String(16), nullable=False)
    user_id = Column(Integer, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class LoginAudit(Base):
    __tablename__ = "login_audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=True)
    action = Column(String(32), nullable=False)
    ip_address = Column(String(45), nullable=True)
    device_fingerprint = Column(String(256), nullable=True)
    user_agent = Column(Text, nullable=True)
    success = Column(Boolean, default=True)
    detail = Column(String(255), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    key_prefix = Column(String(8), nullable=False)
    key_hash = Column(String(128), nullable=False)
    name = Column(String(128), nullable=False)
    scopes = Column(String(255), default="read")
    is_active = Column(Boolean, default=True)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

from datetime import datetime

from pydantic import BaseModel


class RegisterRequest(BaseModel):
    email: str
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuditLogResponse(BaseModel):
    id: int
    action: str
    ip_address: str | None = None
    device_fingerprint: str | None = None
    user_agent: str | None = None
    success: bool = True
    detail: str | None = None
    timestamp: datetime | None = None

    class Config:
        from_attributes = True


class ApiKeyCreateRequest(BaseModel):
    name: str
    scopes: str = "read"


class ApiKeyCreateResponse(BaseModel):
    api_key: str
    name: str
    prefix: str


class ApiKeyListResponse(BaseModel):
    id: int
    prefix: str
    name: str
    scopes: str
    is_active: bool
    last_used_at: datetime | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True

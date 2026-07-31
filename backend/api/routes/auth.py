from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from backend.api.dependencies.database import get_db
from backend.api.schemas.auth import (
    RegisterRequest, LoginRequest, RefreshRequest, TokenResponse,
    AuditLogResponse, ApiKeyCreateResponse, ApiKeyListResponse, ApiKeyCreateRequest,
)
from backend.models.user import User
from backend.models.token import LoginAudit, ApiKey as ApiKeyModel
from backend.api.dependencies.auth import get_current_user
from backend.services.oauth_service import (
    github_authorize_url,
    google_authorize_url,
    github_callback,
    google_callback,
)
from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    validate_password,
    login_limiter,
    register_limiter,
    blacklist_token,
    _is_token_blacklisted,
    record_login_audit,
    verify_token_fingerprint,
    generate_api_key,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_info(request: Request) -> tuple[str, str, str]:
    ip = request.client.host if request.client else "unknown"
    fp = request.headers.get("X-Device-Fingerprint", "")
    ua = request.headers.get("User-Agent", "")
    return ip, fp, ua


@router.post("/register", response_model=TokenResponse, status_code=201,
             responses={409: {"description": "Email or username already taken"},
                        422: {"description": "Password does not meet requirements"}})
def register(req: RegisterRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    ip, fp, ua = _client_info(request)
    register_limiter.check(ip, db)

    password_err = validate_password(req.password)
    if password_err:
        raise HTTPException(status_code=422, detail=password_err)

    if db.query(User).filter((User.email == req.email) | (User.username == req.username)).first():
        raise HTTPException(status_code=409, detail="Email or username already taken")

    user = User(
        email=req.email,
        username=req.username,
        hashed_password=hash_password(req.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_login_audit(db, user.id, "register", ip, fp, ua, True)

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}, fp),
        refresh_token=create_refresh_token({"sub": str(user.id)}, fp),
    )


@router.post("/login", response_model=TokenResponse,
             responses={401: {"description": "Invalid credentials"}})
def login(req: LoginRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    ip, fp, ua = _client_info(request)
    login_limiter.check(ip, db)

    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.hashed_password):
        record_login_audit(db, None, "login", ip, fp, ua, False, "Invalid credentials")
        raise HTTPException(status_code=401, detail="Invalid credentials")

    record_login_audit(db, user.id, "login", ip, fp, ua, True)

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}, fp),
        refresh_token=create_refresh_token({"sub": str(user.id)}, fp),
    )


@router.post("/refresh", response_model=TokenResponse,
             responses={401: {"description": "Invalid refresh token or user not found/inactive"}})
def refresh(req: RefreshRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    ip, fp, ua = _client_info(request)
    login_limiter.check(ip, db)

    payload = decode_token(req.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    jti = payload.get("jti")
    if jti and _is_token_blacklisted(jti, db):
            raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    if not verify_token_fingerprint(payload, fp):
        record_login_audit(db, None, "refresh", ip, fp, ua, False, "Fingerprint mismatch")
        raise HTTPException(status_code=401, detail="Device fingerprint mismatch")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    if jti:
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc) if "exp" in payload else datetime.now(timezone.utc)
        blacklist_token(jti, "refresh", user.id, exp, db)
        db.commit()

    record_login_audit(db, user.id, "refresh", ip, fp, ua, True)

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}, fp),
        refresh_token=create_refresh_token({"sub": str(user.id)}, fp),
    )


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    ip, fp, ua = _client_info(request)
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "", 1) if auth.startswith("Bearer ") else ""
    if token:
        payload = decode_token(token)
        jti = payload.get("jti")
        if jti:
            exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc) if "exp" in payload else datetime.now(timezone.utc)
            blacklist_token(jti, "access", user.id, exp, db)
            db.commit()
    record_login_audit(db, user.id, "logout", ip, fp, ua, True)


@router.get("/audit", response_model=list[AuditLogResponse])
def get_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    limit: int = 20,
):
    logs = db.query(LoginAudit).filter(
        LoginAudit.user_id == user.id
    ).order_by(LoginAudit.timestamp.desc()).limit(limit).all()
    return logs


@router.post("/api-keys", response_model=ApiKeyCreateResponse)
def create_api_key(
    req: ApiKeyCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    raw_key, key_hash, prefix = generate_api_key()
    api_key = ApiKeyModel(
        user_id=user.id,
        key_prefix=prefix,
        key_hash=key_hash,
        name=req.name,
        scopes=req.scopes or "read",
    )
    db.add(api_key)
    db.commit()
    return ApiKeyCreateResponse(api_key=raw_key, name=req.name, prefix=prefix)


@router.get("/api-keys", response_model=list[ApiKeyListResponse])
def list_api_keys(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    keys = db.query(ApiKeyModel).filter(
        ApiKeyModel.user_id == user.id
    ).order_by(ApiKeyModel.created_at.desc()).all()
    return [
        ApiKeyListResponse(id=k.id, prefix=k.key_prefix, name=k.name,
                           scopes=k.scopes, is_active=k.is_active,
                           last_used_at=k.last_used_at, created_at=k.created_at)
        for k in keys
    ]


@router.delete("/api-keys/{key_id}", status_code=204)
def revoke_api_key(
    key_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    api_key = db.query(ApiKeyModel).filter(
        ApiKeyModel.id == key_id, ApiKeyModel.user_id == user.id
    ).first()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")
    api_key.is_active = False
    db.commit()


# ─── OAuth ───


@router.get("/oauth/{provider}")
async def oauth_authorize(provider: str):
    if provider == "github":
        return RedirectResponse(github_authorize_url())
    if provider == "google":
        return RedirectResponse(google_authorize_url())
    raise HTTPException(status_code=400, detail=f"Unsupported OAuth provider: {provider}")


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    db: Annotated[Session, Depends(get_db)],
    code: str = Query(...),
    state: str = Query(...),
):
    if provider == "github":
        user = await github_callback(code, state, db)
    elif provider == "google":
        user = await google_callback(code, state, db)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported OAuth provider: {provider}")

    if not user:
        raise HTTPException(status_code=401, detail="OAuth authentication failed")

    access_token = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)

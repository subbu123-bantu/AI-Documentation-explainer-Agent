from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.api.dependencies.database import get_db
from backend.api.schemas.auth import RegisterRequest, LoginRequest, RefreshRequest, TokenResponse
from backend.models.user import User
from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    validate_password,
    login_limiter,
    register_limiter,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201, responses={409: {"description": "Email or username already taken"}, 422: {"description": "Password does not meet requirements"}})
def register(req: RegisterRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    register_limiter.check(request.client.host if request.client else "unknown")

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

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}),
        refresh_token=create_refresh_token({"sub": str(user.id)}),
    )


@router.post("/login", response_model=TokenResponse, responses={401: {"description": "Invalid credentials"}})
def login(req: LoginRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    login_limiter.check(request.client.host if request.client else "unknown")

    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}),
        refresh_token=create_refresh_token({"sub": str(user.id)}),
    )


@router.post("/refresh", response_model=TokenResponse, responses={401: {"description": "Invalid refresh token or user not found/inactive"}})
def refresh(req: RefreshRequest, request: Request, db: Annotated[Session, Depends(get_db)]):
    login_limiter.check(request.client.host if request.client else "unknown")

    payload = decode_token(req.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}),
        refresh_token=create_refresh_token({"sub": str(user.id)}),
    )

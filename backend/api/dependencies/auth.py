from fastapi import Header, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies.database import get_db, SessionLocal
from backend.models.user import User
from backend.core.security import (
    extract_bearer_token,
    get_user_from_token as resolve_token_user,
    resolve_api_key,
)


def get_current_user(
    authorization: str | None = Header(None),
    x_api_key: str | None = Header(None, alias="X-Api-Key"),
    db: Session = Depends(get_db),
) -> User:
    if x_api_key:
        user = resolve_api_key(x_api_key, db)
        if user:
            return user
    token = extract_bearer_token(authorization)
    return resolve_token_user(token, db)


def get_user_from_token_string(token: str, db: Session) -> User:
    return resolve_token_user(token, db)


def get_optional_user(
    authorization: str | None = Header(None),
    db: Session = Depends(get_db),
) -> User | None:
    try:
        token = extract_bearer_token(authorization)
    except Exception:
        return None
    return resolve_token_user(token, db)


def resolve_user_from_token(token: str | None):
    if not token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    db = SessionLocal()
    try:
        return get_user_from_token_string(token, db)
    finally:
        db.close()

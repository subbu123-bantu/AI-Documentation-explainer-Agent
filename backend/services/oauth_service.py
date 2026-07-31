import logging
import os
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.core.security import hash_password

logger = logging.getLogger(__name__)

GITHUB_CLIENT_ID = os.getenv("GITHUB_OAUTH_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_OAUTH_CLIENT_SECRET", "")
GITHUB_REDIRECT_URI = os.getenv("GITHUB_OAUTH_REDIRECT_URI", "http://localhost:5173/auth/oauth/github/callback")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "http://localhost:5173/auth/oauth/google/callback")

OAUTH_STATES: dict[str, str] = {}


def _generate_state() -> str:
    state = uuid4().hex
    OAUTH_STATES[state] = "pending"
    return state


def _consume_state(state: str) -> bool:
    return OAUTH_STATES.pop(state, None) is not None


def github_authorize_url() -> str:
    params = {
        "client_id": GITHUB_CLIENT_ID,
        "redirect_uri": GITHUB_REDIRECT_URI,
        "scope": "read:user",
        "state": _generate_state(),
    }
    return f"https://github.com/login/oauth/authorize?{urlencode(params)}"


def google_authorize_url() -> str:
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": _generate_state(),
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


async def github_callback(code: str, state: str, db: Session) -> User | None:
    if not _consume_state(state):
        return None

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": GITHUB_CLIENT_ID,
                "client_secret": GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": GITHUB_REDIRECT_URI,
            },
            headers={"Accept": "application/json"},
        )
        token_data = resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            return None

        user_resp = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code != 200:
            return None
        gh_user = user_resp.json()
        gh_id = str(gh_user.get("id"))

    user = db.query(User).filter(User.oauth_github_id == gh_id).first()
    if user:
        user.oauth_github_token = access_token
        db.commit()
        return user

    email = gh_user.get("email") or f"github_{gh_id}@placeholder.local"
    username = gh_user.get("login", f"gh_{gh_id[:12]}")
    if db.query(User).filter(User.username == username).first():
        username = f"{username}_{gh_id[:6]}"

    user = User(
        email=email,
        username=username,
        hashed_password=hash_password(uuid4().hex),
        oauth_github_id=gh_id,
        oauth_github_token=access_token,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


async def google_callback(code: str, state: str, db: Session) -> User | None:
    if not _consume_state(state):
        return None

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "code": code,
                "redirect_uri": GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        token_data = resp.json()
        id_token = token_data.get("id_token")
        access_token = token_data.get("access_token")
        if not id_token:
            return None

        user_resp = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code != 200:
            return None
        google_user = user_resp.json()
        google_id = str(google_user.get("id"))

    user = db.query(User).filter(User.oauth_google_id == google_id).first()
    if user:
        user.oauth_google_token = access_token
        db.commit()
        return user

    email = google_user.get("email", f"google_{google_id}@placeholder.local")
    username = google_user.get("name", f"google_{google_id[:12]}")
    if db.query(User).filter(User.username == username).first():
        username = f"{username}_{google_id[:6]}"

    user = User(
        email=email,
        username=username,
        hashed_password=hash_password(uuid4().hex),
        oauth_google_id=google_id,
        oauth_google_token=access_token,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, Boolean

from backend.models.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(128), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    oauth_github_id = Column(String(128), nullable=True, unique=True)
    oauth_google_id = Column(String(128), nullable=True, unique=True)
    oauth_github_token = Column(String(512), nullable=True)
    oauth_google_token = Column(String(512), nullable=True)

from datetime import datetime, timezone
import uuid

from sqlalchemy import Column, String, Integer, DateTime, Text, ForeignKey, JSON

from backend.models.base import Base


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String(12), primary_key=True, default=_new_id)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(32), nullable=False)
    url = Column(Text, nullable=True)
    gh_token = Column(String(255), nullable=True)
    store = Column(String(128), nullable=True)
    version = Column(String(64), nullable=True)
    status = Column(String(16), nullable=False, default="pending", index=True)
    progress = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    completed = Column(Integer, nullable=False, default=0)
    error = Column(Text, nullable=True)
    result = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime

from backend.models.base import Base


class EmbeddingModelConfig(Base):
    __tablename__ = "embedding_models"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_key = Column(String(64), unique=True, nullable=False, index=True)
    model_name = Column(String(256), nullable=False)
    dimension = Column(Integer, nullable=False)
    provider = Column(String(32), nullable=False, default="huggingface")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

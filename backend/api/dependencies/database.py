from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import backend.models.document
import backend.models.embedding_config
import backend.models.job
import backend.models.token
import backend.models.user
from backend.core.config import DATABASE_URL
from backend.models.base import Base

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
    from backend.utils.migration import run_migrations
    run_migrations()

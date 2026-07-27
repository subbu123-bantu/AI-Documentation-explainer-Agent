import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import backend.database.models.document
import backend.database.models.user
from backend.database.base import Base

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/docagent")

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
    from backend.database.migration import run_migrations
    run_migrations()

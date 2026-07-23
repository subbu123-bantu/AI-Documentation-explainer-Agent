import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/docagent")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
Base = declarative_base()

import backend.models.documents
import backend.models.user


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate_documents()


def _migrate_documents():
    from sqlalchemy import inspect, text
    from sqlalchemy.exc import ProgrammingError
    inspector = inspect(engine)
    columns = [c["name"] for c in inspector.get_columns("documents")]
    if "user_id" not in columns:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE documents ADD COLUMN user_id INTEGER REFERENCES users(id)"))
            conn.execute(text("CREATE INDEX ix_documents_user_id ON documents (user_id)"))
            conn.commit()
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE documents DROP CONSTRAINT documents_url_key"))
            conn.commit()
        except ProgrammingError:
            conn.rollback()

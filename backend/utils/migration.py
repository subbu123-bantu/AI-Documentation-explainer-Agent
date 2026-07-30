from sqlalchemy import inspect, text
from sqlalchemy.exc import ProgrammingError
from backend.api.dependencies.database import engine


def run_migrations():
    _migrate_documents()


def _migrate_documents():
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

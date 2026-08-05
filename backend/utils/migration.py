from sqlalchemy import inspect, text
from sqlalchemy.exc import ProgrammingError
from backend.api.dependencies.database import engine


def run_migrations():
    _migrate_documents()
    _migrate_users()


def _migrate_users():
    inspector = inspect(engine)
    existing = {c["name"] for c in inspector.get_columns("users")}
    oauth_columns = {
        "oauth_github_id": "VARCHAR(128)",
        "oauth_google_id": "VARCHAR(128)",
        "oauth_github_token": "VARCHAR(512)",
        "oauth_google_token": "VARCHAR(512)",
    }
    for name, dtype in oauth_columns.items():
        if name in existing:
            continue
        with engine.connect() as conn:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {dtype}"))
            conn.execute(text(f"CREATE UNIQUE INDEX ix_users_{name} ON users ({name})"))
            conn.commit()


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

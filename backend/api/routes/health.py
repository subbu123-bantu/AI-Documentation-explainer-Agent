import logging

from fastapi import APIRouter
from qdrant_client import QdrantClient
from sqlalchemy import create_engine, text

from backend.core.config import DATABASE_URL, QDRANT_HOST, QDRANT_PORT

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
def liveness():
    return {"status": "alive"}


@router.get("/ready")
def readiness():
    deps = {"database": False, "qdrant": False}

    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        deps["database"] = True
    except Exception as e:
        logger.warning("Database health check failed: %s", e)

    try:
        client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        client.get_collections()
        deps["qdrant"] = True
    except Exception as e:
        logger.warning("Qdrant health check failed: %s", e)

    all_ok = all(deps.values())
    return {"status": "ready" if all_ok else "unhealthy", "dependencies": deps}


@router.get("/healthz")
def healthz():
    live = {"status": "alive"}
    ready = readiness()
    return {"liveness": live, "readiness": ready}

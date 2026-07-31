import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api.routes.crawl import router as crawl_router
from backend.api.routes.ask import router as ask_router
from backend.api.routes.auth import router as auth_router
from backend.api.routes.health import router as health_router
from backend.api.dependencies.database import init_db
from backend.core.security import SecurityHeadersMiddleware
from backend.core.logging_middleware import RequestLogMiddleware, setup_logging
from backend.core.observability import setup_prometheus, setup_opentelemetry
from backend.core.redis import close as close_redis
from backend.workers.worker import get_worker

setup_logging()
logger = logging.getLogger(__name__)

if os.getenv("LANGSMITH_API_KEY"):
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
    os.environ.setdefault("LANGSMITH_PROJECT", "doc-agent")
    logger.info(
        "LangSmith tracing enabled — project=%s endpoint=%s",
        os.environ["LANGSMITH_PROJECT"],
        os.environ["LANGSMITH_ENDPOINT"],
    )
else:
    logger.info("LangSmith API key not set — tracing disabled")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    logger.info("Database tables created")
    worker = get_worker()
    await worker.start()
    yield
    await worker.stop()
    await close_redis()


app = FastAPI(title="Documentation AI", lifespan=lifespan)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLogMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("CORS_ORIGIN", "http://localhost:5173")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

setup_opentelemetry(app)
metrics_router = setup_prometheus(app)

app.include_router(health_router)
app.include_router(metrics_router)
app.include_router(crawl_router)
app.include_router(ask_router)
app.include_router(auth_router)


@app.get("/")
def home():
    return {
        "message": "Documentation AI is running"
    }


FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
else:
    logger.warning("Frontend dist not found at %s — SPA routes will not be served", FRONTEND_DIR)

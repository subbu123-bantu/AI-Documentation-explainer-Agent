import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.crawl import router as crawl_router
from backend.api.ask import router as ask_router
from backend.api.auth import router as auth_router
from backend.database.session import init_db
from backend.auth.security import SecurityHeadersMiddleware

logger = logging.getLogger(__name__)

# LangSmith Tracing — configure before any LangChain components are imported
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
    yield


app = FastAPI(title="Documentation AI", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.add_middleware(SecurityHeadersMiddleware)

app.include_router(crawl_router)
app.include_router(ask_router)
app.include_router(auth_router)


@app.get("/")
def home():
    return {
        "message": "Documentation AI is running"
    }

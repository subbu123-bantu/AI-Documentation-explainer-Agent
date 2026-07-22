import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.crawl import router as crawl_router
from backend.api.ask import router as ask_router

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

app = FastAPI(title="Documentation AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(crawl_router)
app.include_router(ask_router)


@app.get("/")
def home():
    return {
        "message": "Documentation AI is running"
    }

import os

from fastapi import APIRouter
from langsmith import traceable
from pydantic import BaseModel

from backend.services.search_service import search
from backend.services.llm_service import ask

router = APIRouter()

_IS_TRACING = bool(os.getenv("LANGSMITH_API_KEY"))


class Message(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[Message] = []


@router.post("/search")
def search_endpoint(req: QueryRequest):
    return search(req.query)


NO_ANSWER = "I couldn't find any relevant information in the indexed documentation to answer your question."


@router.post("/ask")
@traceable(run_type="chain", name="ask_endpoint")
async def ask_endpoint(req: QueryRequest):
    results = search(req.query)
    if not results:
        return {"answer": NO_ANSWER, "sources": []}

    answer = await ask(req.query, results, history=[m.model_dump() for m in req.history])

    sources = [
        {
            "number": i + 1,
            "title": r["title"],
            "url": r["url"],
            "section": r["section"],
            "source": r["source"],
        }
        for i, r in enumerate(results)
    ]

    if answer == NO_ANSWER:
        return {"answer": answer, "sources": []}

    return {"answer": answer, "sources": sources}

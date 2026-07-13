from fastapi import APIRouter
from pydantic import BaseModel

from backend.services.search_service import search
from backend.services.llm_service import ask

router = APIRouter()


class Message(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[Message] = []


@router.post("/search")
def search_endpoint(req: QueryRequest):
    return search(req.query)


@router.post("/ask")
def ask_endpoint(req: QueryRequest):
    results = search(req.query)
    if not results:
        return {
            "answer": "I couldn't find any relevant information in the indexed documentation to answer your question.",
            "sources": [],
        }
    answer = ask(req.query, results, history=[m.model_dump() for m in req.history])
    sources = [
        {
            "title": r["title"],
            "url": r["url"],
            "section": r["section"],
            "content": r["content"],
            "source": r["source"],
        }
        for r in results
    ]
    return {"answer": answer, "sources": sources}

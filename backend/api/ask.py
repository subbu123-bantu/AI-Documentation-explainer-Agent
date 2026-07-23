from fastapi import APIRouter
from langsmith import traceable
from pydantic import BaseModel

from backend.services.search_service import search, format_sources, NO_ANSWER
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
@traceable(run_type="chain", name="ask_endpoint")
async def ask_endpoint(req: QueryRequest):
    results = search(req.query)
    if not results:
        return {"answer": NO_ANSWER, "sources": []}

    answer = await ask(req.query, results, history=[m.model_dump() for m in req.history])

    sources = format_sources(results)

    if answer == NO_ANSWER:
        return {"answer": answer, "sources": []}

    return {"answer": answer, "sources": sources}

from fastapi import APIRouter, Depends
from langsmith import traceable
from pydantic import BaseModel

from backend.services.search_service import search, format_sources, NO_ANSWER
from backend.services.llm_service import ask
from backend.api.auth import get_current_user

router = APIRouter()


class Message(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[Message] = []


@router.post("/search")
def search_endpoint(req: QueryRequest, user=Depends(get_current_user)):
    return search(req.query, user.id)


@router.post("/ask")
@traceable(run_type="chain", name="ask_endpoint")
async def ask_endpoint(req: QueryRequest, user=Depends(get_current_user)):
    results = search(req.query, user.id)
    if not results:
        return {"answer": NO_ANSWER, "sources": []}

    answer = await ask(req.query, results, history=[m.model_dump() for m in req.history])

    sources = format_sources(results)

    if answer == NO_ANSWER:
        return {"answer": answer, "sources": []}

    return {"answer": answer, "sources": sources}

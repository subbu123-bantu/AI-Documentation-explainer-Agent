from typing import Annotated

from fastapi import APIRouter, Depends
from langsmith import traceable

from backend.api.schemas.ask import QueryRequest, SearchRequest
from backend.models.user import User
from backend.services.retrieval_service import search, format_sources, NO_ANSWER
from backend.services.chat_service import ask
from backend.api.dependencies.auth import get_current_user

router = APIRouter()


@router.post("/ask")
@traceable(run_type="chain", name="ask_endpoint")
async def ask_endpoint(req: QueryRequest, user: Annotated[User, Depends(get_current_user)]):
    results = search(req.query, user.id, store=req.store, version=req.version)

    answer = await ask(req.query, results, history=[m.model_dump() for m in req.history])

    if answer == NO_ANSWER:
        return {"answer": answer, "sources": []}

    return {"answer": answer, "sources": format_sources(results)}


@router.post("/search")
@traceable(run_type="chain", name="search_endpoint")
def search_endpoint(req: SearchRequest, user: Annotated[User, Depends(get_current_user)]):
    results = search(req.query, user.id, store=req.store, version=req.version)
    sources = format_sources(results) if results else []
    return {"results": sources}

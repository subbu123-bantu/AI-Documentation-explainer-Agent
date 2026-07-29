from typing import Annotated

from fastapi import APIRouter, Depends
from langsmith import traceable

from backend.database.models.schemas import QueryRequest, SearchRequest
from backend.database.models.user import User
from backend.services.search_service import search, format_sources, NO_ANSWER
from backend.services.llm_service import ask
from backend.auth.deps import get_current_user

router = APIRouter()


@router.post("/ask")
@traceable(run_type="chain", name="ask_endpoint")
async def ask_endpoint(req: QueryRequest, user: Annotated[User, Depends(get_current_user)]):
    results = search(req.query, user.id)
    if not results:
        return {"answer": NO_ANSWER, "sources": []}

    answer = await ask(req.query, results, history=[m.model_dump() for m in req.history])

    sources = format_sources(results)

    if answer == NO_ANSWER:
        return {"answer": answer, "sources": []}

    return {"answer": answer, "sources": sources}


@router.post("/search")
@traceable(run_type="chain", name="search_endpoint")
def search_endpoint(req: SearchRequest, user: Annotated[User, Depends(get_current_user)]):
    results = search(req.query, user.id)
    sources = format_sources(results) if results else []
    return {"results": sources}

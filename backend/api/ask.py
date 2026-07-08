from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.search_service import search
from backend.services.llm_service import ask

router = APIRouter()


class QueryRequest(BaseModel):
    query: str


@router.post("/search")
def search_endpoint(req: QueryRequest):
    return search(req.query)


@router.post("/ask")
def ask_endpoint(req: QueryRequest):
    results = search(req.query, limit=5)
    if not results:
        raise HTTPException(status_code=404, detail="No relevant documents found")
    answer = ask(req.query, results)
    return {"answer": answer, "sources": results}

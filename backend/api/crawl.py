import json

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from langsmith import traceable

from backend.crawler.runner import crawl as run_crawl, _crawl_stream
from backend.database.session import get_db, SessionLocal
from backend.services.document_service import list_documents, get_document
from backend.services.github_service import crawl_github, crawl_github_stream
from backend.api.auth import get_current_user, get_user_from_token_string


def _resolve_user_from_token(token: str | None):
    if not token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    db = SessionLocal()
    try:
        return get_user_from_token_string(token, db)
    finally:
        db.close()

router = APIRouter()


class CrawlRequest(BaseModel):
    url: str


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None


@router.post("/crawl")
@traceable(run_type="chain", name="crawl_endpoint")
async def crawl(request: CrawlRequest, user=Depends(get_current_user)):
    try:
        return await run_crawl(request.url, user.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/stream")
async def crawl_stream(url: str = Query(...), token: str | None = Query(None)):
    current_user = _resolve_user_from_token(token)

    async def event_generator():
        async for event in _crawl_stream(url, user_id=current_user.id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/crawl/github")
@traceable(run_type="chain", name="crawl_github_endpoint")
async def crawl_github_endpoint(request: GitHubCrawlRequest, user=Depends(get_current_user)):
    try:
        return await crawl_github(request.url, request.token, user.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/github/stream")
async def crawl_github_stream_endpoint(url: str = Query(...), token: str | None = Query(None), gh_token: str | None = Query(None)):
    user = _resolve_user_from_token(token)

    async def event_generator():
        async for event in crawl_github_stream(url, gh_token, user.id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/documents")
@traceable(run_type="chain", name="list_documents_endpoint")
def list_documents_endpoint(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return list_documents(db, user.id)


@router.get("/documents/{doc_id}")
@traceable(run_type="chain", name="get_document_endpoint")
def get_document_endpoint(doc_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    doc = get_document(doc_id, db, user.id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

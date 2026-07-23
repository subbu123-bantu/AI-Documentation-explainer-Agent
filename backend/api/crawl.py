import json

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from langsmith import traceable

from backend.crawler.runner import crawl as run_crawl, _crawl_stream
from backend.database.session import get_db
from backend.services.document_service import list_documents, get_document
from backend.services.github_service import crawl_github

router = APIRouter()


class CrawlRequest(BaseModel):
    url: str


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None


@router.post("/crawl")
@traceable(run_type="chain", name="crawl_endpoint")
async def crawl(request: CrawlRequest):
    try:
        return await run_crawl(request.url)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/stream")
async def crawl_stream(url: str = Query(...)):
    async def event_generator():
        async for event in _crawl_stream(url):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/crawl/github")
@traceable(run_type="chain", name="crawl_github_endpoint")
async def crawl_github_endpoint(request: GitHubCrawlRequest):
    try:
        return await crawl_github(request.url, request.token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
@traceable(run_type="chain", name="list_documents_endpoint")
def list_documents_endpoint(db: Session = Depends(get_db)):
    return list_documents(db)


@router.get("/documents/{doc_id}")
@traceable(run_type="chain", name="get_document_endpoint")
def get_document_endpoint(doc_id: int, db: Session = Depends(get_db)):
    doc = get_document(doc_id, db)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

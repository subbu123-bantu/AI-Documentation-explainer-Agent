import json
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from langsmith import traceable

from backend.crawler.runner import crawl as run_crawl, _crawl_stream
from backend.crawler.pdf import crawl_pdf, crawl_pdf_bytes, pdf_stream
from backend.database.session import get_db
from backend.database.models.schemas import CrawlRequest, GitHubCrawlRequest
from backend.services.document_service import list_documents, get_document
from backend.services.github_service import crawl_github, crawl_github_stream
from backend.auth.deps import get_current_user, resolve_user_from_token

router = APIRouter()

GITHUB_DOMAINS = ("github.com", "raw.githubusercontent.com")


def _is_github_url(url: str) -> bool:
    return urlparse(url).hostname in GITHUB_DOMAINS


@router.post("/crawl")
@traceable(run_type="chain", name="crawl_endpoint")
async def crawl(request: CrawlRequest, user=Depends(get_current_user)):
    try:
        if _is_github_url(request.url):
            return await crawl_github(request.url, user_id=user.id)
        return await run_crawl(request.url, user.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/stream")
@traceable(run_type="chain", name="crawl_stream_endpoint")
async def crawl_stream(url: str = Query(...), token: str | None = Query(None)):
    current_user = resolve_user_from_token(token)

    async def event_generator():
        if _is_github_url(url):
            async for event in crawl_github_stream(url, user_id=current_user.id):
                yield f"data: {json.dumps(event)}\n\n"
        else:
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


@router.post("/crawl/pdf")
@traceable(run_type="chain", name="crawl_pdf_endpoint")
async def crawl_pdf_endpoint(request: CrawlRequest, user=Depends(get_current_user)):
    try:
        return await crawl_pdf(request.url, user.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/pdf/stream")
@traceable(run_type="chain", name="crawl_pdf_stream_endpoint")
async def crawl_pdf_stream_endpoint(url: str = Query(...), token: str | None = Query(None)):
    current_user = resolve_user_from_token(token)

    async def event_generator():
        async for event in pdf_stream(url, current_user.id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/crawl/pdf/upload")
@traceable(run_type="chain", name="crawl_pdf_upload_endpoint")
async def crawl_pdf_upload(file: UploadFile = File(...), user=Depends(get_current_user)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    try:
        data = await file.read()
        result = await crawl_pdf_bytes(file.filename, data, user.id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/github/stream")
@traceable(run_type="chain", name="crawl_github_stream_endpoint")
async def crawl_github_stream_endpoint(url: str = Query(...), token: str | None = Query(None), gh_token: str | None = Query(None)):
    user = resolve_user_from_token(token)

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

import json
import logging
from typing import Annotated, cast
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from langsmith import traceable

from backend.api.dependencies.database import get_db
from backend.api.schemas.crawl import CrawlRequest, GitHubCrawlRequest
from backend.api.schemas.job import (
    CrawlJobCreateResponse,
    CrawlJobResponse,
    CrawlJobListResponse,
)
from backend.models.user import User
from backend.repositories.document_repo import list_documents, get_document
from backend.repositories.job_repo import create_job, get_job, list_jobs as repo_list_jobs
from backend.services.crawl_service import pdf_stream, crawl_pdf_bytes
from backend.services.github_service import crawl_github_stream
from backend.api.dependencies.auth import get_current_user, resolve_user_from_token
from backend.core.config import MAX_UPLOAD_SIZE
from backend.workers.worker import get_worker

logger = logging.getLogger(__name__)

router = APIRouter()

GITHUB_DOMAINS = ("github.com", "raw.githubusercontent.com")
STREAM_MEDIA_TYPE = "text/event-stream"


def _is_github_url(url: str) -> bool:
    return urlparse(url).hostname in GITHUB_DOMAINS


@router.post("/crawl", responses={500: {"description": "Internal server error"}})
@traceable(run_type="chain", name="crawl_endpoint")
async def crawl(
    request: CrawlRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        uid: int = cast(int, user.id)
        if _is_github_url(request.url):
            job = create_job(db, uid, "github_crawl", url=request.url, gh_token=request.token if hasattr(request, "token") else None, store=request.store, version=request.version)
        else:
            job = create_job(db, uid, "web_crawl", url=request.url, store=request.store, version=request.version)
        get_worker().enqueue(job.id)
        return CrawlJobCreateResponse(id=job.id, status="pending", message="Crawl job created")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/stream")
@traceable(run_type="chain", name="crawl_stream_endpoint")
async def crawl_stream(
    url: Annotated[str, Query()],
    token: Annotated[str | None, Query()] = None,
    store: Annotated[str | None, Query()] = None,
    version: Annotated[str | None, Query()] = None,
):
    current_user = resolve_user_from_token(token)
    uid: int = cast(int, current_user.id)

    async def event_generator():
        try:
            if _is_github_url(url):
                async for event in crawl_github_stream(url, user_id=uid, store=store, version=version):
                    yield f"data: {json.dumps(event)}\n\n"
            else:
                from backend.services.crawl_service import _crawl_stream
                async for event in _crawl_stream(url, user_id=uid, store=store, version=version):
                    yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            logger.exception("Crawl stream failed for %s: %s", url, e)
            yield f"data: {json.dumps({'type': 'error', 'url': url, 'error': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'results': [], 'message': 'Crawl failed'})}\n\n"

    return StreamingResponse(event_generator(), media_type=STREAM_MEDIA_TYPE)


@router.post("/crawl/github", responses={500: {"description": "Internal server error"}})
@traceable(run_type="chain", name="crawl_github_endpoint")
async def crawl_github_endpoint(
    request: GitHubCrawlRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        uid: int = cast(int, user.id)
        job = create_job(db, uid, "github_crawl", url=request.url, gh_token=request.token, store=request.store, version=request.version)
        get_worker().enqueue(job.id)
        return CrawlJobCreateResponse(id=job.id, status="pending", message="GitHub crawl job created")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/crawl/pdf", responses={500: {"description": "Internal server error"}})
@traceable(run_type="chain", name="crawl_pdf_endpoint")
async def crawl_pdf_endpoint(
    request: CrawlRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        uid: int = cast(int, user.id)
        job = create_job(db, uid, "pdf_crawl", url=request.url, store=request.store, version=request.version)
        get_worker().enqueue(job.id)
        return CrawlJobCreateResponse(id=job.id, status="pending", message="PDF crawl job created")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/pdf/stream")
@traceable(run_type="chain", name="crawl_pdf_stream_endpoint")
async def crawl_pdf_stream_endpoint(
    url: Annotated[str, Query()],
    token: Annotated[str | None, Query()] = None,
    store: Annotated[str | None, Query()] = None,
    version: Annotated[str | None, Query()] = None,
):
    current_user = resolve_user_from_token(token)
    uid: int = cast(int, current_user.id)

    async def event_generator():
        try:
            async for event in pdf_stream(url, uid, store=store, version=version):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            logger.exception("PDF crawl stream failed for %s: %s", url, e)
            yield f"data: {json.dumps({'type': 'error', 'url': url, 'error': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'results': [], 'message': 'Crawl failed'})}\n\n"

    return StreamingResponse(event_generator(), media_type=STREAM_MEDIA_TYPE)


@router.post("/crawl/pdf/upload", responses={400: {"description": "Only PDF files are allowed"}, 413: {"description": "File exceeds the maximum allowed size"}, 500: {"description": "Internal server error"}})
@traceable(run_type="chain", name="crawl_pdf_upload_endpoint")
async def crawl_pdf_upload(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    file: Annotated[UploadFile, File()],
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large. Maximum allowed size is {MAX_UPLOAD_SIZE // (1024 * 1024)} MB",
        )

    try:
        data = b""
        while chunk := await file.read(1024 * 1024):
            data += chunk
            if len(data) > MAX_UPLOAD_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"File is too large. Maximum allowed size is {MAX_UPLOAD_SIZE // (1024 * 1024)} MB",
                )
        result = await crawl_pdf_bytes(file.filename, data, cast(int, user.id))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/crawl/github/stream")
@traceable(run_type="chain", name="crawl_github_stream_endpoint")
async def crawl_github_stream_endpoint(
    url: Annotated[str, Query()],
    token: Annotated[str | None, Query()] = None,
    gh_token: Annotated[str | None, Query()] = None,
    store: Annotated[str | None, Query()] = None,
    version: Annotated[str | None, Query()] = None,
):
    current_user = resolve_user_from_token(token)
    uid: int = cast(int, current_user.id)

    async def event_generator():
        try:
            async for event in crawl_github_stream(url, gh_token, uid, store=store, version=version):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            logger.exception("GitHub crawl stream failed for %s: %s", url, e)
            yield f"data: {json.dumps({'type': 'error', 'url': url, 'error': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'results': [], 'message': 'Crawl failed'})}\n\n"

    return StreamingResponse(event_generator(), media_type=STREAM_MEDIA_TYPE)


@router.get("/crawl/jobs", response_model=CrawlJobListResponse)
@traceable(run_type="chain", name="list_jobs_endpoint")
def list_jobs_endpoint(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    jobs = repo_list_jobs(db, cast(int, user.id), limit=limit, offset=offset)
    return CrawlJobListResponse(jobs=[CrawlJobResponse.model_validate(j) for j in jobs], total=len(jobs))


@router.get("/crawl/jobs/{job_id}", response_model=CrawlJobResponse, responses={404: {"description": "Job not found"}})
@traceable(run_type="chain", name="get_job_endpoint")
def get_job_endpoint(
    job_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    job = get_job(db, job_id, cast(int, user.id))
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return CrawlJobResponse.model_validate(job)


@router.get("/documents")
@traceable(run_type="chain", name="list_documents_endpoint")
def list_documents_endpoint(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    return list_documents(db, cast(int, user.id))


@router.get("/documents/{doc_id}", responses={404: {"description": "Document not found"}})
@traceable(run_type="chain", name="get_document_endpoint")
def get_document_endpoint(doc_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    doc = get_document(doc_id, db, cast(int, user.id))
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

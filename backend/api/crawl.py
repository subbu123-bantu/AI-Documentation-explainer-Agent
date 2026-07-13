from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.crawler.runner import crawl as run_crawl
from backend.crawler.github import GitHubCrawler
from backend.database.session import get_db
from backend.models.documents import Document

router = APIRouter()


class CrawlRequest(BaseModel):
    url: str
    use_playwright: bool = False


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None


@router.post("/crawl")
async def crawl(request: CrawlRequest):
    try:
        return await run_crawl(request.url, request.use_playwright)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/crawl/github")
async def crawl_github(request: GitHubCrawlRequest):
    try:
        crawler = GitHubCrawler(token=request.token)
        results = await crawler.crawl(request.url)
        return {
            "url": request.url,
            "files_processed": len(results),
            "results": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.id.desc()).all()
    return [
        {
            "id": d.id,
            "url": d.url,
            "title": d.title,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.get("/documents/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "url": doc.url,
        "title": doc.title,
        "raw_html": doc.raw_html,
        "cleaned_text": doc.cleaned_text,
        "created_at": doc.created_at,
    }

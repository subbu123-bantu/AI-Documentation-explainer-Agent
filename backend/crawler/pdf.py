import io
import logging

import httpx
from pypdf import PdfReader

from backend.services.embedding_service import process_document
from backend.services.storage_service import upload_file

logger = logging.getLogger(__name__)


async def download_and_extract_pdf(url: str) -> str:
    async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    return _extract_text_from_bytes(resp.content)


def _extract_text_from_bytes(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


async def crawl_pdf(url: str, user_id: int) -> dict:
    text = await download_and_extract_pdf(url)

    title = url.rstrip("/").split("/")[-1]
    if not title.endswith(".pdf"):
        title += ".pdf"

    result = process_document(
        url=url,
        title=title,
        raw_html="",
        cleaned_text=text,
        user_id=user_id,
    )

    return {"url": url, "title": title, "_processed": result}


async def crawl_pdf_bytes(filename: str, data: bytes, user_id: int) -> dict:
    text = _extract_text_from_bytes(data)

    filer_url = await upload_file(filename, data)

    title = filename

    result = process_document(
        url=filer_url,
        title=title,
        raw_html="",
        cleaned_text=text,
        user_id=user_id,
    )

    return {"url": filer_url, "title": title, "_processed": result}


async def pdf_stream(url: str, user_id: int):
    try:
        yield {"type": "discovering", "message": "Downloading PDF: " + url}
        result = await crawl_pdf(url, user_id)
        processed = result["_processed"]
        yield {
            "type": "processed",
            "url": result["url"],
            "title": result["title"],
            "document_id": processed.get("document_id"),
            "chunks": processed.get("chunks"),
            "index": 1,
            "total": 1,
        }
        yield {"type": "done", "results": [result], "message": "PDF indexed: " + result["title"]}
    except Exception as e:
        yield {"type": "error", "url": url, "error": str(e)}
        yield {"type": "done", "results": [], "message": "PDF crawl failed"}

import asyncio
import os

from backend.api.dependencies.database import SessionLocal
from backend.models.document import Document
from backend.repositories.chunk_repo import upsert_chunks, delete_chunks
from backend.services.chunking_service import chunk_sections
from backend.utils.embeddings import cached_embed_documents


def process_document(
    url: str,
    title: str | None,
    raw_html: str,
    cleaned_text: str,
    user_id: int,
    repo: str = "",
    branch: str = "",
    commit: str = "",
    file_path: str = "",
    store: str | None = None,
    version: str | None = None,
) -> dict:
    cleaned = cleaned_text

    db = SessionLocal()
    try:
        doc = db.query(Document).filter_by(url=url, user_id=user_id).first()
        if not doc:
            doc = Document(url=url, title=title, raw_html=raw_html, cleaned_text=cleaned, user_id=user_id)
            db.add(doc)
            db.flush()
        else:
            doc.title = title
            doc.raw_html = raw_html
            doc.cleaned_text = cleaned

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    delete_chunks(url, user_id)
    chunks = chunk_sections(cleaned)
    if chunks:
        contents = [c["content"] for c in chunks]
        vectors = cached_embed_documents(contents)
        model_key = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        upsert_chunks(
            url, title, chunks, vectors, user_id,
            embedding_model=model_key,
            repo=repo, branch=branch, commit=commit, file_path=file_path,
            store=store, version=version,
        )

    return {"document_id": doc.id if doc else None, "chunks": len(chunks)}


async def process_crawl_result(url: str, title: str, markdown: str, user_id: int, store: str | None = None, version: str | None = None) -> dict:
    loop = asyncio.get_running_loop()

    def _sync_process():
        return process_document(
            url=url,
            title=title,
            raw_html=markdown,
            cleaned_text=markdown,
            user_id=user_id,
            store=store,
            version=version,
        )

    return await loop.run_in_executor(None, _sync_process)

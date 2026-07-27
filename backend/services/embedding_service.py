import asyncio

from backend.embedding.embedding import get_embeddings
from backend.database.session import SessionLocal
from backend.database.models.document import Document
from backend.services.chunking_service import chunk_sections
from backend.services.qdrant_service import upsert_chunks, delete_chunks


def process_document(url: str, title: str | None, raw_html: str, cleaned_text: str, user_id: int) -> dict:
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
        vectors = get_embeddings().embed_documents(contents)
        upsert_chunks(url, title, chunks, vectors, user_id)

    return {"document_id": doc.id if doc else None, "chunks": len(chunks)}


async def process_crawl_result(url: str, title: str, markdown: str, user_id: int) -> dict:
    loop = asyncio.get_running_loop()

    def _sync_process():
        return process_document(
            url=url,
            title=title,
            raw_html=markdown,
            cleaned_text=markdown,
            user_id=user_id,
        )

    return await loop.run_in_executor(None, _sync_process)

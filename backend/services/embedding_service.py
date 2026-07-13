from backend.embedding.embedding import get_embeddings
from backend.database.session import SessionLocal, init_db
from backend.models.documents import Document
from backend.parser.html_parser import extract_text
from backend.services.chunking_service import chunk_sections
from backend.services.qdrant_service import upsert_chunks, delete_chunks


def process_document(url: str, title: str | None, raw_html: str, cleaned_text: str | None = None) -> dict:
    cleaned = cleaned_text if cleaned_text is not None else extract_text(raw_html)

    db = SessionLocal()
    try:
        doc = db.query(Document).filter_by(url=url).first()
        if not doc:
            doc = Document(url=url, title=title, raw_html=raw_html, cleaned_text=cleaned)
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

    delete_chunks(url)
    chunks = chunk_sections(cleaned)
    contents = [c["content"] for c in chunks]
    vectors = get_embeddings().embed_documents(contents)
    upsert_chunks(url, title, chunks, vectors)

    return {"document_id": doc.id if doc else None, "chunks": len(chunks)}


init_db()

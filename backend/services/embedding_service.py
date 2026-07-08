from backend.embedding.embedding import embeddings
from backend.database.session import SessionLocal, init_db
from backend.models.documents import Document
from backend.models.chunk import Chunk
from backend.parser.html_parser import extract_text
from backend.services.chunking_service import chunk_text


def process_document(url: str, title: str | None, raw_html: str) -> dict:
    cleaned = extract_text(raw_html)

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

        db.query(Chunk).filter_by(document_id=doc.id).delete()

        chunks = chunk_text(cleaned)
        vectors = embeddings.embed_documents(chunks)

        for i, (content, vec) in enumerate(zip(chunks, vectors)):
            db.add(Chunk(
                document_id=doc.id,
                chunk_index=i,
                content=content,
                embedding=vec,
            ))

        db.commit()
        return {"document_id": doc.id, "chunks": len(chunks)}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


init_db()

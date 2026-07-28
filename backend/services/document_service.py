from sqlalchemy.orm import Session
from backend.database.models.document import Document


def list_documents(db: Session, user_id: int) -> list[dict]:
    docs = (
        db.query(Document)
        .filter(Document.user_id == user_id)
        .order_by(Document.id.desc())
        .all()
    )
    seen_urls: set[str] = set()
    result: list[dict] = []
    for d in docs:
        if d.url in seen_urls:
            continue
        seen_urls.add(d.url)
        result.append({
            "id": d.id,
            "url": d.url,
            "title": d.title,
            "created_at": d.created_at,
        })
    return result


def get_document(doc_id: int, db: Session, user_id: int) -> dict | None:
    doc = (
        db.query(Document)
        .filter(Document.id == doc_id, Document.user_id == user_id)
        .first()
    )
    if not doc:
        return None
    return {
        "id": doc.id,
        "url": doc.url,
        "title": doc.title,
        "raw_html": doc.raw_html,
        "cleaned_text": doc.cleaned_text,
        "created_at": doc.created_at,
    }

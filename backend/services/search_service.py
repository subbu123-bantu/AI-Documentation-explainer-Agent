from sqlalchemy import text

from backend.database.session import SessionLocal
from backend.models.documents import Document
from backend.models.chunk import Chunk
from backend.embedding.embedding import embeddings


def search(query: str, limit: int = 10) -> list[dict]:
    query_vec = embeddings.embed_query(query)
    vec_str = str(query_vec)

    db = SessionLocal()
    try:
        rows = db.execute(
            text(f"""
                SELECT c.id, c.content, c.document_id, d.url, d.title,
                       1 - (c.embedding <=> CAST(:vec AS vector)) AS score
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.embedding IS NOT NULL
                ORDER BY c.embedding <=> CAST(:vec AS vector)
                LIMIT :limit
            """),
            {"vec": vec_str, "limit": limit},
        ).fetchall()

        return [
            {
                "chunk_id": r.id,
                "content": r.content,
                "document_id": r.document_id,
                "url": r.url,
                "title": r.title,
                "score": round(float(r.score), 4),
            }
            for r in rows
        ]
    finally:
        db.close()

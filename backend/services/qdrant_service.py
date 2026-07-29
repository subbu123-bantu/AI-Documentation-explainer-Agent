import os
import hashlib
import time
from urllib.parse import urlparse

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams

QDRANT_HOST = os.getenv("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION_NAME = "doc_chunks"
VECTOR_SIZE = 384

_client = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    return _client


def ensure_collection():
    client = get_client()
    for attempt in range(10):
        try:
            collections = client.get_collections().collections
            names = [c.name for c in collections]
            if COLLECTION_NAME not in names:
                client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
                )
            return
        except Exception:
            if attempt == 9:
                raise
            time.sleep(2 ** attempt)


def _point_id(url: str, chunk_index: int) -> int:
    return int(hashlib.sha256(f"{url}:{chunk_index}".encode()).hexdigest(), 16) % (2**63)


def _extract_source(url: str) -> str:
    domain = urlparse(url).netloc
    parts = domain.split(".")
    if len(parts) >= 2:
        name = parts[-2]
        if name in ("readthedocs", "github", "gitbook"):
            return parts[-3] if len(parts) >= 3 else name
        return name.replace("-", " ").title()
    return domain


def upsert_chunks(
    url: str,
    title: str | None,
    chunks: list[dict],
    vectors: list[list[float]],
    user_id: int,
):
    if not chunks or not vectors:
        return
    ensure_collection()
    client = get_client()
    source = _extract_source(url)
    points = []
    for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
        points.append(
            models.PointStruct(
                id=_point_id(url, i),
                vector=vec,
                payload={
                    "title": title or "",
                    "url": url,
                    "section": chunk["section"],
                    "content": chunk["content"],
                    "source": source,
                    "user_id": user_id,
                },
            )
        )
    client.upsert(collection_name=COLLECTION_NAME, points=points)


def delete_chunks(url: str, user_id: int):
    ensure_collection()
    client = get_client()
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.Filter(
            must=[
                models.FieldCondition(
                    key="url",
                    match=models.MatchValue(value=url),
                ),
                models.FieldCondition(
                    key="user_id",
                    match=models.MatchValue(value=user_id),
                ),
            ]
        ),
    )


def search(query_vector: list[float], user_id: int, limit: int = 10) -> list[dict]:
    ensure_collection()
    client = get_client()
    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="user_id",
                    match=models.MatchValue(value=user_id),
                )
            ]
        ),
        limit=limit,
    )
    points = result.points
    return [
        {
            "title": r.payload.get("title", ""),
            "url": r.payload.get("url", ""),
            "section": r.payload.get("section", ""),
            "content": r.payload.get("content", ""),
            "source": r.payload.get("source", ""),
            "score": round(r.score, 4),
        }
        for r in points
    ]

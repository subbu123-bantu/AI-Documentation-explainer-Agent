import hashlib
import os
import time
from urllib.parse import urlparse

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams
from backend.utils.embeddings import get_model_config
from backend.core.config import QDRANT_HOST, QDRANT_PORT, QDRANT_COLLECTION, EMBEDDING_MODEL, get_vector_size

_client: QdrantClient | None = None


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
            if QDRANT_COLLECTION not in names:
                client.create_collection(
                    collection_name=QDRANT_COLLECTION,
                    vectors_config=VectorParams(size=get_vector_size(), distance=Distance.COSINE),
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
    embedding_model: str | None = None,
    repo: str = "",
    branch: str = "",
    commit: str = "",
    file_path: str = "",
    store: str | None = None,
    version: str | None = None,
):
    if not chunks or not vectors:
        return
    ensure_collection()
    client = get_client()
    source = _extract_source(url)
    model_info = get_model_config(embedding_model) if embedding_model else get_model_config()
    ext = os.path.splitext(file_path)[1].lower().lstrip(".") if file_path else ""
    doc_type = ext if ext else "web"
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
                    "embedding_model": model_info.model_key,
                    "embedding_dimension": model_info.dimension,
                    "repo": repo,
                    "branch": branch,
                    "commit": commit,
                    "file_path": file_path,
                    "doc_type": doc_type,
                    "store": store or "",
                    "version": version or "",
                },
            )
        )
    client.upsert(collection_name=QDRANT_COLLECTION, points=points)


def delete_chunks(url: str, user_id: int):
    ensure_collection()
    client = get_client()
    client.delete(
        collection_name=QDRANT_COLLECTION,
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


def ensure_payload_indexes():
    client = get_client()
    indexed = set()
    try:
        info = client.get_collection(QDRANT_COLLECTION)
        if info.payload_schema:
            indexed = {s.name for s in info.payload_schema if hasattr(s, "name")}
    except Exception:
        pass
    to_index = ["store", "version", "repo", "branch", "source", "doc_type", "file_path"]
    for field in to_index:
        if field not in indexed:
            try:
                client.create_payload_index(
                    collection_name=QDRANT_COLLECTION,
                    field_name=field,
                    field_type=models.PayloadSchemaType.KEYWORD,
                )
            except Exception:
                pass


def search(
    query_vector: list[float],
    user_id: int,
    limit: int = 10,
    store: str | None = None,
    version: str | None = None,
) -> list[dict]:
    ensure_collection()
    ensure_payload_indexes()
    client = get_client()

    conditions = [
        models.FieldCondition(
            key="user_id",
            match=models.MatchValue(value=user_id),
        )
    ]
    if store:
        conditions.append(
            models.FieldCondition(
                key="store",
                match=models.MatchValue(value=store),
            )
        )
    if version:
        conditions.append(
            models.FieldCondition(
                key="version",
                match=models.MatchValue(value=version),
            )
        )

    result = client.query_points(
        collection_name=QDRANT_COLLECTION,
        query=query_vector,
        query_filter=models.Filter(must=conditions),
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
            "repo": r.payload.get("repo", ""),
            "branch": r.payload.get("branch", ""),
            "commit": r.payload.get("commit", ""),
            "file_path": r.payload.get("file_path", ""),
            "doc_type": r.payload.get("doc_type", ""),
            "store": r.payload.get("store", ""),
            "version": r.payload.get("version", ""),
        }
        for r in points
    ]

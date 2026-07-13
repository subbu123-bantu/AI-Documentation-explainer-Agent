from backend.embedding.embedding import get_embeddings
from backend.services.qdrant_service import search as qdrant_search
from backend.services.reranker import rerank


RETRIEVE_K = 20
RERANK_K = 5


def search(query: str) -> list[dict]:
    query_vec = get_embeddings().embed_query(query)
    results = qdrant_search(query_vec, limit=RETRIEVE_K)
    return rerank(query, results, top_k=RERANK_K)

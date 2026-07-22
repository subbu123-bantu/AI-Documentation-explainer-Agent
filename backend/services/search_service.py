import logging
import os

from langsmith import traceable
from backend.embedding.embedding import get_embeddings
from backend.services.qdrant_service import search as qdrant_search
from backend.services.reranker import rerank

logger = logging.getLogger(__name__)

RETRIEVE_K = 10
RERANK_K = 3

_IS_TRACING = bool(os.getenv("LANGSMITH_API_KEY"))


@traceable(run_type="chain", name="search")
def search(query: str) -> list[dict]:
    logger.info("Searching for: %s", query)
    query_vec = get_embeddings().embed_query(query)
    results = qdrant_search(query_vec, limit=RETRIEVE_K)
    if results:
        scores = [r.get("score", 0) for r in results]
        logger.info(
            "Qdrant returned %d results, top_score=%.4f, scores=%s",
            len(results), max(scores), [round(s, 4) for s in scores[:5]]
        )

    reranked = rerank(query, results, top_k=RERANK_K)
    if reranked:
        rerank_scores = [r.get("rerank_score", 0) for r in reranked]
        logger.info(
            "After rerank: top_score=%.4f, scores=%s",
            max(rerank_scores), [round(s, 4) for s in rerank_scores]
        )
    else:
        logger.info("No results after rerank")

    return reranked

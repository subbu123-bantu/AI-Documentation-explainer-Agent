import logging

from langsmith import traceable
from backend.embedding.embedding import get_embeddings
from backend.services.qdrant_service import search as qdrant_search
from backend.services.reranker import rerank

logger = logging.getLogger(__name__)

NO_ANSWER = "I couldn't find any relevant information in the indexed documentation to answer your question."

RETRIEVE_K = 50
RERANK_K = 5


def format_sources(results: list[dict]) -> list[dict]:
    return [
        {
            "number": i + 1,
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "section": r.get("section", ""),
            "source": r.get("source", ""),
            "score": r.get("rerank_score", r.get("score", 0)),
        }
        for i, r in enumerate(results)
    ]


@traceable(run_type="chain", name="search")
def search(query: str, user_id: int) -> list[dict]:
    logger.info("Searching for: %s", query)
    query_vec = get_embeddings().embed_query(query)
    results = qdrant_search(query_vec, user_id=user_id, limit=RETRIEVE_K)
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

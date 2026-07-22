import logging

logger = logging.getLogger(__name__)

_reranker = None


def get_reranker():
    global _reranker
    if _reranker is None:
        try:
            from sentence_transformers import CrossEncoder

            _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-2-v2")
            logger.info("Loaded cross-encoder reranker")
        except Exception as e:
            logger.warning(f"Failed to load reranker: {e}. Falling back to score-only.")
            _reranker = False
    return _reranker


def rerank(query: str, results: list[dict], top_k: int = 5) -> list[dict]:
    reranker = get_reranker()
    if not reranker:
        return results[:top_k]

    pairs = [(query, r["content"][:2000]) for r in results]
    scores = reranker.predict(pairs)

    for r, score in zip(results, scores):
        r["rerank_score"] = round(float(score), 4)

    results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return results[:top_k]

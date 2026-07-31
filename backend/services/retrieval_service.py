import asyncio
import logging
import os
import re
from collections import Counter
from math import log

from langsmith import traceable
from sentence_transformers import CrossEncoder

from backend.core.redis import get_cached_search_results, cache_search_results
from backend.utils.embeddings import cached_embed_query
from backend.repositories.chunk_repo import search as qdrant_search

logger = logging.getLogger(__name__)

NO_ANSWER = "I couldn't find any relevant information in the indexed documentation to answer your question."

RETRIEVE_K = 50
RERANK_K = 5
COMPRESS_MAX_CHARS = 1500

_reranker = None


def get_reranker():
    global _reranker
    if _reranker is None:
        try:
            _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-2-v2")
            logger.info("Loaded cross-encoder reranker")
        except Exception as e:
            logger.warning(f"Failed to load reranker: {e}. Falling back to score-only.")
            _reranker = False
    return _reranker


def _rerank(query: str, results: list[dict], top_k: int = 5) -> list[dict]:
    reranker = get_reranker()
    if not reranker:
        return results[:top_k]

    pairs = [(query, r["content"][:2000]) for r in results]
    scores = reranker.predict(pairs)

    for r, score in zip(results, scores):
        r["rerank_score"] = round(float(score), 4)

    results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return results[:top_k]


def format_sources(results: list[dict]) -> list[dict]:
    return [
        {
            "number": i + 1,
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "section": r.get("section", ""),
            "source": r.get("source", ""),
            "score": r.get("rerank_score", r.get("score", 0)),
            "repo": r.get("repo", ""),
            "branch": r.get("branch", ""),
            "commit": r.get("commit", ""),
            "file_path": r.get("file_path", ""),
            "store": r.get("store", ""),
            "version": r.get("version", ""),
        }
        for i, r in enumerate(results)
    ]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _bm25_scores(
    query: str, documents: list[dict], k1: float = 1.5, b: float = 0.75
) -> list[float]:
    query_tokens = _tokenize(query)
    if not query_tokens:
        return [0.0] * len(documents)

    doc_tokens = [_tokenize(d["content"]) for d in documents]
    N = len(documents)
    avg_dl = sum(len(t) for t in doc_tokens) / max(N, 1)

    df = Counter()
    for tokens in doc_tokens:
        for t in set(tokens):
            df[t] += 1

    scores = []
    for tokens in doc_tokens:
        dl = len(tokens)
        tf = Counter(tokens)
        score = 0.0
        for term in query_tokens:
            n_t = df.get(term, 0)
            if n_t == 0:
                continue
            idf = log(1 + (N - n_t + 0.5) / (n_t + 0.5))
            term_freq = tf.get(term, 0)
            score += idf * (term_freq * (k1 + 1)) / (term_freq + k1 * (1 - b + b * (dl / avg_dl)))
        scores.append(score)
    return scores


def _rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    scores = Counter()
    for ranking in rankings:
        for pos, idx in enumerate(ranking):
            scores[idx] += 1 / (k + pos + 1)
    return [idx for idx, _ in scores.most_common()]


def rewrite_query(query: str) -> str:
    try:
        from langchain_groq import ChatGroq

        model = ChatGroq(
            model="llama-3.1-8b-instant",
            temperature=0,
            max_tokens=64,
            api_key=os.getenv("GROQ_API_KEY"),
        )
        prompt = (
            "Rewrite this question as a concise search query for finding "
            "relevant documentation. Return only the rewritten query, no explanation.\n\n"
            f"Question: {query}"
        )
        response = model.invoke([("human", prompt)])
        rewritten = response.content.strip().strip('"').strip("'")
        if rewritten:
            logger.info("Query rewritten: %r -> %r", query, rewritten)
            return rewritten
    except Exception as e:
        logger.warning("Query rewrite failed (%s) — using original", e)
    return query


def compress_context(
    query: str, results: list[dict], max_chars: int = COMPRESS_MAX_CHARS
) -> list[dict]:
    query_tokens = set(_tokenize(query))
    for r in results:
        content = r["content"]
        sentences = re.split(r"(?<=[.!?])\s+", content)
        if len(sentences) <= 2:
            r["content"] = content[:max_chars]
            continue

        scored = [
            (len(query_tokens & set(_tokenize(s))), i, s)
            for i, s in enumerate(sentences)
        ]
        scored.sort(key=lambda x: x[0], reverse=True)

        selected = []
        total = 0
        for score, i, sent in scored:
            if score == 0 and total > max_chars // 2:
                continue
            if total + len(sent) > max_chars:
                break
            selected.append((i, sent))
            total += len(sent)

        selected.sort(key=lambda x: x[0])
        r["content"] = " ".join(s for _, s in selected) if selected else content[:max_chars]
    return results


@traceable(run_type="chain", name="search")
def search(
    query: str,
    user_id: int,
    store: str | None = None,
    version: str | None = None,
) -> list[dict]:
    logger.info("Searching for: %s  store=%s version=%s", query, store, version)

    try:
        loop = asyncio.get_running_loop()
        cached = loop.run_until_complete(get_cached_search_results(query, user_id, store, version))
        if cached is not None:
            logger.info("Search cache hit for: %s", query)
            return cached
    except (RuntimeError, Exception):
        pass

    rewritten = rewrite_query(query)

    query_vec = cached_embed_query(rewritten)
    results = qdrant_search(query_vec, user_id=user_id, limit=RETRIEVE_K, store=store, version=version)

    if not results:
        logger.info("No results from vector search")
        return []

    log_scores = [r.get("score", 0) for r in results]
    logger.info(
        "Qdrant returned %d results, top_score=%.4f, scores=%s",
        len(results), max(log_scores), [round(s, 4) for s in log_scores[:5]],
    )

    if len(results) >= 10:
        bm25_scores = _bm25_scores(query, results)
        dense_ranked = sorted(
            range(len(results)), key=lambda i: results[i]["score"], reverse=True
        )
        bm25_ranked = sorted(
            range(len(results)), key=lambda i: bm25_scores[i], reverse=True
        )
        rrf_order = _rrf([dense_ranked, bm25_ranked])
        results = [results[i] for i in rrf_order]
        logger.info("RRF fused hybrid search: %d results", len(results))

    reranked = _rerank(query, results, top_k=RERANK_K)
    if reranked:
        rerank_scores = [r.get("rerank_score", 0) for r in reranked]
        logger.info(
            "After rerank: top_score=%.4f, scores=%s",
            max(rerank_scores), [round(s, 4) for s in rerank_scores],
        )
    else:
        logger.info("No results after rerank")
        return []

    compressed = compress_context(query, reranked)
    logger.info(
        "Context compressed: avg length %d chars",
        sum(len(r["content"]) for r in compressed) // max(len(compressed), 1),
    )

    try:
        loop = asyncio.get_running_loop()
        loop.run_until_complete(cache_search_results(query, user_id, compressed, store, version))
    except (RuntimeError, Exception):
        pass

    return compressed

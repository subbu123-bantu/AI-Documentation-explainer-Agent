import functools
import hashlib
import json
import logging
import os
import time
from typing import Any

from backend.utils.embeddings import get_model_config

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "")


def _get_client():
    if not REDIS_URL:
        return None
    try:
        import redis.asyncio as aioredis
        return aioredis.from_url(REDIS_URL, decode_responses=True)
    except Exception as e:
        logger.warning("Redis unavailable — caching disabled: %s", e)
        return None


_client = None


async def get_client():
    global _client
    if _client is None:
        _client = _get_client()
    return _client


async def close():
    global _client
    if _client:
        await _client.aclose()
        _client = None


def _make_key(*parts: str) -> str:
    return ":".join(parts)


async def cache_get(key: str) -> Any | None:
    client = await get_client()
    if not client:
        return None
    try:
        val = await client.get(key)
        return json.loads(val) if val else None
    except Exception:
        return None


async def cache_set(key: str, value: Any, ttl: int = 300):
    client = await get_client()
    if not client:
        return
    try:
        await client.setex(key, ttl, json.dumps(value, default=str))
    except Exception:
        pass


async def cache_delete(pattern: str):
    client = await get_client()
    if not client:
        return
    try:
        keys = await client.keys(pattern)
        if keys:
            await client.delete(*keys)
    except Exception:
        pass


# ─── Embedding cache ───


def embedding_cache_key(text: str, model_key: str) -> str:
    h = hashlib.sha256(text.encode()).hexdigest()[:16]
    return _make_key("embed", model_key, h)


def cache_embedding(func):
    @functools.wraps(func)
    async def wrapper(text: str, model_key: str | None = None):
        mk = model_key or os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        key = embedding_cache_key(text, mk)
        cached = await cache_get(key)
        if cached is not None:
            return cached
        result = func(text, model_key)
        if hasattr(result, "__await__"):
            result = await result
        await cache_set(key, result, ttl=86400)
        return result
    return wrapper


# ─── GitHub metadata cache ───


def _github_repo_key(owner: str, repo: str, branch: str | None) -> str:
    ref = branch or "HEAD"
    return _make_key("github", owner, repo, "ref", ref)


async def cache_github_commit(owner: str, repo: str, branch: str | None, commit_sha: str):
    key = _github_repo_key(owner, repo, branch)
    await cache_set(key, commit_sha, ttl=3600)


async def get_cached_github_commit(owner: str, repo: str, branch: str | None) -> str | None:
    key = _github_repo_key(owner, repo, branch)
    return await cache_get(key)


# ─── Search result cache ───


def _search_cache_key(query: str, user_id: int, store: str | None = None, version: str | None = None) -> str:
    parts = [query, str(user_id)]
    if store:
        parts.append(f"store={store}")
    if version:
        parts.append(f"version={version}")
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]
    return _make_key("search", str(user_id), h)


async def cache_search_results(query: str, user_id: int, results: list[dict], store: str | None = None, version: str | None = None):
    key = _search_cache_key(query, user_id, store, version)
    await cache_set(key, {"results": results, "cached_at": time.time()}, ttl=60)


async def get_cached_search_results(query: str, user_id: int, store: str | None = None, version: str | None = None) -> list[dict] | None:
    key = _search_cache_key(query, user_id, store, version)
    cached = await cache_get(key)
    if cached and isinstance(cached, dict):
        return cached.get("results")
    return None


# ─── Crawl status cache ───


def _crawl_status_key(job_id: str) -> str:
    return _make_key("crawl", job_id)


async def cache_crawl_status(job_id: str, status: dict, ttl: int = 30):
    key = _crawl_status_key(job_id)
    await cache_set(key, status, ttl=ttl)


async def get_cached_crawl_status(job_id: str) -> dict | None:
    key = _crawl_status_key(job_id)
    return await cache_get(key)

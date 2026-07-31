import functools
import hashlib
import logging
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ModelInfo:
    model_key: str
    model_name: str
    dimension: int
    provider: str


REGISTRY: dict[str, ModelInfo] = {
    "all-MiniLM-L6-v2": ModelInfo("all-MiniLM-L6-v2", "sentence-transformers/all-MiniLM-L6-v2", 384, "huggingface"),
    "bge-large": ModelInfo("bge-large", "BAAI/bge-large-en-v1.5", 1024, "huggingface"),
    "nomic": ModelInfo("nomic", "nomic-ai/nomic-embed-text-v1", 768, "huggingface"),
    "e5-large": ModelInfo("e5-large", "intfloat/e5-large-v2", 1024, "huggingface"),
    "openai": ModelInfo("openai", "text-embedding-3-small", 1536, "openai"),
    "voyage": ModelInfo("voyage", "voyage-2", 1024, "voyage"),
}


def get_model_config(model_key: str | None = None) -> ModelInfo:
    key = model_key or os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    if key not in REGISTRY:
        raise ValueError(f"Unknown embedding model: {key}. Available: {list(REGISTRY.keys())}")
    return REGISTRY[key]


@functools.lru_cache(maxsize=8)
def get_embeddings(model_key: str | None = None):
    config = get_model_config(model_key)
    if config.provider == "huggingface":
        return _get_hf_embeddings(config.model_name)
    if config.provider == "openai":
        return _get_openai_embeddings(config.model_name)
    if config.provider == "voyage":
        return _get_voyage_embeddings(config.model_name)
    raise ValueError(f"Unknown provider: {config.provider}")


@functools.lru_cache(maxsize=4)
def _get_hf_embeddings(model_name: str):
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=model_name)


_embed_query_cache: dict[str, list[float]] = {}
_embed_docs_cache: dict[str, list[list[float]]] = {}


def cached_embed_query(text: str, model_key: str | None = None) -> list[float]:
    mk = model_key or os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    key = f"{mk}:{hashlib.sha256(text.encode()).hexdigest()[:16]}"
    if key in _embed_query_cache:
        return _embed_query_cache[key]
    result = get_embeddings(model_key).embed_query(text)
    if len(_embed_query_cache) > 1000:
        _embed_query_cache.clear()
    _embed_query_cache[key] = result
    return result


def cached_embed_documents(texts: list[str], model_key: str | None = None) -> list[list[float]]:
    mk = model_key or os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    keys = [f"{mk}:{hashlib.sha256(t.encode()).hexdigest()[:16]}" for t in texts]
    results = []
    uncached_texts = []
    uncached_indices = []
    for i, key in enumerate(keys):
        if key in _embed_query_cache:
            results.append(_embed_query_cache[key])
        else:
            results.append(None)
            uncached_texts.append(texts[i])
            uncached_indices.append(i)
    if uncached_texts:
        batch = get_embeddings(model_key).embed_documents(uncached_texts)
        for idx, vec in zip(uncached_indices, batch):
            results[idx] = vec
            if len(_embed_query_cache) < 2000:
                _embed_query_cache[keys[idx]] = vec
    return results


@functools.lru_cache(maxsize=2)
def _get_openai_embeddings(model_name: str):
    try:
        from langchain_openai import OpenAIEmbeddings
    except ImportError:
        raise ImportError("langchain-openai is required for OpenAI embeddings. Install: pip install langchain-openai")
    return OpenAIEmbeddings(model=model_name)


@functools.lru_cache(maxsize=2)
def _get_voyage_embeddings(model_name: str):
    try:
        from langchain_voyageai import VoyageAIEmbeddings
    except ImportError:
        raise ImportError("langchain-voyageai is required for Voyage embeddings. Install: pip install langchain-voyageai")
    return VoyageAIEmbeddings(model=model_name)

import os
import functools

from langchain_huggingface import HuggingFaceEmbeddings


_model_name = os.getenv("MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")


@functools.lru_cache(maxsize=1)
def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(model_name=_model_name)

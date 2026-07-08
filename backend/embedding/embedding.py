import os

from langchain_huggingface import HuggingFaceEmbeddings

model = os.getenv("MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")

embeddings = HuggingFaceEmbeddings(model_name=model)

from pydantic import BaseModel


class Message(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[Message] = []
    store: str | None = None
    version: str | None = None


class SearchRequest(BaseModel):
    query: str
    store: str | None = None
    version: str | None = None

from pydantic import BaseModel


# ─── Auth ───

class RegisterRequest(BaseModel):
    email: str
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


# ─── Crawl ───

class CrawlRequest(BaseModel):
    url: str


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None


# ─── Ask ───

class Message(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[Message] = []


class SearchRequest(BaseModel):
    query: str

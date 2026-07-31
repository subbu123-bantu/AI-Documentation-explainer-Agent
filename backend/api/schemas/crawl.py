from pydantic import BaseModel


class CrawlRequest(BaseModel):
    url: str
    store: str | None = None
    version: str | None = None


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None
    store: str | None = None
    version: str | None = None

from pydantic import BaseModel


class CrawlRequest(BaseModel):
    url: str


class GitHubCrawlRequest(BaseModel):
    url: str
    token: str | None = None

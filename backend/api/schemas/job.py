from datetime import datetime

from pydantic import BaseModel


class CrawlJobResponse(BaseModel):
    id: str
    type: str
    url: str | None = None
    status: str
    progress: int = 0
    total: int = 0
    completed: int = 0
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class CrawlJobCreateResponse(BaseModel):
    id: str
    status: str = "pending"
    message: str = "Crawl job created"


class CrawlJobListResponse(BaseModel):
    jobs: list[CrawlJobResponse]
    total: int


class CrawlJobStatusResponse(BaseModel):
    id: str
    status: str
    progress: int
    total: int
    completed: int
    error: str | None = None
    result: dict | None = None

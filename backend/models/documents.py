from pydantic import BaseModel, HttpUrl
from sqlalchemy import Column, Integer, String, DateTime, Text
from backend.database.session import Base
import datetime


class Table(BaseModel):
    headers: list[str]
    rows: list[list[str]]

class CodeBlock(BaseModel):
    language: str | None = None
    code: str

class Link(BaseModel):
    text: str
    url: HttpUrl


class DocumentPydantic(BaseModel):
    url: HttpUrl
    title: str
    headings: list[str]
    paragraphs: list[str]
    code_blocks: list[CodeBlock]
    tables: list[Table]
    links: list[Link]


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(Text, nullable=False, unique=True)
    title = Column(String(512), nullable=True)
    raw_html = Column(Text, nullable=True)
    cleaned_text = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

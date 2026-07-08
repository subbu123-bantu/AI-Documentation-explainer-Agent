from sqlalchemy import Column, Integer, Text, ForeignKey, Index
from sqlalchemy.types import UserDefinedType
from backend.database.session import Base


class Vector(UserDefinedType):
    def __init__(self, dim=384):
        self.dim = dim

    def get_col_spec(self, **kw):
        return f"vector({self.dim})"


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(Vector(384))

    __table_args__ = (
        Index("idx_chunks_document_id", "document_id"),
    )

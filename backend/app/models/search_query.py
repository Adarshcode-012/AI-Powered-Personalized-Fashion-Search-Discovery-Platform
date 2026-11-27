"""Stores parsed search intent and query metadata."""
from sqlalchemy import Column, String, Integer, Numeric, Boolean, DateTime, \
    ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base


class SearchQuery(Base):
    __tablename__ = "search_queries"

    search_id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.user_id", ondelete="SET NULL"),
                      nullable=True, index=True)
    session_id = Column(String, nullable=False, index=True)

    raw_query = Column(String, nullable=False)
    normalized_query = Column(String, nullable=True)
    extracted_attributes = Column(JSONB, nullable=True)
    confidence = Column(Numeric(4, 3), nullable=True)

    prompt_version = Column(String, nullable=True)
    model = Column(String, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    parse_success = Column(Boolean, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(),
                         index=True)

"""Stores the ranked products shown for a search."""
from sqlalchemy import Column, String, Integer, Numeric, DateTime, \
    ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base


class Recommendation(Base):
    __tablename__ = "recommendations"

    recommendation_id = Column(String, primary_key=True)
    search_id = Column(String, ForeignKey("search_queries.search_id"),
                        nullable=True, index=True)
    user_id = Column(String, ForeignKey("users.user_id", ondelete="SET NULL"),
                      nullable=True, index=True)
    product_id = Column(String, ForeignKey("products.product_id"),
                         nullable=False, index=True)

    rank_position = Column(Integer, nullable=True)
    score = Column(Numeric(8, 5), nullable=True)
    score_breakdown = Column(JSONB, nullable=True)
    ranking_version = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

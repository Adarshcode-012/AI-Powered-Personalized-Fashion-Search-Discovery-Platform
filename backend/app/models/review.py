from sqlalchemy import (Column, String, Integer, DateTime, ForeignKey,
                         CheckConstraint, func)

from app.db import Base


class Review(Base):
    __tablename__ = "reviews"

    review_id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.user_id"), nullable=False,
                      index=True)
    product_id = Column(String, ForeignKey("products.product_id"),
                         nullable=False, index=True)
    rating = Column(Integer, nullable=False)
    review_text = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False,
                        server_default=func.now())

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5",
                         name="ck_reviews_rating_range"),
    )

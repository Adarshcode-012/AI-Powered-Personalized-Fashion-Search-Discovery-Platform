"""Stores additional product attributes alongside the typed catalog columns."""
from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, func

from app.db import Base


class ProductAttribute(Base):
    __tablename__ = "product_attributes"

    attribute_id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String, ForeignKey("products.product_id",
                                            ondelete="CASCADE"),
                         nullable=False, index=True)
    attribute_name = Column(String, nullable=False)
    attribute_value = Column(String, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

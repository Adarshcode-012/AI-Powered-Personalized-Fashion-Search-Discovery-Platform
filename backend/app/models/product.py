from sqlalchemy import Column, String, Numeric, Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import TSVECTOR
from pgvector.sqlalchemy import Vector

from app.db import Base

EMBEDDING_DIM = 256


class Product(Base):
    __tablename__ = "products"

    product_id = Column(String, primary_key=True)
    brand = Column(String, nullable=True, index=True)
    category = Column(String, nullable=False, index=True)
    subcategory = Column(String, nullable=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    color = Column(String, nullable=True)
    fit = Column(String, nullable=True)
    size = Column(String, nullable=True)
    material = Column(String, nullable=True)
    occasion = Column(String, nullable=True)
    style = Column(String, nullable=True)
    gender = Column(String, nullable=True)
    season = Column(String, nullable=True)

    price = Column(Numeric(10, 2), nullable=False, index=True)
    discount = Column(Numeric(5, 2), nullable=True)
    rating = Column(Numeric(2, 1), nullable=True)
    availability = Column(Boolean, nullable=False, default=True, index=True)
    image_url = Column(String, nullable=True)

    embedding = Column(Vector(EMBEDDING_DIM), nullable=True)

    search_vector = Column(TSVECTOR, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
                         onupdate=func.now())

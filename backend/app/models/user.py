from sqlalchemy import Column, String, Numeric, DateTime, func
from sqlalchemy.dialects.postgresql import ARRAY

from app.db import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(String, primary_key=True)
    gender = Column(String, nullable=True)
    age_group = Column(String, nullable=True)
    preferred_category = Column(String, nullable=True)
    preferred_brand = Column(String, nullable=True)
    average_price = Column(Numeric(10, 2), nullable=True)
    preferred_colors = Column(ARRAY(String), nullable=True)
    preferred_fit = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
                         onupdate=func.now())

from sqlalchemy import (Column, String, Integer, Numeric, DateTime,
                         ForeignKey, CheckConstraint, func)

from app.db import Base


class Order(Base):
    __tablename__ = "orders"

    order_id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.user_id"), nullable=False,
                      index=True)
    product_id = Column(String, ForeignKey("products.product_id"),
                         nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    discount = Column(Numeric(5, 2), nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False,
                        server_default=func.now(), index=True)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_orders_quantity_positive"),
        CheckConstraint("price >= 0", name="ck_orders_price_non_negative"),
    )

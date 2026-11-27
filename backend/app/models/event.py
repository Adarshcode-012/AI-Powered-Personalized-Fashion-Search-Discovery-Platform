from sqlalchemy import Column, String, DateTime, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base


class Event(Base):
    __tablename__ = "events"

    event_id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.user_id", ondelete="SET NULL"),
                      nullable=True, index=True)
    session_id = Column(String, nullable=False, index=True)
    product_id = Column(String, ForeignKey("products.product_id",
                                            ondelete="SET NULL"),
                         nullable=True, index=True)
    event_type = Column(String, nullable=False, index=True)
    query = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False,
                        server_default=func.now(), index=True)
    metadata_json = Column("metadata", JSONB, nullable=True)

    __table_args__ = (
        Index("ix_events_type_timestamp", "event_type", "timestamp"),
    )

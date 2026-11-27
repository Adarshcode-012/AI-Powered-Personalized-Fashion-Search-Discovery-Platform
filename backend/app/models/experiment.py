from sqlalchemy import Column, String, DateTime, Text, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base


class Experiment(Base):
    __tablename__ = "experiments"

    experiment_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    hypothesis = Column(Text, nullable=True)

    variants = Column(JSONB, nullable=True)
    control_variant = Column(String, nullable=True)
    treatment_variant = Column(String, nullable=True)
    traffic_allocation = Column(JSONB, nullable=True)

    primary_metric = Column(String, nullable=True)
    secondary_metrics = Column(JSONB, nullable=True)
    guardrail_metrics = Column(JSONB, nullable=True)

    status = Column(String, nullable=False, default="draft")

    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

"""Tracks when a variant first influences a user or session."""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func

from app.db import Base


class ExperimentExposure(Base):
    __tablename__ = "experiment_exposures"

    exposure_id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_id = Column(String, ForeignKey("experiments.experiment_id"),
                            nullable=False, index=True)
    subject_id = Column(String, nullable=False, index=True)
    subject_type = Column(String, nullable=False)
    session_id = Column(String, nullable=True, index=True)
    variant = Column(String, nullable=False)
    context = Column(String, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

from sqlalchemy import (Column, String, Integer, DateTime, ForeignKey,
                         UniqueConstraint, func)

from app.db import Base


class ExperimentAssignment(Base):
    __tablename__ = "experiment_assignments"

    assignment_id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_id = Column(String, ForeignKey("experiments.experiment_id"),
                            nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.user_id"), nullable=False,
                      index=True)
    variant = Column(String, nullable=False)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("experiment_id", "user_id",
                          name="uq_experiment_user"),
    )

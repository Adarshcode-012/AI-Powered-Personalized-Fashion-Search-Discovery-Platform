import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.exc import IntegrityError
from psycopg2.errors import ForeignKeyViolation
from sqlalchemy.orm import Session

from app.models.experiment import Experiment
from app.models.experiment_assignment import ExperimentAssignment
from app.models.experiment_exposure import ExperimentExposure

VALID_STATUSES = ("draft", "running", "paused", "completed")
VALID_TRANSITIONS = {
    "draft": {"running"},
    "running": {"paused", "completed"},
    "paused": {"running", "completed"},
    "completed": set(),
}


class ExperimentValidationError(ValueError):
    pass


class ExperimentTransitionError(ValueError):
    pass


def validate_experiment_definition(
    control_variant: str, treatment_variant: str,
    traffic_allocation: Optional[dict], primary_metric: Optional[str],
    hypothesis: Optional[str], variants: Optional[dict],
):
    if not control_variant or not treatment_variant:
        raise ExperimentValidationError("Both control_variant and treatment_variant are required.")
    if control_variant == treatment_variant:
        raise ExperimentValidationError("control_variant and treatment_variant must be different.")
    if not primary_metric:
        raise ExperimentValidationError("primary_metric is required.")
    if not hypothesis:
        raise ExperimentValidationError("hypothesis is required.")

    allocation = traffic_allocation or {"control": 50, "treatment": 50}
    if set(allocation.keys()) != {"control", "treatment"}:
        raise ExperimentValidationError(
            "traffic_allocation must have exactly 'control' and 'treatment' keys.")
    total = allocation["control"] + allocation["treatment"]
    if total != 100:
        raise ExperimentValidationError(
            f"traffic_allocation must sum to 100 (got {total}).")
    if allocation["control"] < 0 or allocation["treatment"] < 0:
        raise ExperimentValidationError("traffic_allocation values must be non-negative.")

    if variants is not None and set(variants.keys()) != {"control", "treatment"}:
        raise ExperimentValidationError(
            "variants must have exactly 'control' and 'treatment' keys when provided.")


def validate_transition(current_status: str, new_status: str):
    if new_status not in VALID_STATUSES:
        raise ExperimentTransitionError(f"Unknown status '{new_status}'.")
    if new_status == current_status:
        return
    if new_status not in VALID_TRANSITIONS.get(current_status, set()):
        raise ExperimentTransitionError(
            f"Cannot transition experiment from '{current_status}' to '{new_status}'. "
            f"Valid transitions from '{current_status}': "
            f"{sorted(VALID_TRANSITIONS.get(current_status, set())) or 'none (terminal)'}."
        )


def deterministic_bucket(experiment_id: str, subject_id: str) -> int:
    """Hash the subject with the experiment ID to produce a stable bucket."""
    digest = hashlib.md5(f"{experiment_id}:{subject_id}".encode("utf-8")).hexdigest()
    return int(digest, 16) % 100


def compute_variant(experiment: Experiment, subject_id: str) -> str:
    allocation = experiment.traffic_allocation or {"control": 50, "treatment": 50}
    bucket = deterministic_bucket(experiment.experiment_id, subject_id)
    return experiment.control_variant if bucket < allocation["control"] else experiment.treatment_variant


def get_or_create_assignment(session: Session, experiment: Experiment, user_id: str) -> str:
    existing = session.query(ExperimentAssignment).filter_by(
        experiment_id=experiment.experiment_id, user_id=user_id
    ).first()
    if existing:
        return existing.variant

    variant = compute_variant(experiment, user_id)
    assignment = ExperimentAssignment(
        experiment_id=experiment.experiment_id, user_id=user_id, variant=variant,
    )
    session.add(assignment)
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        if isinstance(e.orig, ForeignKeyViolation):
            # Use the deterministic variant even when the user cannot be stored.
            return variant
        # Read the existing assignment if another request won the insert race.
        existing = session.query(ExperimentAssignment).filter_by(
            experiment_id=experiment.experiment_id, user_id=user_id
        ).first()
        if existing:
            return existing.variant
        raise
    return variant


def log_exposure(session: Session, experiment_id: str, subject_id: str, subject_type: str,
                  variant: str, context: str, session_id: Optional[str] = None):
    """Record exposure without blocking the request."""
    try:
        exposure = ExperimentExposure(
            experiment_id=experiment_id, subject_id=subject_id, subject_type=subject_type,
            session_id=session_id, variant=variant, context=context,
            timestamp=datetime.now(timezone.utc),
        )
        session.add(exposure)
        session.commit()
    except Exception:
        session.rollback()


@dataclass
class ExperimentApplication:
    experiment_id: str
    variant: str
    config: dict


def apply_experiment(session: Session, experiment_id: str, context: str,
                      user_id: Optional[str] = None,
                      session_id: Optional[str] = None) -> Optional[ExperimentApplication]:
    """Apply the assigned variant if the experiment is active."""
    experiment = session.query(Experiment).filter_by(experiment_id=experiment_id).first()
    if experiment is None or experiment.status != "running":
        return None

    if user_id:
        variant = get_or_create_assignment(session, experiment, user_id)
        subject_id, subject_type = user_id, "user"
    else:
        # Use the session for anonymous assignment because persisted assignments require a user.
        subject_id = session_id or "anonymous"
        subject_type = "session"
        variant = compute_variant(experiment, subject_id)

    log_exposure(session, experiment_id, subject_id, subject_type, variant, context, session_id)

    config = (experiment.variants or {}).get(variant, {})
    return ExperimentApplication(experiment_id=experiment_id, variant=variant, config=config)

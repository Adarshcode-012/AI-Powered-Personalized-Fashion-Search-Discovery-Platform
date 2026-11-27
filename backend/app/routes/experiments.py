from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.experiment import Experiment
from app.schemas.experiment import ExperimentCreate, ExperimentStatusUpdate, ExperimentOut
from app.services.experiment_service import (
    validate_experiment_definition, validate_transition,
    ExperimentValidationError, ExperimentTransitionError,
)
from app.services.experiment_results import compute_results

router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.post("", response_model=ExperimentOut, status_code=201)
def create_experiment(payload: ExperimentCreate, session: Session = Depends(get_session)):
    if session.query(Experiment).filter_by(experiment_id=payload.experiment_id).first():
        raise HTTPException(status_code=409, detail="An experiment with this ID already exists.")
    try:
        validate_experiment_definition(
            payload.control_variant, payload.treatment_variant, payload.traffic_allocation,
            payload.primary_metric, payload.hypothesis, payload.variants,
        )
    except ExperimentValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    experiment = Experiment(
        experiment_id=payload.experiment_id, name=payload.name, description=payload.description,
        hypothesis=payload.hypothesis, control_variant=payload.control_variant,
        treatment_variant=payload.treatment_variant, variants=payload.variants,
        traffic_allocation=payload.traffic_allocation, primary_metric=payload.primary_metric,
        secondary_metrics=payload.secondary_metrics, guardrail_metrics=payload.guardrail_metrics,
        status="draft",
    )
    session.add(experiment)
    session.commit()
    session.refresh(experiment)
    return experiment


@router.get("", response_model=list[ExperimentOut])
def list_experiments(session: Session = Depends(get_session)):
    return session.query(Experiment).order_by(Experiment.created_at.desc()).all()


@router.get("/{experiment_id}", response_model=ExperimentOut)
def get_experiment(experiment_id: str, session: Session = Depends(get_session)):
    experiment = session.query(Experiment).filter_by(experiment_id=experiment_id).first()
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return experiment


@router.patch("/{experiment_id}/status", response_model=ExperimentOut)
def update_experiment_status(experiment_id: str, payload: ExperimentStatusUpdate,
                              session: Session = Depends(get_session)):
    experiment = session.query(Experiment).filter_by(experiment_id=experiment_id).first()
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    try:
        validate_transition(experiment.status, payload.status)
    except ExperimentTransitionError as e:
        raise HTTPException(status_code=422, detail=str(e))
    experiment.status = payload.status
    session.commit()
    session.refresh(experiment)
    return experiment


@router.get("/{experiment_id}/results")
def get_experiment_results(experiment_id: str, session: Session = Depends(get_session)):
    result = compute_results(session, experiment_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

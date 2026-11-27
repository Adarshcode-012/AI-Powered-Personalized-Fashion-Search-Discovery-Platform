from typing import Optional, Dict
from pydantic import BaseModel, Field, ConfigDict, model_validator


class ExperimentCreate(BaseModel):
    experiment_id: str = Field(..., min_length=1)
    name: str
    description: Optional[str] = None
    hypothesis: str
    control_variant: str
    treatment_variant: str
    variants: Optional[Dict[str, dict]] = None
    traffic_allocation: Optional[Dict[str, int]] = None
    primary_metric: str
    secondary_metrics: Optional[list] = None
    guardrail_metrics: Optional[list] = None

    @model_validator(mode="after")
    def _defaults(self):
        if self.traffic_allocation is None:
            self.traffic_allocation = {"control": 50, "treatment": 50}
        return self


class ExperimentStatusUpdate(BaseModel):
    status: str


class ExperimentOut(BaseModel):
    experiment_id: str
    name: str
    description: Optional[str]
    hypothesis: Optional[str]
    control_variant: Optional[str]
    treatment_variant: Optional[str]
    variants: Optional[dict]
    traffic_allocation: Optional[dict]
    primary_metric: Optional[str]
    secondary_metrics: Optional[list]
    guardrail_metrics: Optional[list]
    status: str

    model_config = ConfigDict(from_attributes=True)

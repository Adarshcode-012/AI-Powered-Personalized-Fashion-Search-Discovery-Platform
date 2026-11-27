from typing import Optional
from pydantic import BaseModel, Field, field_validator


class QueryIntent(BaseModel):
    category: Optional[str] = None
    subcategory: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    fit: Optional[str] = None
    size: Optional[str] = None
    material: Optional[str] = None
    occasion: Optional[str] = None
    gender: Optional[str] = None
    price_min: Optional[float] = Field(default=None, ge=0)
    price_max: Optional[float] = Field(default=None, ge=0)
    discount: Optional[float] = Field(default=None, ge=0, le=100)
    style: Optional[str] = None
    season: Optional[str] = None

    @field_validator("price_max")
    @classmethod
    def check_price_order(cls, v, info):
        price_min = info.data.get("price_min")
        if v is not None and price_min is not None and price_min > v:
            return None
        return v


class QueryUnderstandingResult(BaseModel):
    """Parsed query intent and parser metadata for persistence and debug responses."""
    raw_query: str
    normalized_query: str
    intent: QueryIntent
    parser_type: str
    parser_version: str
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)

    model: Optional[str] = None
    prompt_version: Optional[str] = None
    latency_ms: Optional[float] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    parse_success: bool = True

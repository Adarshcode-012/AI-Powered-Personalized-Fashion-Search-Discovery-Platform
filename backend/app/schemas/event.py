from typing import Optional
from pydantic import BaseModel, Field, field_validator

from app.event_types import CLIENT_EMITTABLE_EVENT_TYPES


class EventCreate(BaseModel):
    event_type: str
    session_id: str = Field(..., min_length=1)
    user_id: Optional[str] = None
    product_id: Optional[str] = None
    query: Optional[str] = None
    metadata: Optional[dict] = None

    @field_validator("event_type")
    @classmethod
    def _validate_event_type(cls, v):
        if v not in CLIENT_EMITTABLE_EVENT_TYPES:
            raise ValueError(
                f"'{v}' is not a client-emittable event type. Allowed: "
                f"{sorted(CLIENT_EMITTABLE_EVENT_TYPES)} — see app/event_types.py "
                f"for why 'search', 'query_reformulation', and 'purchase' are "
                f"excluded."
            )
        return v


class EventOut(BaseModel):
    event_id: str
    event_type: str
    session_id: str
    user_id: Optional[str]
    product_id: Optional[str]
    query: Optional[str]
    recorded: bool = True


class WishlistItem(BaseModel):
    product_id: str
    title: str
    brand: str
    subcategory: Optional[str] = None
    color: Optional[str] = None
    price: float
    image_url: Optional[str]
    added_at: str


class WishlistResponse(BaseModel):
    user_id: str
    items: list[WishlistItem]


class UserProfileResponse(BaseModel):
    user_id: str
    exists: bool
    declared_category: Optional[str] = None
    declared_brand: Optional[str] = None
    declared_colors: list = []
    declared_fit: Optional[str] = None
    declared_average_price: Optional[float] = None
    category_affinity: dict = {}
    brand_affinity: dict = {}
    color_affinity: dict = {}
    fit_affinity: dict = {}
    observed_price_point: Optional[float] = None
    interaction_count: int = 0
    has_sufficient_history: bool = False

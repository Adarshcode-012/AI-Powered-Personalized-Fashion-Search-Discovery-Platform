from typing import Optional, List
from pydantic import BaseModel, Field, field_validator, model_validator

from app.search_config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, VALID_SORT_OPTIONS, \
    VALID_RETRIEVAL_MODES, DEFAULT_RETRIEVAL_MODE


class SearchFilters(BaseModel):
    category: Optional[str] = None
    subcategory: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    fit: Optional[str] = None
    size: Optional[str] = None
    occasion: Optional[str] = None
    gender: Optional[str] = None
    material: Optional[str] = None
    style: Optional[str] = None
    season: Optional[str] = None
    price_min: Optional[float] = Field(default=None, ge=0)
    price_max: Optional[float] = Field(default=None, ge=0)
    discount_min: Optional[float] = Field(default=None, ge=0, le=100)
    availability_only: bool = True

    @model_validator(mode="after")
    def check_price_range(self):
        if (self.price_min is not None and self.price_max is not None
                and self.price_min > self.price_max):
            raise ValueError(
                "price_min must be less than or equal to price_max "
                f"(got price_min={self.price_min}, price_max={self.price_max})"
            )
        return self


class SearchRequest(BaseModel):
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    query: str = Field(default="", max_length=500)
    filters: SearchFilters = Field(default_factory=SearchFilters)
    sort: str = "relevance"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    retrieval_mode: str = DEFAULT_RETRIEVAL_MODE
    debug: bool = False
    experiment_id: Optional[str] = None

    @field_validator("retrieval_mode")
    @classmethod
    def check_retrieval_mode(cls, v):
        if v not in VALID_RETRIEVAL_MODES:
            raise ValueError(
                f"Invalid retrieval_mode '{v}'. Must be one of {sorted(VALID_RETRIEVAL_MODES)}"
            )
        return v

    @field_validator("sort")
    @classmethod
    def check_sort(cls, v):
        if v not in VALID_SORT_OPTIONS:
            raise ValueError(
                f"Invalid sort option '{v}'. Must be one of {sorted(VALID_SORT_OPTIONS)}"
            )
        return v

    @field_validator("query")
    @classmethod
    def normalize_query(cls, v):
        return " ".join(v.strip().split())


class ProductResult(BaseModel):
    product_id: str
    brand: Optional[str] = None
    title: str
    category: str
    subcategory: Optional[str] = None
    color: Optional[str] = None
    fit: Optional[str] = None
    price: float
    discount: Optional[float] = None
    rating: Optional[float] = None
    availability: bool
    image_url: Optional[str] = None
    baseline_score: Optional[float] = None
    retrieval_method: Optional[str] = None
    explanations: List[str] = Field(default_factory=list)
    score_breakdown: Optional[dict] = None

    class Config:
        from_attributes = True


class Pagination(BaseModel):
    page: int
    page_size: int
    total_results: int
    total_pages: int


class SearchMetadata(BaseModel):
    search_type: str
    search_version: str
    latency_ms: float
    result_count: int
    query_processed: str
    used_trigram_fallback: bool = False
    retrieval_mode: str = "baseline"
    parser_type: Optional[str] = None
    query_understanding_latency_ms: Optional[float] = None
    retrieval_latency_ms: Optional[float] = None
    ranking_applied: bool = False
    ranking_version: Optional[str] = None
    ranking_latency_ms: Optional[float] = None
    personalization_active: bool = False
    experiment_id: Optional[str] = None
    experiment_variant: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    results: List[ProductResult]
    pagination: Pagination
    search_metadata: SearchMetadata
    message: Optional[str] = None
    intent: Optional[dict] = None


class ProductDetail(BaseModel):
    product_id: str
    brand: Optional[str] = None
    title: str
    description: Optional[str] = None
    category: str
    subcategory: Optional[str] = None
    color: Optional[str] = None
    fit: Optional[str] = None
    size: Optional[str] = None
    material: Optional[str] = None
    occasion: Optional[str] = None
    style: Optional[str] = None
    gender: Optional[str] = None
    season: Optional[str] = None
    price: float
    discount: Optional[float] = None
    rating: Optional[float] = None
    availability: bool
    image_url: Optional[str] = None

    class Config:
        from_attributes = True

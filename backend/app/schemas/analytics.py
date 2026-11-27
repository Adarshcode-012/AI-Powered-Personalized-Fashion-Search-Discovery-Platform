from typing import Optional, List
from pydantic import BaseModel


class AnalyticsFilters(BaseModel):
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    search_mode: Optional[str] = None
    category: Optional[str] = None


class KPISummary(BaseModel):
    search_sessions: int
    search_sessions_with_purchase: int
    search_to_purchase_conversion_pct: Optional[float]

    impressions: int
    clicks: int
    search_ctr_pct: Optional[float]
    add_to_cart_events: int
    atc_rate_pct_of_impressions: Optional[float]
    abandoned_sessions: int
    abandonment_rate_pct: Optional[float]
    searches_with_known_result_count: int
    zero_result_searches: int
    zero_result_rate_pct: Optional[float]
    search_to_cart_pct: Optional[float]
    reformulations: int
    total_searches: int
    reformulation_rate_pct: Optional[float]
    avg_clicked_position: Optional[float]
    filter_usage_rate_pct: Optional[float]
    attributed_revenue: Optional[float]
    revenue_per_search_session: Optional[float]

    is_synthetic: bool = True
    data_note: str = (
        "Computed from this environment's seeded data, which mixes "
        "Phase-2 synthetic behavioural events with any live search "
        "traffic issued against this database. Never real customer "
        "behaviour — see docs/data-sources.md."
    )


class SearchFunnelStage(BaseModel):
    search_sessions: int
    to_impression: int
    pct_to_impression: Optional[float]
    to_click: int
    pct_to_click: Optional[float]
    to_wishlist_or_cart: int
    pct_to_wishlist_or_cart: Optional[float]
    to_purchase: int
    pct_to_purchase: Optional[float]


class QueryPerformanceRow(BaseModel):
    query: str
    search_count: int
    unique_users: int
    unique_sessions: int
    avg_result_count: Optional[float]
    zero_result_rate_pct: Optional[float]
    clicks: int
    add_to_cart_events: int
    purchase_events: int
    converting_sessions: int
    conversion_rate_pct: Optional[float]


class ZeroResultQueryRow(BaseModel):
    query: str
    zero_result_count: int
    unique_users: int


class ReformulationPairRow(BaseModel):
    original_query: str
    reformulated_query: str
    occurrences: int


class ReformulationSummary(BaseModel):
    reformulation_events: int
    total_searches: int
    reformulation_rate_pct: Optional[float]
    pairs: List[ReformulationPairRow]
    conversion_with_reformulation_pct: Optional[float]
    conversion_without_reformulation_pct: Optional[float]


class ProductPerformanceRow(BaseModel):
    product_id: str
    title: str
    category: str
    price: float
    rating: Optional[float]
    availability: bool
    impressions: int
    clicks: int
    ctr_pct: Optional[float]
    purchases: int


class RootCauseReport(BaseModel):
    query: str
    search_count: int
    sessions: int
    avg_result_count: Optional[float]
    zero_result_count: int
    sessions_clicked: int
    sessions_added_to_cart: int
    sessions_purchased: int
    matching_catalog_products: int
    matching_catalog_available: int
    avg_matching_price: Optional[float]
    avg_matching_rating: Optional[float]
    shown_products: List[ProductPerformanceRow]
    observations: List[str]
    note: str = (
        "This report lists observed evidence only. It does not assert a "
        "root cause — see docs/root-cause-analysis.md for the "
        "investigative workflow this report supports."
    )

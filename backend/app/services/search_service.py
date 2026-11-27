import re
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.search_query import SearchQuery
from app.repositories.product_repository import get_product_by_id
from app.services.hybrid_retrieval_service import search_hybrid, get_filtered_candidates
from app.services.fallback_parser import parse_query_fallback, remaining_query
from app.services.query_understanding_service import understand_query
from app.services.user_profile_service import build_user_profile
from app.services.ranking_service import rank_candidates, apply_diversity, deduplicate
from app.services.experiment_service import apply_experiment
from app.services.reformulation_service import get_previous_search_query, is_reformulation
from app.schemas.search import (
    SearchRequest, SearchResponse, ProductResult, Pagination, SearchMetadata,
    ProductDetail, SearchFilters,
)
from app.search_config import SEARCH_VERSION_BY_MODE
from app.ranking_config import RANKING_VERSION


def process_query_text(raw_query: str) -> str:
    text = raw_query.lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s₹.\-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _merge_intent_into_filters(filters: SearchFilters, intent) -> SearchFilters:
    """Apply inferred constraints without overriding explicit request filters."""
    merged = filters.model_copy()
    if merged.category is None and intent.category:
        merged.category = intent.category
    if merged.subcategory is None and intent.subcategory:
        merged.subcategory = intent.subcategory
    if merged.brand is None and intent.brand:
        merged.brand = intent.brand
    if merged.color is None and intent.color:
        merged.color = intent.color
    if merged.fit is None and intent.fit:
        merged.fit = intent.fit
    if merged.size is None and intent.size:
        merged.size = intent.size
    if merged.occasion is None and intent.occasion:
        merged.occasion = intent.occasion
    if merged.gender is None and intent.gender:
        merged.gender = intent.gender
    if merged.material is None and intent.material:
        merged.material = intent.material
    if merged.style is None and intent.style:
        merged.style = intent.style
    if merged.season is None and intent.season:
        merged.season = intent.season
    if merged.price_min is None and intent.price_min is not None:
        merged.price_min = intent.price_min
    if merged.price_max is None and intent.price_max is not None:
        merged.price_max = intent.price_max
    if merged.discount_min is None and intent.discount is not None:
        merged.discount_min = intent.discount
    return merged


def run_search(session: Session, request: SearchRequest) -> SearchResponse:
    start = time.perf_counter()
    qu_latency_ms = None
    intent_dict = None
    parser_type = None
    effective_filters = request.filters
    experiment_variant = None

    if request.experiment_id:
        applied = apply_experiment(
            session, request.experiment_id, context="search",
            user_id=request.user_id, session_id=request.session_id,
        )
        if applied is not None:
            experiment_variant = applied.variant
            experiment_retrieval_mode = applied.config.get("retrieval_mode")
            if experiment_retrieval_mode:
                request = request.model_copy(update={"retrieval_mode": experiment_retrieval_mode})

    normalized_for_retrieval = process_query_text(request.query)
    qu_result = None

    retrieval_query = normalized_for_retrieval
    if request.query.strip():
        qu_start = time.perf_counter()
        if request.retrieval_mode == "baseline":
            qu_result = parse_query_fallback(session, request.query)
        else:
            qu_result = understand_query(session, request.query)
        qu_latency_ms = round((time.perf_counter() - qu_start) * 1000, 2)

        normalized_for_retrieval = qu_result.normalized_query
        intent_dict = qu_result.intent.model_dump(exclude_none=True)
        parser_type = qu_result.parser_type
        effective_filters = _merge_intent_into_filters(request.filters, qu_result.intent)
        retrieval_query = remaining_query(normalized_for_retrieval, qu_result.intent)
        if not retrieval_query and not intent_dict:
            retrieval_query = normalized_for_retrieval or request.query

    retrieval_start = time.perf_counter()
    ranking_latency_ms = None
    ranking_applied = False
    personalization_active = False

    if request.sort == "relevance":
        # Rank the full filtered candidate set before paginating.
        all_candidates = get_filtered_candidates(
            session, retrieval_query, effective_filters, request.retrieval_mode,
        )
        total = len(all_candidates)

        ranking_start = time.perf_counter()
        profile = build_user_profile(session, request.user_id)
        personalization_active = profile.has_sufficient_history and not profile.is_anonymous
        ranked = rank_candidates(session, all_candidates, profile, debug=request.debug)
        ranked = deduplicate(ranked)
        ranked = apply_diversity(ranked)
        ranking_latency_ms = round((time.perf_counter() - ranking_start) * 1000, 2)
        ranking_applied = True

        start_idx = (request.page - 1) * request.page_size
        results_with_meta = ranked[start_idx:start_idx + request.page_size]
    else:
        # Respect explicit sort orders without applying personalized ranking.
        results_with_meta, total = search_hybrid(
            session, retrieval_query, effective_filters,
            request.retrieval_mode, request.sort, request.page, request.page_size,
        )
    retrieval_latency_ms = round((time.perf_counter() - retrieval_start) * 1000, 2)

    results = [
        ProductResult(
            product_id=item["product"].product_id, brand=item["product"].brand,
            title=item["product"].title, category=item["product"].category,
            subcategory=item["product"].subcategory, color=item["product"].color,
            fit=item["product"].fit, price=float(item["product"].price),
            discount=(float(item["product"].discount)
                      if item["product"].discount is not None else None),
            rating=(float(item["product"].rating)
                    if item["product"].rating is not None else None),
            availability=item["product"].availability,
            image_url=item["product"].image_url,
            baseline_score=round(float(item.get("ranking_score", item["score"])), 4),
            retrieval_method=item["retrieval_method"],
            explanations=item.get("explanations", []),
            score_breakdown=(
                {k: round(v, 4) for k, v in item["score_breakdown"].items()}
                if request.debug and item.get("score_breakdown") else None
            ),
        )
        for item in results_with_meta
    ]

    total_pages = (total + request.page_size - 1) // request.page_size if total else 0
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    message = None
    if total == 0:
        message = (
            "No products matched your search. Try removing a filter or "
            "using a broader or different query."
        )

    search_version = SEARCH_VERSION_BY_MODE.get(request.retrieval_mode, "baseline_v1")

    _record_search_event(session, request, normalized_for_retrieval, search_version,
                          result_count=total, experiment_variant=experiment_variant)
    _persist_search_query(session, request, qu_result)

    return SearchResponse(
        query=request.query,
        results=results,
        pagination=Pagination(
            page=request.page, page_size=request.page_size,
            total_results=total, total_pages=total_pages,
        ),
        search_metadata=SearchMetadata(
            search_type=request.retrieval_mode, search_version=search_version,
            latency_ms=latency_ms, result_count=len(results),
            query_processed=normalized_for_retrieval,
            used_trigram_fallback=False,
            retrieval_mode=request.retrieval_mode,
            parser_type=parser_type,
            query_understanding_latency_ms=qu_latency_ms,
            retrieval_latency_ms=retrieval_latency_ms,
            ranking_applied=ranking_applied,
            ranking_version=RANKING_VERSION if ranking_applied else None,
            ranking_latency_ms=ranking_latency_ms,
            personalization_active=personalization_active,
            experiment_id=request.experiment_id if experiment_variant else None,
            experiment_variant=experiment_variant,
        ),
        message=message,
        intent=intent_dict if request.debug else None,
    )


def _record_search_event(session: Session, request: SearchRequest, processed_query: str,
                          search_version: str, result_count: int = None,
                          experiment_variant: str = None):
    """Record search activity without blocking the response."""
    if not request.query.strip():
        return
    session_id = request.session_id or str(uuid.uuid4())
    try:
        # Read the previous search before inserting the current event.
        previous_query = get_previous_search_query(session, session_id)

        event = Event(
            event_id=str(uuid.uuid4()),
            user_id=request.user_id,
            session_id=session_id,
            product_id=None,
            event_type="search",
            query=request.query,
            timestamp=datetime.now(timezone.utc),
            metadata_json={
                "processed_query": processed_query,
                "filters": request.filters.model_dump(),
                "sort": request.sort,
                "search_version": search_version,
                "retrieval_mode": request.retrieval_mode,
                "result_count": result_count,
                "zero_result": (result_count == 0) if result_count is not None else None,
                "experiment_id": request.experiment_id,
                "experiment_variant": experiment_variant,
            },
        )
        session.add(event)

        if previous_query and is_reformulation(previous_query, request.query):
            session.add(Event(
                event_id=str(uuid.uuid4()),
                user_id=request.user_id,
                session_id=session_id,
                product_id=None,
                event_type="query_reformulation",
                query=request.query,
                timestamp=datetime.now(timezone.utc),
                metadata_json={"previous_query": previous_query},
            ))

        session.commit()
    except Exception:
        session.rollback()


def _persist_search_query(session: Session, request: SearchRequest, qu_result):
    if not request.query.strip() or qu_result is None:
        return
    try:
        search_query = SearchQuery(
            search_id=str(uuid.uuid4()),
            user_id=request.user_id,
            session_id=request.session_id or str(uuid.uuid4()),
            raw_query=qu_result.raw_query,
            normalized_query=qu_result.normalized_query,
            extracted_attributes=qu_result.intent.model_dump(exclude_none=True),
            confidence=qu_result.confidence,
            prompt_version=qu_result.prompt_version,
            model=qu_result.model,
            latency_ms=(int(qu_result.latency_ms) if qu_result.latency_ms else None),
            input_tokens=qu_result.input_tokens,
            output_tokens=qu_result.output_tokens,
            parse_success=qu_result.parse_success,
        )
        session.add(search_query)
        session.commit()
    except Exception:
        session.rollback()


def get_product_detail(session: Session, product_id: str) -> ProductDetail | None:
    product = get_product_by_id(session, product_id)
    if product is None:
        return None
    return ProductDetail(
        product_id=product.product_id, brand=product.brand, title=product.title,
        description=product.description, category=product.category,
        subcategory=product.subcategory, color=product.color, fit=product.fit,
        size=product.size, material=product.material, occasion=product.occasion,
        style=product.style, gender=product.gender, season=product.season,
        price=float(product.price),
        discount=float(product.discount) if product.discount is not None else None,
        rating=float(product.rating) if product.rating is not None else None,
        availability=product.availability, image_url=product.image_url,
    )

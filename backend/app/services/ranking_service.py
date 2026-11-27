import math
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.event import Event
from app.ranking_config import (
    SEMANTIC_WEIGHT, PERSONALIZATION_WEIGHT, ENGAGEMENT_WEIGHT, QUALITY_WEIGHT,
    POPULARITY_WEIGHT, FRESHNESS_WEIGHT, MAX_PER_BRAND_PER_PAGE,
    MAX_PER_SUBCATEGORY_PER_PAGE, ENGAGEMENT_EVENT_WEIGHTS,
    FRESHNESS_HALF_LIFE_DAYS, RANKING_VERSION,
)
from app.services.user_profile_service import UserProfile


def _minmax(values: dict) -> dict:
    if not values:
        return {}
    lo, hi = min(values.values()), max(values.values())
    if hi == lo:
        return {k: 1.0 for k in values}
    return {k: (v - lo) / (hi - lo) for k, v in values.items()}


def _personal_preference_score(product: Product, profile: UserProfile) -> float:
    if profile.is_anonymous:
        return 0.0

    score = 0.0
    components = 0

    if profile.category_affinity:
        score += profile.category_affinity.get(product.category, 0.0)
        components += 1
    elif profile.declared_category:
        score += 1.0 if product.category == profile.declared_category else 0.0
        components += 1

    if profile.brand_affinity:
        score += profile.brand_affinity.get(product.brand, 0.0)
        components += 1
    elif profile.declared_brand:
        score += 1.0 if product.brand == profile.declared_brand else 0.0
        components += 1

    if profile.color_affinity:
        score += profile.color_affinity.get(product.color, 0.0)
        components += 1
    elif profile.declared_colors:
        score += 1.0 if product.color in profile.declared_colors else 0.0
        components += 1

    if profile.fit_affinity:
        score += profile.fit_affinity.get(product.fit, 0.0)
        components += 1
    elif profile.declared_fit:
        score += 1.0 if product.fit == profile.declared_fit else 0.0
        components += 1

    reference_price = profile.observed_price_point or profile.declared_average_price
    if reference_price and reference_price > 0:
        ratio = float(product.price) / reference_price
        price_closeness = max(0.0, 1.0 - abs(1.0 - ratio))
        score += price_closeness
        components += 1

    return score / components if components else 0.0


def _historical_engagement_score(product_id: str, engagement_counts: dict) -> float:
    return engagement_counts.get(product_id, 0.0)


def _quality_score(product: Product) -> float:
    if product.rating is None:
        return 0.5
    return (float(product.rating) - 1.0) / 4.0


def _freshness_score(product: Product, now: datetime) -> float:
    if product.created_at is None:
        return 0.5
    created = product.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (now - created).total_seconds() / 86400)
    return math.exp(-age_days * math.log(2) / FRESHNESS_HALF_LIFE_DAYS)


def _explanations_for(product: Product, features: dict, profile: UserProfile) -> list:
    reasons = []
    if not profile.is_anonymous:
        if profile.category_affinity.get(product.category, 0) > 0.5 or \
           product.category == profile.declared_category:
            reasons.append("Matches your preferred category")
        if profile.color_affinity.get(product.color, 0) > 0.5 or \
           product.color in (profile.declared_colors or []):
            reasons.append("Matches your preferred color")
        if features.get("personal_preference", 0) > 0.6:
            reasons.append("Fits your typical price range")
        if features.get("historical_engagement", 0) > 0.3:
            reasons.append("Similar to products you've engaged with")
    if features.get("popularity", 0) > 0.7:
        reasons.append("Popular among shoppers")
    if features.get("quality", 0) > 0.85:
        reasons.append("Highly rated")
    if features.get("semantic_relevance", 0) > 0.8:
        reasons.append("Highly relevant to your search")
    return reasons[:3]


def rank_candidates(session: Session, candidates: list, profile: UserProfile, debug: bool = False) -> list:
    if not candidates:
        return []

    product_ids = [c["product"].product_id for c in candidates]

    engagement_raw = {}
    if not profile.is_anonymous:
        rows = session.execute(
            select(Event.product_id, Event.event_type)
            .where(Event.user_id == profile.user_id, Event.product_id.in_(product_ids))
        ).all()
        for pid, event_type in rows:
            weight = ENGAGEMENT_EVENT_WEIGHTS.get(event_type, 0)
            engagement_raw[pid] = engagement_raw.get(pid, 0) + weight
    engagement_norm = _minmax(engagement_raw)

    from app.repositories.product_repository import _popularity_subquery
    pop_sq = _popularity_subquery()
    pop_rows = session.execute(
        select(pop_sq.c.product_id, pop_sq.c.popularity_score)
        .where(pop_sq.c.product_id.in_(product_ids))
    ).all()
    popularity_raw = {pid: float(score) for pid, score in pop_rows}
    popularity_norm = _minmax(popularity_raw)

    semantic_raw = {c["product"].product_id: c["score"] for c in candidates}
    semantic_norm = _minmax(semantic_raw)

    now = datetime.now(timezone.utc)
    results = []

    use_personalization = not profile.is_anonymous and profile.has_sufficient_history

    for c in candidates:
        product = c["product"]
        pid = product.product_id

        semantic_relevance = semantic_norm.get(pid, 0.0)
        personal_preference = _personal_preference_score(product, profile) if use_personalization else 0.0
        historical_engagement = engagement_norm.get(pid, 0.0) if use_personalization else 0.0
        quality = _quality_score(product)
        popularity = popularity_norm.get(pid, 0.0)
        freshness = _freshness_score(product, now)

        features = {
            "semantic_relevance": semantic_relevance,
            "personal_preference": personal_preference,
            "historical_engagement": historical_engagement,
            "quality": quality,
            "popularity": popularity,
            "freshness": freshness,
        }

        final_score = (
            SEMANTIC_WEIGHT * semantic_relevance
            + PERSONALIZATION_WEIGHT * personal_preference
            + ENGAGEMENT_WEIGHT * historical_engagement
            + QUALITY_WEIGHT * quality
            + POPULARITY_WEIGHT * popularity
            + FRESHNESS_WEIGHT * freshness
        )

        entry = dict(c)
        entry["ranking_score"] = final_score
        entry["explanations"] = _explanations_for(product, features, profile)
        if debug:
            entry["score_breakdown"] = {**features, "final_score": final_score}
        results.append(entry)

    results.sort(key=lambda r: (-r["ranking_score"], r["product"].product_id))
    return results


def apply_diversity(results: list) -> list:
    brand_counts = {}
    subcat_counts = {}
    accepted = []
    deferred = []

    for r in results:
        product = r["product"]
        brand = product.brand or "unknown"
        subcat = product.subcategory or "unknown"

        if (brand_counts.get(brand, 0) < MAX_PER_BRAND_PER_PAGE
                and subcat_counts.get(subcat, 0) < MAX_PER_SUBCATEGORY_PER_PAGE):
            accepted.append(r)
            brand_counts[brand] = brand_counts.get(brand, 0) + 1
            subcat_counts[subcat] = subcat_counts.get(subcat, 0) + 1
        else:
            deferred.append(r)

    return accepted + deferred


def deduplicate(results: list) -> list:
    seen = set()
    out = []
    for r in results:
        pid = r["product"].product_id
        if pid in seen:
            continue
        seen.add(pid)
        out.append(r)
    return out

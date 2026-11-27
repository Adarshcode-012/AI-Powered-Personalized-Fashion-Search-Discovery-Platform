from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.event import Event
from app.ranking_config import ENGAGEMENT_EVENT_WEIGHTS, COLD_START_MIN_INTERACTIONS


@dataclass
class UserProfile:
    user_id: str | None
    declared_category: str | None = None
    declared_brand: str | None = None
    declared_colors: list = field(default_factory=list)
    declared_fit: str | None = None
    declared_average_price: float | None = None

    category_affinity: dict = field(default_factory=dict)
    brand_affinity: dict = field(default_factory=dict)
    color_affinity: dict = field(default_factory=dict)
    fit_affinity: dict = field(default_factory=dict)
    observed_price_point: float | None = None

    interaction_count: int = 0

    @property
    def has_sufficient_history(self) -> bool:
        return self.interaction_count >= COLD_START_MIN_INTERACTIONS

    @property
    def is_anonymous(self) -> bool:
        return self.user_id is None


def _normalize_affinity(counter: Counter) -> dict:
    if not counter:
        return {}
    max_val = max(counter.values())
    if max_val == 0:
        return {}
    return {k: v / max_val for k, v in counter.items()}


def build_user_profile(session: Session, user_id) -> UserProfile:
    """Build a ranking profile with a cold-start fallback for unknown users."""
    if not user_id:
        return UserProfile(user_id=None)

    user = session.execute(
        select(User).where(User.user_id == user_id)
    ).scalar_one_or_none()

    if user is None:
        return UserProfile(user_id=None)

    profile = UserProfile(
        user_id=user_id,
        declared_category=user.preferred_category,
        declared_brand=user.preferred_brand,
        declared_colors=list(user.preferred_colors or []),
        declared_fit=user.preferred_fit,
        declared_average_price=(
            float(user.average_price) if user.average_price is not None else None
        ),
    )

    from app.models.product import Product

    rows = session.execute(
        select(Event.event_type, Product.category, Product.brand, Product.color,
               Product.fit, Product.price)
        .join(Product, Product.product_id == Event.product_id)
        .where(Event.user_id == user_id, Event.product_id.isnot(None))
    ).all()

    category_counter, brand_counter, color_counter, fit_counter = (
        Counter(), Counter(), Counter(), Counter()
    )
    prices = []
    interaction_count = 0

    for event_type, category, brand, color, fit, price in rows:
        weight = ENGAGEMENT_EVENT_WEIGHTS.get(event_type)
        if weight is None:
            continue
        interaction_count += 1
        if category:
            category_counter[category] += weight
        if brand:
            brand_counter[brand] += weight
        if color:
            color_counter[color] += weight
        if fit:
            fit_counter[fit] += weight
        if price is not None:
            prices.append(float(price))

    profile.category_affinity = _normalize_affinity(category_counter)
    profile.brand_affinity = _normalize_affinity(brand_counter)
    profile.color_affinity = _normalize_affinity(color_counter)
    profile.fit_affinity = _normalize_affinity(fit_counter)
    profile.interaction_count = interaction_count
    profile.observed_price_point = (sum(prices) / len(prices)) if prices else None

    return profile

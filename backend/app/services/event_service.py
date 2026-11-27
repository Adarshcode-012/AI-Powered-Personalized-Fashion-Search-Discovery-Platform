import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.product import Product
from app.models.user import User
from app.event_types import PRODUCT_SCOPED_EVENT_TYPES, QUERY_SCOPED_EVENT_TYPES
from app.services import user_profile_service


class EventValidationError(ValueError):
    pass


def record_event(session: Session, event_type: str, session_id: str,
                  user_id: Optional[str] = None, product_id: Optional[str] = None,
                  query: Optional[str] = None, metadata: Optional[dict] = None) -> Event:
    if event_type in PRODUCT_SCOPED_EVENT_TYPES and not product_id:
        raise EventValidationError(f"event_type '{event_type}' requires product_id.")
    if event_type in QUERY_SCOPED_EVENT_TYPES and not (query and query.strip()):
        raise EventValidationError(f"event_type '{event_type}' requires non-empty query.")

    if user_id:
        if session.execute(select(User.user_id).where(User.user_id == user_id)).first() is None:
            raise EventValidationError(f"Unknown user_id '{user_id}'.")
    if product_id:
        if session.execute(
            select(Product.product_id).where(Product.product_id == product_id)
        ).first() is None:
            raise EventValidationError(f"Unknown product_id '{product_id}'.")

    event = Event(
        event_id=str(uuid.uuid4()),
        user_id=user_id,
        session_id=session_id,
        product_id=product_id,
        event_type=event_type,
        query=query,
        timestamp=datetime.now(timezone.utc),
        metadata_json=metadata,
    )
    session.add(event)
    session.commit()
    return event


def get_wishlist(session: Session, user_id: str) -> list[dict]:
    """Derive current wishlist state from product toggle events."""
    rows = session.execute(text("""
        WITH ranked AS (
          SELECT product_id, metadata, timestamp,
                 row_number() OVER (PARTITION BY product_id ORDER BY timestamp DESC) AS rn
          FROM events
          WHERE user_id = :user_id AND event_type = 'wishlist' AND product_id IS NOT NULL
        )
        SELECT r.product_id, r.timestamp,
               coalesce(r.metadata->>'action', 'add') AS action,
               p.title, p.brand, p.subcategory, p.color, p.price, p.image_url
        FROM ranked r
        JOIN products p ON p.product_id = r.product_id
        WHERE r.rn = 1
        ORDER BY r.timestamp DESC
    """), {"user_id": user_id}).mappings().all()

    return [
        {
            "product_id": r["product_id"], "title": r["title"], "brand": r["brand"] or "",
            "subcategory": r["subcategory"], "color": r["color"],
            "price": float(r["price"]), "image_url": r["image_url"],
            "added_at": r["timestamp"].isoformat(),
        }
        for r in rows if r["action"] == "add"
    ]


def get_profile(session: Session, user_id: str) -> dict:
    user_exists = session.execute(
        select(User.user_id).where(User.user_id == user_id)
    ).first() is not None

    profile = user_profile_service.build_user_profile(session, user_id if user_exists else None)
    return {
        "user_id": user_id,
        "exists": user_exists,
        "declared_category": profile.declared_category,
        "declared_brand": profile.declared_brand,
        "declared_colors": profile.declared_colors,
        "declared_fit": profile.declared_fit,
        "declared_average_price": profile.declared_average_price,
        "category_affinity": profile.category_affinity,
        "brand_affinity": profile.brand_affinity,
        "color_affinity": profile.color_affinity,
        "fit_affinity": profile.fit_affinity,
        "observed_price_point": profile.observed_price_point,
        "interaction_count": profile.interaction_count,
        "has_sufficient_history": profile.has_sufficient_history,
    }

from collections import Counter

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.event import Event
from app.services.experiment_service import apply_experiment

MAX_SUGGESTIONS = 6


def _query_texts_matching_prefix(session: Session, prefix: str, user_id=None, session_id=None):
    stmt = select(Event.query).where(
        Event.event_type == "search",
        Event.query.isnot(None),
        func.lower(Event.query).like(f"{prefix.lower()}%"),
    )
    if user_id:
        stmt = stmt.where(Event.user_id == user_id)
    if session_id:
        stmt = stmt.where(Event.session_id == session_id)
    rows = session.execute(stmt).all()
    return [r[0] for r in rows]


def get_suggestions(session: Session, prefix: str, user_id=None, session_id=None,
                     experiment_id: str = None) -> dict:
    prefix = (prefix or "").strip()
    if not prefix:
        return {"suggestions": [], "source": "none"}

    experiment_variant = None
    personalization_allowed = True
    if experiment_id:
        applied = apply_experiment(
            session, experiment_id, context="typeahead",
            user_id=user_id, session_id=session_id,
        )
        if applied is not None:
            experiment_variant = applied.variant
            personalization_allowed = applied.config.get("personalized", True)

    if user_id and personalization_allowed:
        personal_queries = _query_texts_matching_prefix(session, prefix, user_id=user_id)
        if personal_queries:
            ranked = [q for q, _ in Counter(personal_queries).most_common(MAX_SUGGESTIONS)]
            return {"suggestions": ranked, "source": "personalized",
                    "experiment_id": experiment_id, "experiment_variant": experiment_variant}

    if session_id and personalization_allowed:
        session_queries = _query_texts_matching_prefix(session, prefix, session_id=session_id)
        if session_queries:
            ranked = [q for q, _ in Counter(session_queries).most_common(MAX_SUGGESTIONS)]
            return {"suggestions": ranked, "source": "session",
                    "experiment_id": experiment_id, "experiment_variant": experiment_variant}

    all_queries = _query_texts_matching_prefix(session, prefix)
    if all_queries:
        ranked = [q for q, _ in Counter(all_queries).most_common(MAX_SUGGESTIONS)]
        return {"suggestions": ranked, "source": "popular",
                "experiment_id": experiment_id, "experiment_variant": experiment_variant}

    return {"suggestions": [], "source": "global"}

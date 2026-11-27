from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.event import Event

_STOPWORDS = {
    "a", "an", "the", "for", "with", "under", "over", "in", "on", "of",
    "to", "and", "or", "below", "above", "near",
}


def _significant_tokens(query: str) -> set:
    return {
        tok for tok in query.lower().split()
        if tok not in _STOPWORDS and len(tok) > 1
    }


def is_reformulation(previous_query: str, new_query: str) -> bool:
    if previous_query.strip().lower() == new_query.strip().lower():
        return False
    prev_tokens = _significant_tokens(previous_query)
    new_tokens = _significant_tokens(new_query)
    return len(prev_tokens & new_tokens) > 0


def get_previous_search_query(session: Session, session_id: str) -> str | None:
    """Find the most recent prior search query in the current session."""
    row = session.execute(
        select(Event.query)
        .where(Event.session_id == session_id, Event.event_type == "search",
               Event.query.isnot(None))
        .order_by(Event.timestamp.desc())
        .limit(1)
    ).first()
    return row[0] if row else None

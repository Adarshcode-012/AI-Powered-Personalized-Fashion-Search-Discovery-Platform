import os
import sys
import uuid
from pathlib import Path
from datetime import datetime, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)


def _postgres_reachable():
    try:
        engine = sa.create_engine(ADMIN_DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _postgres_reachable(), reason="PostgreSQL not reachable.")


@pytest.fixture(autouse=True)
def _db_env():
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432/stylesearch",
    )


@pytest.fixture
def session():
    from app.db import SessionLocal
    s = SessionLocal()
    yield s
    s.close()


def _seed_search_event(session, query, user_id=None, session_id=None):
    from app.models.event import Event
    event = Event(
        event_id=str(uuid.uuid4()), user_id=user_id,
        session_id=session_id or str(uuid.uuid4()), product_id=None,
        event_type="search", query=query, timestamp=datetime.now(timezone.utc),
        metadata_json={},
    )
    session.add(event)
    session.commit()
    return event


class TestTypeahead:
    def test_empty_prefix_returns_no_suggestions(self, session):
        from app.services.typeahead_service import get_suggestions
        result = get_suggestions(session, "")
        assert result["suggestions"] == []
        assert result["source"] == "none"

    def test_nonsense_prefix_falls_through_to_global(self, session):
        from app.services.typeahead_service import get_suggestions
        result = get_suggestions(session, "zzqxwnonexistentprefix12345")
        assert result["suggestions"] == []
        assert result["source"] == "global"

    def test_personalized_tier_used_when_user_has_matching_history(self, session):
        from app.services.typeahead_service import get_suggestions
        marker = f"testquery{uuid.uuid4().hex[:8]}"
        _seed_search_event(session, f"{marker} shirt", user_id="U001")

        result = get_suggestions(session, marker, user_id="U001")
        assert result["source"] == "personalized"
        assert any(marker in s for s in result["suggestions"])

    def test_session_tier_used_for_anonymous_user_with_session_history(self, session):
        from app.services.typeahead_service import get_suggestions
        marker = f"testquery{uuid.uuid4().hex[:8]}"
        sess_id = str(uuid.uuid4())
        _seed_search_event(session, f"{marker} dress", session_id=sess_id)

        result = get_suggestions(session, marker, session_id=sess_id)
        assert result["source"] == "session"

    def test_popular_tier_used_when_no_personal_or_session_history(self, session):
        from app.services.typeahead_service import get_suggestions
        marker = f"testquery{uuid.uuid4().hex[:8]}"
        _seed_search_event(session, f"{marker} jeans")

        result = get_suggestions(session, marker, user_id="U999_NO_HISTORY",
                                  session_id=str(uuid.uuid4()))
        assert result["source"] == "popular"

    def test_suggestions_never_exceed_max(self, session):
        from app.services.typeahead_service import get_suggestions, MAX_SUGGESTIONS
        marker = f"testquery{uuid.uuid4().hex[:8]}"
        for i in range(MAX_SUGGESTIONS + 5):
            _seed_search_event(session, f"{marker} variant {i}")
        result = get_suggestions(session, marker)
        assert len(result["suggestions"]) <= MAX_SUGGESTIONS

    def test_suggestions_are_real_past_queries_not_fabricated(self, session):
        from app.services.typeahead_service import get_suggestions
        marker = f"testquery{uuid.uuid4().hex[:8]}"
        real_query = f"{marker} exact real query text"
        _seed_search_event(session, real_query)

        result = get_suggestions(session, marker)
        assert all(s == real_query for s in result["suggestions"])

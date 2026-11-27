import os
import sys
from pathlib import Path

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


from app.services.query_normalization import normalize_query  # noqa: E402


class TestNormalization:

    def test_tees_normalizes_to_plural_canonical_category(self):
        assert normalize_query("white tees under 2k") == "white t-shirts under 2000"

    def test_singular_shirt_normalizes_to_plural(self):
        assert "shirts" in normalize_query("black shirt")

    def test_k_notation_expands(self):
        assert "2000" in normalize_query("under 2k")

    def test_rupee_symbol_and_comma_grouping(self):
        assert normalize_query("below ₹2,000") == "below 2000"

    def test_party_wear_phrase_collapses_to_party(self):
        assert normalize_query("party wear dress") == "party dresses"

    def test_whitespace_and_case_normalized(self):
        assert normalize_query("  BLACK   Sneaker  ") == "black sneakers"

    def test_idempotent(self):
        once = normalize_query("white tees under 2k")
        twice = normalize_query(once)
        assert once == twice


@pytest.mark.skipif(not _postgres_reachable(), reason="PostgreSQL not reachable.")
class TestFallbackParser:

    @pytest.fixture(autouse=True)
    def setup(self):
        os.environ.setdefault(
            "DATABASE_URL",
            "postgresql+psycopg2://postgres:postgres@localhost:5432/stylesearch",
        )
        from app.db import SessionLocal
        from app.services.fallback_parser import refresh_vocabulary_cache
        refresh_vocabulary_cache()
        self.session = SessionLocal()
        yield
        self.session.close()

    def test_extracts_color_fit_price(self):
        from app.services.fallback_parser import parse_query_fallback
        result = parse_query_fallback(self.session, "black oversized shirt under 1500")
        assert result.intent.color == "black"
        assert result.intent.fit == "oversized"
        assert result.intent.price_max == 1500.0
        assert result.parser_type == "fallback"

    def test_confidence_is_capped(self):
        from app.services.fallback_parser import parse_query_fallback, FALLBACK_MAX_CONFIDENCE
        result = parse_query_fallback(self.session, "black shirt")
        assert result.confidence <= FALLBACK_MAX_CONFIDENCE

    def test_contradictory_price_bounds_dropped_with_warning(self):
        from app.services.fallback_parser import parse_query_fallback
        result = parse_query_fallback(self.session, "shirt under 1000 above 5000")
        assert result.intent.price_min is None
        assert result.intent.price_max is None
        assert any("contradictory" in w.lower() for w in result.warnings)

    def test_unsupported_attribute_returns_null_not_guessed(self):
        from app.services.fallback_parser import parse_query_fallback
        result = parse_query_fallback(self.session, "purple shirt")
        assert result.intent.color is None
        assert result.intent.category == "shirts"

    def test_never_fabricates_unstated_attributes(self):
        from app.services.fallback_parser import parse_query_fallback
        result = parse_query_fallback(self.session, "black shirt")
        assert result.intent.occasion is None
        assert result.intent.style is None
        assert result.intent.material is None

    def test_gibberish_query_has_low_confidence_and_empty_intent(self):
        from app.services.fallback_parser import parse_query_fallback
        result = parse_query_fallback(self.session, "asdfghjkl")
        assert result.confidence < 0.5
        assert result.intent.model_dump(exclude_none=True) == {}

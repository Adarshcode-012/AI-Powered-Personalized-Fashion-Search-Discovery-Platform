import os
import sys
from pathlib import Path
from unittest.mock import patch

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


class TestLLMReliability:
    def test_missing_api_key_raises_llm_parser_unavailable(self):
        from app.services.llm_parser import parse_query_llm, LLMParserUnavailable
        with patch("app.services.llm_parser.ANTHROPIC_API_KEY", ""):
            with pytest.raises(LLMParserUnavailable):
                parse_query_llm("black shirt")

    def test_network_failure_raises_llm_parser_unavailable(self):
        import requests
        from app.services.llm_parser import parse_query_llm, LLMParserUnavailable
        with patch("app.services.llm_parser.ANTHROPIC_API_KEY", "fake-key-for-test"), \
             patch("app.services.llm_parser.requests.post", side_effect=requests.Timeout("timed out")):
            with pytest.raises(LLMParserUnavailable):
                parse_query_llm("black shirt")

    def test_malformed_json_output_raises_llm_parser_unavailable(self):
        from app.services.llm_parser import parse_query_llm, LLMParserUnavailable

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"content": [{"type": "text", "text": "not valid json {{{"}], "usage": {}}

        with patch("app.services.llm_parser.ANTHROPIC_API_KEY", "fake-key-for-test"), \
             patch("app.services.llm_parser.requests.post", return_value=FakeResponse()):
            with pytest.raises(LLMParserUnavailable):
                parse_query_llm("black shirt")

    def test_understand_query_falls_back_when_llm_unavailable(self):
        from app.db import SessionLocal
        from app.services.query_understanding_service import understand_query
        from app.services.llm_parser import LLMParserUnavailable

        session = SessionLocal()
        with patch(
            "app.services.query_understanding_service.parse_query_llm",
            side_effect=LLMParserUnavailable("simulated outage"),
        ):
            result = understand_query(session, "black oversized shirt under 1500")
        session.close()

        assert result.parser_type == "fallback"
        assert result.intent.color == "black"
        assert any("unavailable" in w.lower() for w in result.warnings)

    def test_understand_query_uses_llm_when_available(self):
        from app.db import SessionLocal
        from app.schemas.query_intent import QueryUnderstandingResult, QueryIntent

        fake_result = QueryUnderstandingResult(
            raw_query="black shirt", normalized_query="black shirt",
            intent=QueryIntent(category="shirts", color="black"),
            parser_type="llm", parser_version="query_parser_v1", confidence=0.85,
            model="claude-haiku-4-5-20251001",
        )
        session = SessionLocal()
        with patch(
            "app.services.query_understanding_service.parse_query_llm",
            return_value=fake_result,
        ):
            from app.services.query_understanding_service import understand_query
            result = understand_query(session, "black shirt")
        session.close()

        assert result.parser_type == "llm"
        assert result.intent.category == "shirts"


class TestHybridRetrieval:
    @pytest.fixture(autouse=True)
    def setup(self):
        from app.db import SessionLocal
        self.session = SessionLocal()
        yield
        self.session.close()

    def test_baseline_mode_never_touches_semantic_retrieval(self):
        from app.services.hybrid_retrieval_service import search_hybrid
        from app.schemas.search import SearchFilters

        results, total = search_hybrid(
            self.session, "black sneakers", SearchFilters(), "baseline", "relevance", 1, 10,
        )
        methods = {r["retrieval_method"] for r in results}
        assert methods.issubset({"lexical", "lexical_trigram_fallback", "browse"})

    def test_ai_mode_returns_semantic_only_candidates(self):
        from app.services.hybrid_retrieval_service import search_hybrid
        from app.schemas.search import SearchFilters

        results, total = search_hybrid(
            self.session, "black sneakers", SearchFilters(), "ai", "relevance", 1, 10,
        )
        assert total > 0
        assert all(r["retrieval_method"] == "semantic" for r in results)

    def test_hybrid_mode_merges_both_candidate_sets(self):
        from app.services.hybrid_retrieval_service import search_hybrid
        from app.schemas.search import SearchFilters

        results, total = search_hybrid(
            self.session, "black sneakers", SearchFilters(), "hybrid", "relevance", 1, 20,
        )
        methods = {r["retrieval_method"] for r in results}
        assert "hybrid" in methods

    def test_hard_filters_enforced_even_with_high_semantic_similarity(self):
        from app.services.hybrid_retrieval_service import search_hybrid
        from app.schemas.search import SearchFilters

        results, total = search_hybrid(
            self.session, "black sneakers", SearchFilters(price_max=100),
            "hybrid", "relevance", 1, 20,
        )
        assert all(float(r["product"].price) <= 100 for r in results)

    def test_out_of_vocabulary_query_does_not_crash(self):
        from app.services.hybrid_retrieval_service import search_hybrid
        from app.schemas.search import SearchFilters

        results, total = search_hybrid(
            self.session, "zzqxw nonexistent gibberish term",
            SearchFilters(), "ai", "relevance", 1, 10,
        )
        assert isinstance(total, int)
        for r in results:
            assert r["score"] == r["score"]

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


class TestUserProfile:
    def test_declared_and_observed_preferences_both_present_for_active_demo_user(self, session):
        from app.services.user_profile_service import build_user_profile
        profile = build_user_profile(session, "U001")
        assert profile.declared_category == "hoodies"
        assert profile.interaction_count > 0
        assert profile.has_sufficient_history

    def test_zero_history_demo_user_is_cold_start(self, session):
        from app.services.user_profile_service import build_user_profile
        profile = build_user_profile(session, "U005")
        assert profile.interaction_count == 0
        assert not profile.has_sufficient_history
        assert not profile.is_anonymous

    def test_anonymous_user_id_none(self, session):
        from app.services.user_profile_service import build_user_profile
        profile = build_user_profile(session, None)
        assert profile.is_anonymous
        assert not profile.has_sufficient_history

    def test_unknown_user_id_treated_as_anonymous(self, session):
        from app.services.user_profile_service import build_user_profile
        profile = build_user_profile(session, "DOES_NOT_EXIST")
        assert profile.is_anonymous


class TestRankingFeaturesAndOrder:
    def test_ranking_order_is_deterministic(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U001")

        r1 = rank_candidates(session, candidates, profile)
        r2 = rank_candidates(session, candidates, profile)
        ids1 = [r["product"].product_id for r in r1]
        ids2 = [r["product"].product_id for r in r2]
        assert ids1 == ids2

    def test_ranking_score_matches_manual_weighted_sum(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters
        from app.ranking_config import (
            SEMANTIC_WEIGHT, PERSONALIZATION_WEIGHT, ENGAGEMENT_WEIGHT,
            QUALITY_WEIGHT, POPULARITY_WEIGHT, FRESHNESS_WEIGHT,
        )

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U001")
        ranked = rank_candidates(session, candidates, profile, debug=True)

        top = ranked[0]
        breakdown = top["score_breakdown"]
        manual = (
            SEMANTIC_WEIGHT * breakdown["semantic_relevance"]
            + PERSONALIZATION_WEIGHT * breakdown["personal_preference"]
            + ENGAGEMENT_WEIGHT * breakdown["historical_engagement"]
            + QUALITY_WEIGHT * breakdown["quality"]
            + POPULARITY_WEIGHT * breakdown["popularity"]
            + FRESHNESS_WEIGHT * breakdown["freshness"]
        )
        assert abs(manual - breakdown["final_score"]) < 1e-9
        assert abs(top["ranking_score"] - breakdown["final_score"]) < 1e-9

    def test_results_sorted_descending_by_ranking_score(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U001")
        ranked = rank_candidates(session, candidates, profile)
        scores = [r["ranking_score"] for r in ranked]
        assert scores == sorted(scores, reverse=True)


class TestColdStart:
    def test_zero_history_user_gets_no_personalization_component(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U005")
        ranked = rank_candidates(session, candidates, profile, debug=True)
        assert all(r["score_breakdown"]["personal_preference"] == 0.0 for r in ranked)
        assert all(r["score_breakdown"]["historical_engagement"] == 0.0 for r in ranked)

    def test_zero_history_user_still_gets_ranked_results(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U005")
        ranked = rank_candidates(session, candidates, profile)
        assert len(ranked) > 0
        assert ranked[0]["ranking_score"] > 0

    def test_active_user_gets_personalization_applied(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U001")
        ranked = rank_candidates(session, candidates, profile, debug=True)
        assert any(r["score_breakdown"]["personal_preference"] > 0 for r in ranked)


class TestHardConstraints:
    def test_ranking_never_reintroduces_filtered_out_products(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        filters = SearchFilters(price_max=1500)
        candidates = get_filtered_candidates(session, "hoodie", filters, "hybrid")
        profile = build_user_profile(session, "U002")
        ranked = rank_candidates(session, candidates, profile)
        assert all(float(r["product"].price) <= 1500 for r in ranked)


class TestDiversity:
    def test_diversity_preserves_all_candidates_none_dropped(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates, apply_diversity
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, None)
        ranked = rank_candidates(session, candidates, profile)
        diversified = apply_diversity(ranked)
        assert len(diversified) == len(ranked)

    def test_diversity_reduces_or_preserves_top_brand_concentration(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates, apply_diversity
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters
        from collections import Counter

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, None)
        ranked = rank_candidates(session, candidates, profile)
        diversified = apply_diversity(ranked)

        before = Counter(r["product"].brand for r in ranked[:10])
        after = Counter(r["product"].brand for r in diversified[:10])
        assert max(after.values()) <= max(before.values())


class TestDeduplication:
    def test_deduplicate_removes_repeated_product_ids(self, session):
        from app.services.ranking_service import deduplicate
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, None)
        ranked = rank_candidates(session, candidates, profile)
        with_dupe = ranked + [ranked[0]]
        deduped = deduplicate(with_dupe)
        ids = [r["product"].product_id for r in deduped]
        assert len(ids) == len(set(ids))


class TestExplanations:
    def test_explanations_only_reference_real_features(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, "U001")
        ranked = rank_candidates(session, candidates, profile, debug=True)

        for r in ranked[:10]:
            breakdown = r["score_breakdown"]
            for explanation in r["explanations"]:
                if explanation == "Highly rated":
                    assert breakdown["quality"] > 0.85
                elif explanation == "Popular among shoppers":
                    assert breakdown["popularity"] > 0.7
                elif explanation == "Highly relevant to your search":
                    assert breakdown["semantic_relevance"] > 0.8

    def test_anonymous_user_never_gets_personalization_explanations(self, session):
        from app.services.hybrid_retrieval_service import get_filtered_candidates
        from app.services.ranking_service import rank_candidates
        from app.services.user_profile_service import build_user_profile
        from app.schemas.search import SearchFilters

        candidates = get_filtered_candidates(session, "hoodie", SearchFilters(), "hybrid")
        profile = build_user_profile(session, None)
        ranked = rank_candidates(session, candidates, profile)
        personalization_phrases = {
            "Matches your preferred category", "Matches your preferred color",
            "Fits your typical price range", "Similar to products you've engaged with",
        }
        for r in ranked:
            assert not (set(r["explanations"]) & personalization_phrases)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.reformulation_service import is_reformulation  # noqa: E402


def test_shared_significant_token_is_a_reformulation():
    assert is_reformulation("black shirt", "black oversized shirt") is True


def test_no_shared_token_is_not_a_reformulation():
    assert is_reformulation("black shirt", "running shoes") is False


def test_identical_query_is_not_a_reformulation():
    assert is_reformulation("black shirt", "black shirt") is False


def test_identical_query_different_case_is_not_a_reformulation():
    assert is_reformulation("Black Shirt", "black shirt") is False


def test_stopword_only_overlap_is_not_a_reformulation():
    assert is_reformulation("shirt for the office", "shoes for the gym") is False


def test_price_refinement_is_a_reformulation():
    assert is_reformulation("party dress", "party dress under 2000") is True


def test_brand_only_overlap_counts():
    assert is_reformulation("Nike running shoes", "Nike sneakers") is True


def test_empty_previous_query_handled():
    assert is_reformulation("", "black shirt") is False

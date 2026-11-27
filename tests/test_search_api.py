import os
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

TEST_DB_NAME = "stylesearch_api_test"
ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)
TEST_DATABASE_URL = os.environ.get(
    "TEST_API_DATABASE_URL",
    f"postgresql+psycopg2://postgres:postgres@localhost:5432/{TEST_DB_NAME}",
)


def _postgres_reachable():
    try:
        engine = sa.create_engine(ADMIN_DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _postgres_reachable(),
    reason="PostgreSQL not reachable.",
)

TEST_PRODUCTS = [
    ("T001", "TestBrand", "shirts", "Oxford Shirt", "TestBrand Black Oxford Shirt",
     "A black oxford shirt made from cotton, suited for formal occasions.",
     "black", "regular", "M", "cotton", "formal", "classic", "men", "all-season",
     1200.00, 10, 4.5, True, "http://example.com/t001.jpg"),
    ("T002", "TestBrand", "shirts", "Flannel Shirt", "TestBrand Blue Flannel Shirt",
     "A blue flannel shirt, casual style.",
     "blue", "regular", "M", "cotton", "casual", "classic", "men", "winter",
     1600.00, 0, 4.0, True, "http://example.com/t002.jpg"),
    ("T003", "TestBrand", "sneakers", "Running Sneakers", "TestBrand White Running Sneakers",
     "White running sneakers, great for sport.",
     "white", "regular", "9", "mesh", "sportswear", "athleisure", "unisex", "summer",
     3000.00, 20, 4.8, True, "http://example.com/t003.jpg"),
    ("T004", "TestBrand", "sneakers", "Court Sneakers", "TestBrand Black Court Sneakers",
     "Black court sneakers.",
     "black", "regular", "9", "mesh", "casual", "streetwear", "unisex", "summer",
     3500.00, 0, 3.5, False, "http://example.com/t004.jpg"),
    ("T005", "TestBrand", "jeans", "Slim Jeans", "TestBrand Navy Slim Jeans",
     "Navy slim fit jeans.",
     "navy", "slim", "32", "denim", "casual", "classic", "men", "all-season",
     2000.00, 15, 4.2, True, "http://example.com/t005.jpg"),
]


@pytest.fixture(scope="module")
def client():
    admin_engine = sa.create_engine(ADMIN_DATABASE_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))
        conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))

    env = dict(os.environ)
    env["DATABASE_URL"] = TEST_DATABASE_URL
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND), env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, f"migrations failed:\n{result.stdout}\n{result.stderr}"

    test_engine = sa.create_engine(TEST_DATABASE_URL, future=True)
    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)

    with test_engine.begin() as conn:
        for row in TEST_PRODUCTS:
            conn.execute(text("""
                INSERT INTO products (product_id, brand, category, subcategory, title,
                    description, color, fit, size, material, occasion, style, gender,
                    season, price, discount, rating, availability, image_url)
                VALUES (:product_id, :brand, :category, :subcategory, :title,
                    :description, :color, :fit, :size, :material, :occasion, :style,
                    :gender, :season, :price, :discount, :rating, :availability, :image_url)
            """), dict(zip(
                ["product_id", "brand", "category", "subcategory", "title",
                 "description", "color", "fit", "size", "material", "occasion",
                 "style", "gender", "season", "price", "discount", "rating",
                 "availability", "image_url"], row)))
        conn.execute(text(
            "INSERT INTO users (user_id) VALUES ('TESTU1') ON CONFLICT DO NOTHING"
        ))

    sys.path.insert(0, str(BACKEND))
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")

    from app.main import app
    from app.db import get_session

    def override_get_session():
        session = TestSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as c:
        yield c

    test_engine.dispose()
    from app.db import engine as app_engine
    app_engine.dispose()
    # Dispose database connections before dropping the test database.
    with admin_engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))



def test_search_valid_query_returns_relevant_result(client):
    resp = client.post("/search", json={"query": "black oxford shirt"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["results"][0]["product_id"] == "T001"
    assert data["search_metadata"]["search_type"] == "baseline"
    assert data["search_metadata"]["search_version"] == "baseline_v1"
    assert data["search_metadata"]["latency_ms"] > 0


def test_exact_title_match_outranks_weaker_match(client):
    resp = client.post("/search", json={"query": "sneakers"})
    data = resp.json()
    ids = [r["product_id"] for r in data["results"]]
    assert "T003" in ids and "T004" not in ids


def test_empty_query_does_not_error(client):
    resp = client.post("/search", json={"query": ""})
    assert resp.status_code == 200
    assert resp.json()["pagination"]["total_results"] >= 0


def test_whitespace_only_query_treated_as_empty(client):
    resp = client.post("/search", json={"query": "   "})
    assert resp.status_code == 200


def test_zero_results_has_message(client):
    resp = client.post("/search", json={"query": "purple leather astronaut shoes"})
    data = resp.json()
    assert data["pagination"]["total_results"] == 0
    assert data["message"] is not None


def test_very_long_query_is_rejected_by_length_bound(client):
    resp = client.post("/search", json={"query": "shirt " * 100})
    assert resp.status_code == 422

    resp_ok = client.post("/search", json={"query": "shirt " * 50})
    assert resp_ok.status_code == 200


def test_special_characters_do_not_break_search(client):
    resp = client.post("/search", json={"query": "shirt!!@@## $$ 1500?"})
    assert resp.status_code == 200


def test_brand_only_query(client):
    resp = client.post("/search", json={"query": "TestBrand"})
    assert resp.status_code == 200
    assert resp.json()["pagination"]["total_results"] > 0


def test_category_only_query(client):
    resp = client.post("/search", json={"query": "jeans"})
    data = resp.json()
    assert any(r["product_id"] == "T005" for r in data["results"])



def test_pagination_page_size_respected(client):
    resp = client.post("/search", json={"query": "", "page_size": 2})
    data = resp.json()
    assert len(data["results"]) <= 2
    assert data["pagination"]["page_size"] == 2


def test_pagination_invalid_page_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "page": 0})
    assert resp.status_code == 422


def test_pagination_invalid_page_size_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "page_size": 99999})
    assert resp.status_code == 422



def test_sort_price_asc(client):
    resp = client.post("/search", json={"query": "", "sort": "price_asc", "page_size": 10})
    prices = [r["price"] for r in resp.json()["results"]]
    assert prices == sorted(prices)


def test_sort_price_desc(client):
    resp = client.post("/search", json={"query": "", "sort": "price_desc", "page_size": 10})
    prices = [r["price"] for r in resp.json()["results"]]
    assert prices == sorted(prices, reverse=True)


def test_invalid_sort_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "sort": "nonsense"})
    assert resp.status_code == 422



def test_filter_category(client):
    resp = client.post("/search", json={"query": "", "filters": {"category": "jeans"}})
    data = resp.json()
    assert all(r["category"] == "jeans" for r in data["results"])


def test_filter_brand(client):
    resp = client.post("/search", json={"query": "", "filters": {"brand": "TestBrand"}})
    data = resp.json()
    assert all(r["brand"] == "TestBrand" for r in data["results"])


def test_filter_color(client):
    resp = client.post("/search", json={"query": "", "filters": {"color": "black"}})
    data = resp.json()
    assert all(r["color"] == "black" for r in data["results"])


def test_filter_availability_default_excludes_unavailable(client):
    resp = client.post("/search", json={"query": "", "filters": {}})
    ids = [r["product_id"] for r in resp.json()["results"]]
    assert "T004" not in ids


def test_filter_availability_can_be_disabled(client):
    resp = client.post("/search", json={
        "query": "", "filters": {"availability_only": False}, "page_size": 20
    })
    ids = [r["product_id"] for r in resp.json()["results"]]
    assert "T004" in ids


def test_filters_combine_with_and_semantics(client):
    resp = client.post("/search", json={
        "query": "", "filters": {"category": "shirts", "color": "black"}
    })
    data = resp.json()
    for r in data["results"]:
        assert r["category"] == "shirts" and r["color"] == "black"
    ids = [r["product_id"] for r in data["results"]]
    assert "T002" not in ids



def test_price_max_filter(client):
    resp = client.post("/search", json={"query": "", "filters": {"price_max": 1500}})
    data = resp.json()
    assert all(r["price"] <= 1500 for r in data["results"])


def test_price_min_filter(client):
    resp = client.post("/search", json={"query": "", "filters": {"price_min": 2500}})
    data = resp.json()
    assert all(r["price"] >= 2500 for r in data["results"])


def test_price_min_max_combination(client):
    resp = client.post("/search", json={
        "query": "", "filters": {"price_min": 1000, "price_max": 2000}
    })
    data = resp.json()
    assert all(1000 <= r["price"] <= 2000 for r in data["results"])


def test_invalid_negative_price_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "filters": {"price_min": -5}})
    assert resp.status_code == 422


def test_contradictory_price_filters_rejected(client):
    resp = client.post("/search", json={
        "query": "shirt", "filters": {"price_min": 5000, "price_max": 1000}
    })
    assert resp.status_code == 422


def test_invalid_discount_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "filters": {"discount_min": 150}})
    assert resp.status_code == 422



def test_get_product_valid_id(client):
    resp = client.get("/products/T001")
    assert resp.status_code == 200
    data = resp.json()
    assert data["product_id"] == "T001"
    assert data["title"] == "TestBrand Black Oxford Shirt"


def test_get_product_invalid_id_returns_404(client):
    resp = client.get("/products/DOES_NOT_EXIST")
    assert resp.status_code == 404
    assert "detail" in resp.json()



def test_search_is_deterministic_across_repeated_calls(client):
    r1 = client.post("/search", json={"query": "shirt", "sort": "relevance"})
    r2 = client.post("/search", json={"query": "shirt", "sort": "relevance"})
    ids1 = [r["product_id"] for r in r1.json()["results"]]
    ids2 = [r["product_id"] for r in r2.json()["results"]]
    assert ids1 == ids2



def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"



def test_default_retrieval_mode_is_baseline_for_backward_compatibility(client):
    resp = client.post("/search", json={"query": "black oxford shirt"})
    data = resp.json()
    assert data["search_metadata"]["retrieval_mode"] == "baseline"
    assert data["search_metadata"]["search_version"] == "baseline_v1"


def test_invalid_retrieval_mode_rejected(client):
    resp = client.post("/search", json={"query": "shirt", "retrieval_mode": "nonsense"})
    assert resp.status_code == 422


def test_ai_mode_does_not_error_and_returns_metadata(client):
    resp = client.post("/search", json={"query": "black shirt", "retrieval_mode": "ai"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["search_metadata"]["retrieval_mode"] == "ai"
    assert data["search_metadata"]["search_version"] == "ai_v1"
    assert data["search_metadata"]["parser_type"] in ("llm", "fallback")


def test_hybrid_mode_does_not_error(client):
    resp = client.post("/search", json={"query": "black oxford shirt", "retrieval_mode": "hybrid"})
    assert resp.status_code == 200
    assert resp.json()["search_metadata"]["retrieval_mode"] == "hybrid"


def test_debug_flag_includes_intent(client):
    resp = client.post("/search", json={
        "query": "black oxford shirt", "retrieval_mode": "ai", "debug": True,
    })
    data = resp.json()
    assert data["intent"] is not None


def test_debug_flag_off_by_default_omits_intent(client):
    resp = client.post("/search", json={"query": "black oxford shirt", "retrieval_mode": "ai"})
    data = resp.json()
    assert data["intent"] is None


def test_hard_filters_still_enforced_in_ai_mode(client):
    resp = client.post("/search", json={
        "query": "black oxford shirt", "retrieval_mode": "ai",
        "filters": {"price_max": 1000},
    })
    data = resp.json()
    assert all(r["price"] <= 1000 for r in data["results"])


@pytest.mark.parametrize("mode", ["baseline", "ai", "hybrid"])
@pytest.mark.parametrize("sort", ["relevance", "price_asc"])
@pytest.mark.parametrize("budget, expected_ids", [("4k", ["T003"]), ("2k", [])])
def test_search_enforces_specific_product_type_and_budget(client, mode, sort, budget, expected_ids):
    resp = client.post("/search", json={
        "query": f"running sneaker under Rs. {budget}",
        "retrieval_mode": mode,
        "sort": sort,
        "filters": {"availability_only": False},
    })
    assert resp.status_code == 200
    assert [row["product_id"] for row in resp.json()["results"]] == expected_ids


@pytest.mark.parametrize("mode", ["baseline", "ai", "hybrid"])
@pytest.mark.parametrize("sort", ["relevance", "price_asc"])
def test_unmatched_search_does_not_return_catalog(client, mode, sort):
    resp = client.post("/search", json={
        "query": "zzzxqv",
        "retrieval_mode": mode,
        "sort": sort,
    })
    assert resp.status_code == 200
    assert resp.json()["pagination"]["total_results"] == 0
    assert resp.json()["results"] == []

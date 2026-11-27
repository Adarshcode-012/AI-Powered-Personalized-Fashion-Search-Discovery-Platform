import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

TEST_DB_NAME = "stylesearch_analytics_test"
ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)
TEST_DATABASE_URL = os.environ.get(
    "TEST_ANALYTICS_DATABASE_URL",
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


pytestmark = pytest.mark.skipif(not _postgres_reachable(), reason="PostgreSQL not reachable.")

BASE_TIME = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


def _ev(session_id, event_type, offset_seconds, product_id=None, query=None, metadata=None,
        user_id="U1"):
    return {
        "event_id": str(uuid.uuid4()),
        "user_id": user_id,
        "session_id": session_id,
        "product_id": product_id,
        "event_type": event_type,
        "query": query,
        "timestamp": BASE_TIME + timedelta(seconds=offset_seconds),
        "metadata": metadata,
    }


def _build_events():
    events = []
    events += [
        _ev("A", "search", 0, query="black shirt", metadata={"result_count": 5}),
        _ev("A", "impression", 1, product_id="P1", metadata={"position": 0}),
        _ev("A", "click", 2, product_id="P1", metadata={"position": 0}),
        _ev("A", "add_to_cart", 3, product_id="P1"),
        _ev("A", "purchase", 4, product_id="P1"),
    ]
    events += [
        _ev("B", "search", 0, query="black shirt", metadata={"result_count": 5}),
        _ev("B", "impression", 1, product_id="P1", metadata={"position": 0}),
        _ev("B", "impression", 1, product_id="P2", metadata={"position": 1}),
        _ev("B", "click", 2, product_id="P2", metadata={"position": 1}),
        _ev("B", "session_exit", 5),
    ]
    events += [
        _ev("C", "search", 0, query="zzznoresults", metadata={"result_count": 0}),
    ]
    events += [
        _ev("D", "search", 0, query="black shirt", metadata={"result_count": 3}),
        _ev("D", "query_reformulation", 1),
        _ev("D", "search", 2, query="blue shirt", metadata={"result_count": 8}),
        _ev("D", "impression", 3, product_id="P1", metadata={"position": 0}),
        _ev("D", "click", 4, product_id="P1", metadata={"position": 0}),
        _ev("D", "purchase", 5, product_id="P1"),
    ]
    return events


PURCHASE_ORDERS = [
    ("A", "purchase", "P1", 1200.00, 1),
    ("D", "purchase", "P1", 1200.00, 1),
]


@pytest.fixture(scope="module")
def db():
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

    import app.config as app_config  # noqa: E402 -- first real import of
    default_database_url = app_config.DATABASE_URL

    sys.path.insert(0, str(BACKEND))
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")
    import app.db as app_db
    _original_engine, _original_session_local = app_db.engine, app_db.SessionLocal
    app_db.engine, app_db.SessionLocal = test_engine, TestSessionLocal
    events = _build_events()
    with test_engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO products (product_id, brand, category, subcategory, title, description,
                color, fit, size, material, occasion, style, gender, season, price, discount,
                rating, availability, image_url)
            VALUES
            ('P1','TestBrand','shirts','Oxford','Black Oxford Shirt','A shirt.','black','regular',
             'M','cotton','formal','classic','men','all-season',1200.00,0,4.5,true,'http://x/p1.jpg'),
            ('P2','TestBrand','shirts','Flannel','Blue Flannel Shirt','A shirt.','blue','regular',
             'M','cotton','casual','classic','men','winter',1600.00,0,2.0,true,'http://x/p2.jpg')
        """))
        conn.execute(text("INSERT INTO users (user_id) VALUES ('U1') ON CONFLICT DO NOTHING"))

        for e in events:
            conn.execute(text("""
                INSERT INTO events (event_id, user_id, session_id, product_id, event_type,
                    query, timestamp, metadata)
                VALUES (:event_id, :user_id, :session_id, :product_id, :event_type,
                    :query, :timestamp, CAST(:metadata AS JSONB))
            """), {**e, "metadata": None if e["metadata"] is None else
                    __import__("json").dumps(e["metadata"])})

        purchase_events = {e["event_id"]: e for e in events if e["event_type"] == "purchase"}
        for e in purchase_events.values():
            conn.execute(text("""
                INSERT INTO orders (order_id, user_id, product_id, quantity, price, discount,
                    timestamp)
                VALUES (:order_id, :user_id, :product_id, 1, :price, 0, :timestamp)
            """), {"order_id": str(uuid.uuid4()), "user_id": e["user_id"],
                    "product_id": e["product_id"], "price": 1200.00, "timestamp": e["timestamp"]})

    yield {"engine": test_engine, "SessionLocal": TestSessionLocal}

    app_db.engine = sa.create_engine(default_database_url, future=True)
    app_db.SessionLocal = sessionmaker(bind=app_db.engine, autoflush=False, autocommit=False)
    _original_engine.dispose()
    test_engine.dispose()
    with admin_engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))


@pytest.fixture(scope="module")
def client(db):
    from app.main import app
    from app.db import get_session

    def override_get_session():
        session = db["SessionLocal"]()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_session, None)



def test_kpi_summary_matches_hand_computed_numbers(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        kpis = analytics_service.kpi_summary(session)
    finally:
        session.close()

    assert kpis["search_sessions"] == 4
    assert kpis["total_searches"] == 5
    assert kpis["zero_result_searches"] == 1
    assert kpis["searches_with_known_result_count"] == 5
    assert kpis["zero_result_rate_pct"] == 20.0
    assert kpis["impressions"] == 4
    assert kpis["clicks"] == 3
    assert kpis["search_ctr_pct"] == 75.0
    assert kpis["search_sessions_with_purchase"] == 2
    assert kpis["search_to_purchase_conversion_pct"] == 50.0
    assert kpis["abandoned_sessions"] == 1
    assert kpis["abandonment_rate_pct"] == 25.0
    assert kpis["reformulations"] == 1
    assert kpis["reformulation_rate_pct"] == 20.0
    assert kpis["attributed_revenue"] == 2400.00
    assert kpis["revenue_per_search_session"] == 600.00


def test_search_funnel_matches_hand_computed_numbers(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        funnel = analytics_service.search_funnel(session)
    finally:
        session.close()

    assert funnel["search_sessions"] == 4
    assert funnel["to_impression"] == 3
    assert funnel["to_click"] == 3
    assert funnel["to_purchase"] == 2


def test_date_range_filter_excludes_sessions_outside_range(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        kpis = analytics_service.kpi_summary(session, date_from="2026-07-01", date_to="2026-07-02")
    finally:
        session.close()
    assert kpis["search_sessions"] == 0


def test_query_performance_row_for_black_shirt(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        rows = analytics_service.query_performance(session, limit=10)
    finally:
        session.close()

    by_query = {r["query"]: r for r in rows}
    assert "black shirt" in by_query
    black_shirt = by_query["black shirt"]
    assert black_shirt["unique_sessions"] == 3
    assert black_shirt["search_count"] == 3


def test_zero_result_queries_lists_session_c(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        rows = analytics_service.zero_result_queries(session)
    finally:
        session.close()
    assert len(rows) == 1
    assert rows[0]["query"] == "zzznoresults"
    assert rows[0]["zero_result_count"] == 1


def test_reformulation_analysis_conversion_split(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        result = analytics_service.reformulation_analysis(session)
    finally:
        session.close()
    assert result["reformulation_events"] == 1
    assert result["reformulation_rate_pct"] == 20.0
    assert result["conversion_with_reformulation_pct"] == 100.0
    assert round(result["conversion_without_reformulation_pct"], 2) == 33.33


def test_root_cause_report_for_black_shirt(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        report = analytics_service.root_cause_report(session, "black shirt")
    finally:
        session.close()
    assert report["search_count"] == 3
    assert report["sessions"] == 3
    assert isinstance(report["observations"], list) and len(report["observations"]) > 0
    for text_line in report["observations"]:
        assert "caused by" not in text_line.lower()


def test_root_cause_report_empty_query_does_not_crash(db):
    from app.services import analytics_service
    session = db["SessionLocal"]()
    try:
        report = analytics_service.root_cause_report(session, "no such query at all")
    finally:
        session.close()
    assert report["search_count"] == 0
    assert report["observations"] == [
        "This query has no recorded search events in the selected range."
    ]



def test_analytics_search_endpoint_shape(client):
    resp = client.get("/analytics/search")
    assert resp.status_code == 200
    data = resp.json()
    assert "kpis" in data and "funnel" in data
    assert data["kpis"]["search_sessions"] == 4
    assert data["funnel"]["search_sessions"] == 4


def test_analytics_queries_endpoint(client):
    resp = client.get("/analytics/queries?limit=10")
    assert resp.status_code == 200
    rows = resp.json()["rows"]
    assert any(r["query"] == "black shirt" for r in rows)


def test_analytics_zero_results_endpoint(client):
    resp = client.get("/analytics/zero-results")
    assert resp.status_code == 200
    rows = resp.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["query"] == "zzznoresults"


def test_analytics_root_cause_endpoint(client):
    resp = client.get("/analytics/root-cause", params={"query": "black shirt"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"] == "black shirt"
    assert data["search_count"] == 3


def test_analytics_root_cause_missing_param_is_422(client):
    resp = client.get("/analytics/root-cause")
    assert resp.status_code == 422


def test_analytics_search_mode_filter(client):
    resp = client.get("/analytics/search?search_mode=hybrid")
    assert resp.status_code == 200
    assert resp.json()["kpis"]["search_sessions"] == 0

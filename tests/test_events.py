import os
import sys
import subprocess
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

TEST_DB_NAME = "stylesearch_events_test"
ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)
TEST_DATABASE_URL = os.environ.get(
    "TEST_EVENTS_DATABASE_URL",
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

    import app.config as app_config  # noqa: E402
    default_database_url = app_config.DATABASE_URL

    sys.path.insert(0, str(BACKEND))
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")
    import app.db as app_db
    _original_engine = app_db.engine
    app_db.engine, app_db.SessionLocal = test_engine, TestSessionLocal

    with test_engine.begin() as conn:
        conn.execute(text("INSERT INTO users (user_id) VALUES ('TU001') ON CONFLICT DO NOTHING"))
        conn.execute(text("""
            INSERT INTO products (product_id, brand, category, subcategory, title, description,
                color, fit, size, material, occasion, style, gender, season, price, discount,
                rating, availability, image_url)
            VALUES
            ('TP1','TestBrand','shirts','Oxford','Test Shirt 1','A shirt.','black','regular',
             'M','cotton','formal','classic','men','all-season',1200.00,0,4.5,true,'http://x/p1.jpg'),
            ('TP2','TestBrand','shoes','Running','Test Shoe 1','A shoe.','white','regular',
             'M','mesh','sport','athletic','men','all-season',2500.00,0,4.0,true,'http://x/p2.jpg')
        """))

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



def test_create_click_event(client):
    resp = client.post("/events", json={
        "event_type": "click", "session_id": "s1", "user_id": "TU001",
        "product_id": "TP1", "metadata": {"position": 0},
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["event_type"] == "click"
    assert body["recorded"] is True


def test_search_event_type_rejected(client):
    resp = client.post("/events", json={
        "event_type": "search", "session_id": "s1", "query": "x",
    })
    assert resp.status_code == 422


def test_purchase_event_type_rejected(client):
    resp = client.post("/events", json={
        "event_type": "purchase", "session_id": "s1", "product_id": "TP1",
    })
    assert resp.status_code == 422


def test_query_reformulation_event_type_rejected(client):
    resp = client.post("/events", json={
        "event_type": "query_reformulation", "session_id": "s1", "query": "x",
    })
    assert resp.status_code == 422


def test_product_scoped_event_without_product_id_rejected(client):
    resp = client.post("/events", json={"event_type": "click", "session_id": "s1"})
    assert resp.status_code == 422


def test_event_with_unknown_product_id_rejected(client):
    resp = client.post("/events", json={
        "event_type": "click", "session_id": "s1", "product_id": "NO-SUCH-PRODUCT",
    })
    assert resp.status_code == 422


def test_event_with_unknown_user_id_rejected(client):
    resp = client.post("/events", json={
        "event_type": "session_exit", "session_id": "s1", "user_id": "NO-SUCH-USER",
    })
    assert resp.status_code == 422


def test_event_without_session_id_rejected(client):
    resp = client.post("/events", json={"event_type": "session_exit"})
    assert resp.status_code == 422



def test_wishlist_add_and_view(client):
    client.post("/events", json={
        "event_type": "wishlist", "session_id": "s2", "user_id": "TU001",
        "product_id": "TP1", "metadata": {"action": "add"},
    })
    resp = client.get("/users/TU001/wishlist")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert any(i["product_id"] == "TP1" for i in items)


def test_wishlist_remove_after_add(client):
    client.post("/events", json={
        "event_type": "wishlist", "session_id": "s3", "user_id": "TU001",
        "product_id": "TP2", "metadata": {"action": "add"},
    })
    client.post("/events", json={
        "event_type": "wishlist", "session_id": "s3", "user_id": "TU001",
        "product_id": "TP2", "metadata": {"action": "remove"},
    })
    resp = client.get("/users/TU001/wishlist")
    items = resp.json()["items"]
    assert not any(i["product_id"] == "TP2" for i in items)


def test_wishlist_empty_for_unknown_user(client):
    resp = client.get("/users/no-such-user/wishlist")
    assert resp.status_code == 200
    assert resp.json()["items"] == []



def test_profile_for_known_user(client):
    resp = client.get("/users/TU001/profile")
    assert resp.status_code == 200
    body = resp.json()
    assert body["exists"] is True
    assert body["user_id"] == "TU001"


def test_profile_for_unknown_user_does_not_error(client):
    resp = client.get("/users/no-such-user/profile")
    assert resp.status_code == 200
    body = resp.json()
    assert body["exists"] is False
    assert body["has_sufficient_history"] is False



def test_live_reformulation_emitted_for_related_followup_search(client):
    session_id = f"reform-{uuid.uuid4().hex[:8]}"
    client.post("/search", json={"query": "black shirt", "session_id": session_id})
    client.post("/search", json={"query": "black oversized shirt", "session_id": session_id})

    resp = client.get("/analytics/reformulation")
    assert resp.status_code == 200
    assert resp.json()["reformulation_events"] >= 1


def test_live_reformulation_not_emitted_for_unrelated_followup_search_db_check(db):
    session_id = f"noreform2-{uuid.uuid4().hex[:8]}"
    from app.services import search_service
    from app.schemas.search import SearchRequest

    session = db["SessionLocal"]()
    try:
        search_service.run_search(session, SearchRequest(query="black shirt", session_id=session_id))
        search_service.run_search(session, SearchRequest(query="running shoes", session_id=session_id))
        count = session.execute(sa.text(
            "SELECT count(*) FROM events WHERE session_id = :sid AND event_type = 'query_reformulation'"
        ), {"sid": session_id}).scalar()
        assert count == 0
    finally:
        session.close()


def test_live_reformulation_emitted_db_check(db):
    session_id = f"reform2-{uuid.uuid4().hex[:8]}"
    from app.services import search_service
    from app.schemas.search import SearchRequest

    session = db["SessionLocal"]()
    try:
        search_service.run_search(session, SearchRequest(query="party dress", session_id=session_id))
        search_service.run_search(
            session, SearchRequest(query="party dress under 2000", session_id=session_id))
        row = session.execute(sa.text(
            "SELECT query, metadata FROM events WHERE session_id = :sid "
            "AND event_type = 'query_reformulation'"
        ), {"sid": session_id}).mappings().first()
        assert row is not None
        assert row["query"] == "party dress under 2000"
        assert row["metadata"]["previous_query"] == "party dress"
    finally:
        session.close()

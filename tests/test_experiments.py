import os
import sys
import subprocess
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

TEST_DB_NAME = "stylesearch_experiments_test"
ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)
TEST_DATABASE_URL = os.environ.get(
    "TEST_EXPERIMENTS_DATABASE_URL",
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
        for i in range(1, 21):
            conn.execute(text(
                "INSERT INTO users (user_id) VALUES (:uid) ON CONFLICT DO NOTHING"
            ), {"uid": f"TU{i:03d}"})
        conn.execute(text("""
            INSERT INTO products (product_id, brand, category, subcategory, title, description,
                color, fit, size, material, occasion, style, gender, season, price, discount,
                rating, availability, image_url)
            VALUES ('TP1','TestBrand','shirts','Oxford','Test Shirt','A shirt.','black','regular',
                'M','cotton','formal','classic','men','all-season',1200.00,0,4.5,true,'http://x/p1.jpg')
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


def _new_session(db):
    return db["SessionLocal"]()



def test_deterministic_bucket_is_stable_and_bounded():
    from app.services.experiment_service import deterministic_bucket
    b1 = deterministic_bucket("exp-a", "user-1")
    b2 = deterministic_bucket("exp-a", "user-1")
    assert b1 == b2
    assert 0 <= b1 < 100


def test_deterministic_bucket_differs_across_experiments_for_same_subject():
    from app.services.experiment_service import deterministic_bucket
    buckets = {deterministic_bucket(f"exp-{i}", "same-user") for i in range(20)}
    assert len(buckets) > 1


def test_get_or_create_assignment_is_stable_across_calls(db):
    from app.services.experiment_service import get_or_create_assignment
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="stability-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="running",
        )
        session.add(exp)
        session.commit()

        v1 = get_or_create_assignment(session, exp, "TU001")
        v2 = get_or_create_assignment(session, exp, "TU001")
        v3 = get_or_create_assignment(session, exp, "TU001")
        assert v1 == v2 == v3

        count = session.execute(text(
            "SELECT count(*) FROM experiment_assignments WHERE experiment_id = :e AND user_id = :u"
        ), {"e": "stability-test", "u": "TU001"}).scalar()
        assert count == 1
    finally:
        session.close()


def test_assignment_allocation_roughly_matches_configured_split(db):
    from app.services.experiment_service import get_or_create_assignment
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="allocation-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="running",
        )
        session.add(exp)
        session.commit()

        counts = {"control": 0, "treatment": 0}
        for i in range(20):
            v = get_or_create_assignment(session, exp, f"TU{i+1:03d}")
            counts[v] += 1
        assert counts["control"] > 0 and counts["treatment"] > 0
    finally:
        session.close()


def test_unknown_user_id_falls_back_without_crashing(db):
    from app.services.experiment_service import get_or_create_assignment, compute_variant
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="unknown-user-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="running",
        )
        session.add(exp)
        session.commit()

        variant = get_or_create_assignment(session, exp, "totally-unknown-user")
        assert variant == compute_variant(exp, "totally-unknown-user")

        count = session.execute(text(
            "SELECT count(*) FROM experiment_assignments WHERE user_id = :u"
        ), {"u": "totally-unknown-user"}).scalar()
        assert count == 0
    finally:
        session.close()


def test_no_contamination_same_user_never_gets_both_variants(db):
    from app.services.experiment_service import get_or_create_assignment
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="contamination-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="running",
        )
        session.add(exp)
        session.commit()

        variants_seen = set()
        for _ in range(10):
            variants_seen.add(get_or_create_assignment(session, exp, "TU005"))
        assert len(variants_seen) == 1

        rows = session.execute(text(
            "SELECT count(*) FROM experiment_assignments WHERE experiment_id = :e AND user_id = :u"
        ), {"e": "contamination-test", "u": "TU005"}).scalar()
        assert rows == 1
    finally:
        session.close()


@pytest.mark.parametrize("current,new,should_raise", [
    ("draft", "running", False),
    ("draft", "completed", True),
    ("running", "paused", False),
    ("running", "completed", False),
    ("paused", "running", False),
    ("paused", "completed", False),
    ("completed", "running", True),
    ("draft", "draft", False),
])
def test_lifecycle_transitions(current, new, should_raise):
    from app.services.experiment_service import validate_transition, ExperimentTransitionError
    if should_raise:
        with pytest.raises(ExperimentTransitionError):
            validate_transition(current, new)
    else:
        validate_transition(current, new)


def test_validate_experiment_definition_rejects_duplicate_variants():
    from app.services.experiment_service import validate_experiment_definition, ExperimentValidationError
    with pytest.raises(ExperimentValidationError):
        validate_experiment_definition("a", "a", {"control": 50, "treatment": 50}, "m", "h", None)


def test_validate_experiment_definition_rejects_missing_hypothesis():
    from app.services.experiment_service import validate_experiment_definition, ExperimentValidationError
    with pytest.raises(ExperimentValidationError):
        validate_experiment_definition("a", "b", {"control": 50, "treatment": 50}, "m", "", None)


def test_validate_experiment_definition_rejects_bad_allocation_sum():
    from app.services.experiment_service import validate_experiment_definition, ExperimentValidationError
    with pytest.raises(ExperimentValidationError):
        validate_experiment_definition("a", "b", {"control": 60, "treatment": 60}, "m", "h", None)


def test_validate_experiment_definition_accepts_valid_definition():
    from app.services.experiment_service import validate_experiment_definition
    validate_experiment_definition(
        "control", "treatment", {"control": 50, "treatment": 50}, "search_to_purchase_conversion",
        "Treatment improves conversion.", {"control": {}, "treatment": {}},
    )


def test_apply_experiment_returns_none_for_non_running_experiment(db):
    from app.services.experiment_service import apply_experiment
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="draft-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="draft",
        )
        session.add(exp)
        session.commit()

        result = apply_experiment(session, "draft-test", context="search", user_id="TU006")
        assert result is None
    finally:
        session.close()


def test_apply_experiment_returns_none_for_unknown_experiment(db):
    from app.services.experiment_service import apply_experiment
    session = _new_session(db)
    try:
        assert apply_experiment(session, "does-not-exist", context="search", user_id="TU006") is None
    finally:
        session.close()


def test_anonymous_exposure_uses_session_id_and_is_not_persisted_to_assignments(db):
    from app.services.experiment_service import apply_experiment
    from app.models.experiment import Experiment
    from app.models.experiment_exposure import ExperimentExposure

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="anon-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50}, primary_metric="x",
            status="running",
        )
        session.add(exp)
        session.commit()

        result = apply_experiment(session, "anon-test", context="search",
                                   user_id=None, session_id="anon-session-1")
        assert result is not None
        assert result.variant in ("control", "treatment")

        n_assignments = session.execute(text(
            "SELECT count(*) FROM experiment_assignments WHERE experiment_id = 'anon-test'"
        )).scalar()
        assert n_assignments == 0

        exposure = session.query(ExperimentExposure).filter_by(
            experiment_id="anon-test", subject_id="anon-session-1"
        ).first()
        assert exposure is not None
        assert exposure.subject_type == "session"
    finally:
        session.close()



def test_compute_results_with_crafted_exposures_and_outcomes(db):
    from app.services.experiment_results import compute_results
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="results-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50},
            primary_metric="search_to_purchase_conversion", status="running",
        )
        session.add(exp)
        session.commit()

        now = datetime.now(timezone.utc)
        for i in range(4):
            sid = f"ctrl-session-{i}"
            session.execute(text("""
                INSERT INTO experiment_exposures (experiment_id, subject_id, subject_type,
                    session_id, variant, context, timestamp)
                VALUES ('results-test', :sid, 'session', :sid, 'control', 'search', :ts)
            """), {"sid": sid, "ts": now})
            if i == 0:
                session.execute(text("""
                    INSERT INTO events (event_id, session_id, product_id, event_type, timestamp)
                    VALUES (:eid, :sid, 'TP1', 'purchase', :ts)
                """), {"eid": str(uuid.uuid4()), "sid": sid, "ts": now + timedelta(seconds=10)})
        for i in range(4):
            sid = f"treat-session-{i}"
            session.execute(text("""
                INSERT INTO experiment_exposures (experiment_id, subject_id, subject_type,
                    session_id, variant, context, timestamp)
                VALUES ('results-test', :sid, 'session', :sid, 'treatment', 'search', :ts)
            """), {"sid": sid, "ts": now})
            if i < 3:
                session.execute(text("""
                    INSERT INTO events (event_id, session_id, product_id, event_type, timestamp)
                    VALUES (:eid, :sid, 'TP1', 'purchase', :ts)
                """), {"eid": str(uuid.uuid4()), "sid": sid, "ts": now + timedelta(seconds=10)})
        session.commit()

        result = compute_results(session, "results-test")
        assert result["control_n"] == 4
        assert result["control_conversions"] == 1
        assert result["treatment_n"] == 4
        assert result["treatment_conversions"] == 3
        assert result["statistics"] is not None
        assert result["statistics"]["control_rate"] == pytest.approx(0.25)
        assert result["statistics"]["treatment_rate"] == pytest.approx(0.75)
        assert result["decision"] in ("ship", "do_not_ship", "inconclusive")
        assert result["is_synthetic_demo_data"] is True
    finally:
        session.close()


def test_compute_results_returns_error_for_unknown_experiment(db):
    from app.services.experiment_results import compute_results
    session = _new_session(db)
    try:
        result = compute_results(session, "no-such-experiment")
        assert "error" in result
    finally:
        session.close()


def test_compute_results_inconclusive_with_no_exposures(db):
    from app.services.experiment_results import compute_results
    from app.models.experiment import Experiment

    session = _new_session(db)
    try:
        exp = Experiment(
            experiment_id="empty-results-test", name="x", hypothesis="x",
            control_variant="control", treatment_variant="treatment",
            traffic_allocation={"control": 50, "treatment": 50},
            primary_metric="search_to_purchase_conversion", status="running",
        )
        session.add(exp)
        session.commit()

        result = compute_results(session, "empty-results-test")
        assert result["decision"] == "inconclusive"
        assert result["statistics"] is None
    finally:
        session.close()



def test_create_experiment_api(client):
    resp = client.post("/experiments", json={
        "experiment_id": "api-test-1", "name": "API Test",
        "hypothesis": "Treatment improves the metric.",
        "control_variant": "control", "treatment_variant": "treatment",
        "variants": {"control": {"retrieval_mode": "baseline"},
                     "treatment": {"retrieval_mode": "hybrid"}},
        "primary_metric": "search_to_purchase_conversion",
    })
    assert resp.status_code == 201
    assert resp.json()["status"] == "draft"


def test_create_duplicate_experiment_id_is_409(client):
    client.post("/experiments", json={
        "experiment_id": "dup-test", "name": "x", "hypothesis": "h",
        "control_variant": "control", "treatment_variant": "treatment",
        "primary_metric": "search_to_purchase_conversion",
    })
    resp = client.post("/experiments", json={
        "experiment_id": "dup-test", "name": "x", "hypothesis": "h",
        "control_variant": "control", "treatment_variant": "treatment",
        "primary_metric": "search_to_purchase_conversion",
    })
    assert resp.status_code == 409


def test_create_invalid_experiment_is_422(client):
    resp = client.post("/experiments", json={
        "experiment_id": "invalid-test", "name": "x", "hypothesis": "h",
        "control_variant": "same", "treatment_variant": "same",
        "primary_metric": "search_to_purchase_conversion",
    })
    assert resp.status_code == 422


def test_get_experiment_not_found_is_404(client):
    resp = client.get("/experiments/does-not-exist-at-all")
    assert resp.status_code == 404


def test_status_transition_api(client):
    client.post("/experiments", json={
        "experiment_id": "lifecycle-api-test", "name": "x", "hypothesis": "h",
        "control_variant": "control", "treatment_variant": "treatment",
        "primary_metric": "search_to_purchase_conversion",
    })
    resp = client.patch("/experiments/lifecycle-api-test/status", json={"status": "running"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

    bad = client.patch("/experiments/lifecycle-api-test/status", json={"status": "draft"})
    assert bad.status_code == 422


def test_results_endpoint_for_unknown_experiment_is_404(client):
    resp = client.get("/experiments/no-such-experiment-at-all/results")
    assert resp.status_code == 404


def test_list_experiments_api(client):
    resp = client.get("/experiments")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

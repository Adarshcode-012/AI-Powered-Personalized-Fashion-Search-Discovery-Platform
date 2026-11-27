import os
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

TEST_DB_NAME = "stylesearch_test"
ADMIN_DATABASE_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/postgres",
)
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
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
    reason="PostgreSQL not reachable — set TEST_ADMIN_DATABASE_URL / "
           "TEST_DATABASE_URL or ensure the dev DB is running.",
)


@pytest.fixture(scope="module")
def test_db():
    """Run migrations in an isolated database and drop it after the tests."""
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
    assert result.returncode == 0, (
        f"alembic upgrade head failed:\n{result.stdout}\n{result.stderr}"
    )

    engine = sa.create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()

    with admin_engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))


def test_migrations_create_all_expected_tables(test_db):
    inspector = sa.inspect(test_db)
    tables = set(inspector.get_table_names())
    expected = {
        "users", "products", "product_attributes", "events", "orders",
        "reviews", "search_queries", "recommendations", "experiments",
        "experiment_assignments", "alembic_version",
    }
    assert expected.issubset(tables), f"Missing tables: {expected - tables}"


def test_pgvector_extension_enabled(test_db):
    with test_db.connect() as conn:
        row = conn.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).fetchone()
    assert row is not None, "pgvector extension not installed by migrations"


def test_order_quantity_constraint_enforced(test_db):
    with test_db.connect() as conn:
        conn.execute(text(
            "INSERT INTO users (user_id) VALUES ('TEST_U1') "
            "ON CONFLICT DO NOTHING"
        ))
        conn.execute(text(
            "INSERT INTO products (product_id, category, title, price, availability) "
            "VALUES ('TEST_P1', 'shirts', 'Test Shirt', 100, true) "
            "ON CONFLICT DO NOTHING"
        ))
        conn.commit()

        with pytest.raises(Exception):
            conn.execute(text(
                "INSERT INTO orders (order_id, user_id, product_id, quantity, price) "
                "VALUES ('TEST_O1', 'TEST_U1', 'TEST_P1', 0, 100)"
            ))
            conn.commit()


def test_review_rating_constraint_enforced(test_db):
    with test_db.connect() as conn:
        conn.execute(text(
            "INSERT INTO users (user_id) VALUES ('TEST_U2') "
            "ON CONFLICT DO NOTHING"
        ))
        conn.execute(text(
            "INSERT INTO products (product_id, category, title, price, availability) "
            "VALUES ('TEST_P2', 'shirts', 'Test Shirt 2', 100, true) "
            "ON CONFLICT DO NOTHING"
        ))
        conn.commit()

        with pytest.raises(Exception):
            conn.execute(text(
                "INSERT INTO reviews (review_id, user_id, product_id, rating) "
                "VALUES ('TEST_R1', 'TEST_U2', 'TEST_P2', 7)"
            ))
            conn.commit()


def test_foreign_key_prevents_orphan_order(test_db):
    with test_db.connect() as conn:
        with pytest.raises(Exception):
            conn.execute(text(
                "INSERT INTO orders (order_id, user_id, product_id, quantity, price) "
                "VALUES ('TEST_O2', 'NONEXISTENT_USER', 'NONEXISTENT_PRODUCT', 1, 100)"
            ))
            conn.commit()


def test_seed_script_is_idempotent(test_db):
    env = dict(os.environ)
    env["DATABASE_URL"] = TEST_DATABASE_URL

    first = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "seed_database.py")],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
    )
    assert first.returncode == 0, first.stderr

    with test_db.begin() as conn:
        count_after_first = conn.execute(text("SELECT count(*) FROM products")).scalar()
        product_id = conn.execute(text(
            "SELECT product_id FROM products WHERE product_id LIKE 'P%' ORDER BY product_id LIMIT 1"
        )).scalar_one()
        assert conn.execute(text(
            "SELECT embedding FROM products WHERE product_id = :product_id"
        ), {"product_id": product_id}).scalar_one() is None
        embedding = "[" + ",".join(["1"] + ["0"] * 255) + "]"
        conn.execute(text(
            "UPDATE products SET embedding = CAST(:embedding AS vector) WHERE product_id = :product_id"
        ), {"embedding": embedding, "product_id": product_id})

    second = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "seed_database.py")],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
    )
    assert second.returncode == 0, second.stderr

    with test_db.connect() as conn:
        count_after_second = conn.execute(text("SELECT count(*) FROM products")).scalar()
        embedding_after_second = conn.execute(text(
            "SELECT CAST(embedding AS text) FROM products WHERE product_id = :product_id"
        ), {"product_id": product_id}).scalar_one()

    assert count_after_first == count_after_second, (
        "Seeding twice changed the row count — seed script is not idempotent"
    )
    assert embedding_after_second == embedding

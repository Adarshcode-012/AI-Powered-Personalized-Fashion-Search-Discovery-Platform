"""Seed the database from demo CSVs while preserving generated embeddings."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy.dialects.postgresql import insert as pg_insert  # noqa: E402

from app.db import engine  # noqa: E402
from app.models import (  # noqa: E402
    User, Product, Event, Order, Review,
)

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_CSV = ROOT / "data" / "processed" / "products.csv"
USERS_CSV = ROOT / "data" / "processed" / "users.csv"
EVENTS_CSV = ROOT / "data" / "synthetic" / "events.csv"
ORDERS_CSV = ROOT / "data" / "processed" / "orders.csv"
REVIEWS_CSV = ROOT / "data" / "processed" / "reviews.csv"

BATCH_SIZE = 500


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def upsert_batch(conn, table, rows, pk_column, exclude_from_update=()):
    """Upsert seed fields without overwriting generated columns or existing vectors."""
    if not rows:
        return
    for i in range(0, len(rows), BATCH_SIZE):
        chunk = rows[i:i + BATCH_SIZE]
        stmt = pg_insert(table).values(chunk)
        update_cols = {
            c.name: getattr(stmt.excluded, c.name)
            for c in table.columns
            if c.name != pk_column and c.name not in exclude_from_update
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=[pk_column], set_=update_cols
        )
        conn.execute(stmt)


def seed_products(conn):
    rows = read_csv(PRODUCTS_CSV)
    payload = [{
        "product_id": r["product_id"],
        "brand": r["brand"],
        "category": r["category"],
        "subcategory": r["subcategory"],
        "title": r["title"],
        "description": r["description"],
        "color": r["color"],
        "fit": r["fit"],
        "size": r["size"],
        "material": r["material"],
        "occasion": r["occasion"],
        "style": r["style"],
        "gender": r["gender"],
        "season": r["season"],
        "price": float(r["price"]),
        "discount": float(r["discount"]) if r["discount"] else 0,
        "rating": float(r["rating"]) if r["rating"] else None,
        "availability": r["availability"].strip().lower() == "true",
        "image_url": r["image_url"],
    } for r in rows]
    upsert_batch(conn, Product.__table__, payload, "product_id",
                 exclude_from_update=("search_vector", "embedding"))
    print(f"Seeded {len(payload)} products")


def seed_users(conn):
    rows = read_csv(USERS_CSV)
    payload = []
    for r in rows:
        colors = r["preferred_colors"].split("|") if r["preferred_colors"] else None
        payload.append({
            "user_id": r["user_id"],
            "gender": r["gender"] or None,
            "age_group": r["age_group"] or None,
            "preferred_category": r["preferred_category"] or None,
            "preferred_brand": r["preferred_brand"] or None,
            "average_price": float(r["average_price"]) if r["average_price"] else None,
            "preferred_colors": colors,
            "preferred_fit": r["preferred_fit"] or None,
        })
    upsert_batch(conn, User.__table__, payload, "user_id")
    print(f"Seeded {len(payload)} users")


def seed_events(conn, valid_user_ids, valid_product_ids):
    rows = read_csv(EVENTS_CSV)
    payload = []
    skipped = 0
    for r in rows:
        uid = r["user_id"] or None
        pid = r["product_id"] or None
        if uid and uid not in valid_user_ids:
            skipped += 1
            continue
        if pid and pid not in valid_product_ids:
            skipped += 1
            continue
        # Parse event metadata before inserting into JSONB to avoid double encoding.
        raw_metadata = r["metadata"] or None
        parsed_metadata = json.loads(raw_metadata) if raw_metadata else None
        payload.append({
            "event_id": r["event_id"],
            "user_id": uid,
            "session_id": r["session_id"],
            "product_id": pid,
            "event_type": r["event_type"],
            "query": r["query"] or None,
            "timestamp": r["timestamp"],
            "metadata": parsed_metadata,
        })
    upsert_batch(conn, Event.__table__, payload, "event_id")
    print(f"Seeded {len(payload)} events ({skipped} skipped for referential integrity)")


def seed_orders(conn, valid_user_ids, valid_product_ids):
    rows = read_csv(ORDERS_CSV)
    payload = []
    skipped = 0
    for r in rows:
        if r["user_id"] not in valid_user_ids or r["product_id"] not in valid_product_ids:
            skipped += 1
            continue
        payload.append({
            "order_id": r["order_id"],
            "user_id": r["user_id"],
            "product_id": r["product_id"],
            "quantity": int(r["quantity"]),
            "price": float(r["price"]),
            "discount": float(r["discount"]) if r["discount"] else 0,
            "timestamp": r["timestamp"],
        })
    upsert_batch(conn, Order.__table__, payload, "order_id")
    print(f"Seeded {len(payload)} orders ({skipped} skipped for referential integrity)")


def seed_reviews(conn, valid_user_ids, valid_product_ids):
    rows = read_csv(REVIEWS_CSV)
    payload = []
    skipped = 0
    for r in rows:
        if r["user_id"] not in valid_user_ids or r["product_id"] not in valid_product_ids:
            skipped += 1
            continue
        payload.append({
            "review_id": r["review_id"],
            "user_id": r["user_id"],
            "product_id": r["product_id"],
            "rating": int(r["rating"]),
            "review_text": r["review_text"],
            "timestamp": r["timestamp"],
        })
    upsert_batch(conn, Review.__table__, payload, "review_id")
    print(f"Seeded {len(payload)} reviews ({skipped} skipped for referential integrity)")


def main():
    product_rows = read_csv(PRODUCTS_CSV)
    user_rows = read_csv(USERS_CSV)
    valid_product_ids = {r["product_id"] for r in product_rows}
    valid_user_ids = {r["user_id"] for r in user_rows}

    with engine.begin() as conn:
        seed_products(conn)
        seed_users(conn)
        seed_events(conn, valid_user_ids, valid_product_ids)
        seed_orders(conn, valid_user_ids, valid_product_ids)
        seed_reviews(conn, valid_user_ids, valid_product_ids)

    print("Seeding complete.")


if __name__ == "__main__":
    main()

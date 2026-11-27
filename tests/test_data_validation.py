import csv
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_CSV = ROOT / "data" / "processed" / "products.csv"
USERS_CSV = ROOT / "data" / "processed" / "users.csv"
EVENTS_CSV = ROOT / "data" / "synthetic" / "events.csv"
ORDERS_CSV = ROOT / "data" / "processed" / "orders.csv"
REVIEWS_CSV = ROOT / "data" / "processed" / "reviews.csv"

VALID_EVENT_TYPES = {
    "search", "impression", "click", "wishlist", "add_to_cart", "purchase",
    "query_reformulation", "filter_use", "sort_change", "session_exit",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def products():
    return read_csv(PRODUCTS_CSV)


@pytest.fixture(scope="module")
def users():
    return read_csv(USERS_CSV)


@pytest.fixture(scope="module")
def events():
    return read_csv(EVENTS_CSV)


@pytest.fixture(scope="module")
def orders():
    return read_csv(ORDERS_CSV)


@pytest.fixture(scope="module")
def reviews():
    return read_csv(REVIEWS_CSV)


def test_no_duplicate_product_ids(products):
    ids = [p["product_id"] for p in products]
    dupes = [pid for pid, c in Counter(ids).items() if c > 1]
    assert not dupes, f"Duplicate product_id(s) found: {dupes}"


def test_no_duplicate_user_ids(users):
    ids = [u["user_id"] for u in users]
    dupes = [uid for uid, c in Counter(ids).items() if c > 1]
    assert not dupes, f"Duplicate user_id(s) found: {dupes}"


def test_no_duplicate_event_ids(events):
    ids = [e["event_id"] for e in events]
    dupes = [eid for eid, c in Counter(ids).items() if c > 1]
    assert not dupes, f"Duplicate event_id(s) found: {dupes}"


def test_all_prices_positive(products):
    invalid = [p["product_id"] for p in products if float(p["price"]) <= 0]
    assert not invalid, f"Non-positive prices: {invalid}"


def test_all_discounts_in_range(products):
    invalid = [p["product_id"] for p in products
               if not (0 <= float(p["discount"]) <= 100)]
    assert not invalid, f"Discount out of [0, 100] range: {invalid}"


def test_all_ratings_in_range(products):
    invalid = [p["product_id"] for p in products
               if not (1.0 <= float(p["rating"]) <= 5.0)]
    assert not invalid, f"Rating out of [1, 5] range: {invalid}"


def test_events_reference_valid_users(events, users):
    valid_ids = {u["user_id"] for u in users}
    broken = [e["event_id"] for e in events
              if e["user_id"] and e["user_id"] not in valid_ids]
    assert not broken, f"Events referencing unknown user_id: {broken[:5]}"


def test_events_reference_valid_products(events, products):
    valid_ids = {p["product_id"] for p in products}
    broken = [e["event_id"] for e in events
              if e["product_id"] and e["product_id"] not in valid_ids]
    assert not broken, f"Events referencing unknown product_id: {broken[:5]}"


def test_all_event_types_valid(events):
    invalid = [e["event_id"] for e in events
               if e["event_type"] not in VALID_EVENT_TYPES]
    assert not invalid, f"Invalid event_type(s): {invalid[:5]}"


def test_orders_reference_valid_users_and_products(orders, users, products):
    valid_users = {u["user_id"] for u in users}
    valid_products = {p["product_id"] for p in products}
    broken = [o["order_id"] for o in orders
              if o["user_id"] not in valid_users
              or o["product_id"] not in valid_products]
    assert not broken, f"Orders with broken references: {broken}"


def test_orders_quantity_and_price_valid(orders):
    invalid = [o["order_id"] for o in orders
               if int(o["quantity"]) <= 0 or float(o["price"]) < 0]
    assert not invalid, f"Orders with invalid quantity/price: {invalid}"


def test_reviews_rating_in_range(reviews):
    invalid = [r["review_id"] for r in reviews
               if not (1 <= int(r["rating"]) <= 5)]
    assert not invalid, f"Reviews with rating out of [1, 5]: {invalid}"


def test_reviews_reference_valid_users_and_products(reviews, users, products):
    valid_users = {u["user_id"] for u in users}
    valid_products = {p["product_id"] for p in products}
    broken = [r["review_id"] for r in reviews
              if r["user_id"] not in valid_users
              or r["product_id"] not in valid_products]
    assert not broken, f"Reviews with broken references: {broken}"


def test_demo_users_present(users):
    ids = {u["user_id"] for u in users}
    for expected in ["U001", "U002", "U003", "U004", "U005"]:
        assert expected in ids, f"Expected demo user {expected} missing"


def test_u005_has_no_events(events):
    u005_events = [e for e in events if e["user_id"] == "U005"]
    assert not u005_events, "U005 should have zero events (cold-start case)"

"""Validate seed CSVs before loading them into PostgreSQL."""
import csv
import sys
from collections import Counter
from pathlib import Path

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
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Report:
    def __init__(self):
        self.critical = []
        self.warnings = []

    def crit(self, msg):
        self.critical.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def print_and_exit(self):
        print("=" * 70)
        print("DATA VALIDATION REPORT")
        print("=" * 70)
        print(f"\nCRITICAL issues: {len(self.critical)}")
        for m in self.critical:
            print(f"  [CRITICAL] {m}")
        print(f"\nWARNINGS: {len(self.warnings)}")
        for m in self.warnings:
            print(f"  [WARNING] {m}")
        print()
        if self.critical:
            print("VALIDATION FAILED — critical issues found.")
            sys.exit(1)
        print("VALIDATION PASSED (warnings, if any, do not block).")
        sys.exit(0)


def validate_products(report, products):
    ids = [p["product_id"] for p in products]
    dupes = [pid for pid, c in Counter(ids).items() if c > 1]
    if dupes:
        report.crit(f"{len(dupes)} duplicate product_id(s) in processed products.csv: {dupes[:5]}...")

    for p in products:
        try:
            price = float(p["price"])
            if price <= 0:
                report.crit(f"Product {p['product_id']}: non-positive price {price}")
        except ValueError:
            report.crit(f"Product {p['product_id']}: non-numeric price")

        try:
            discount = float(p["discount"])
            if not (0 <= discount <= 100):
                report.crit(f"Product {p['product_id']}: discount out of range {discount}")
        except ValueError:
            report.crit(f"Product {p['product_id']}: non-numeric discount")

        try:
            rating = float(p["rating"])
            if not (1.0 <= rating <= 5.0):
                report.crit(f"Product {p['product_id']}: rating out of range {rating}")
        except ValueError:
            report.crit(f"Product {p['product_id']}: non-numeric rating")

        if not p.get("image_url"):
            report.warn(f"Product {p['product_id']}: missing image_url")


def validate_users(report, users):
    ids = [u["user_id"] for u in users]
    dupes = [uid for uid, c in Counter(ids).items() if c > 1]
    if dupes:
        report.crit(f"{len(dupes)} duplicate user_id(s): {dupes[:5]}...")


def validate_events(report, events, valid_user_ids, valid_product_ids):
    ids = [e["event_id"] for e in events]
    dupes = [eid for eid, c in Counter(ids).items() if c > 1]
    if dupes:
        report.crit(f"{len(dupes)} duplicate event_id(s): {dupes[:5]}...")

    broken_user_refs = 0
    broken_product_refs = 0
    invalid_types = 0
    missing_session = 0
    bad_timestamps = 0

    for e in events:
        if e["user_id"] and e["user_id"] not in valid_user_ids:
            broken_user_refs += 1
        if e["product_id"] and e["product_id"] not in valid_product_ids:
            broken_product_refs += 1
        if e["event_type"] not in VALID_EVENT_TYPES:
            invalid_types += 1
        if not e["session_id"]:
            missing_session += 1
        if not e["timestamp"]:
            bad_timestamps += 1

    if broken_user_refs:
        report.crit(f"{broken_user_refs} event(s) reference a user_id not in users.csv")
    if broken_product_refs:
        report.crit(f"{broken_product_refs} event(s) reference a product_id not in products.csv")
    if invalid_types:
        report.crit(f"{invalid_types} event(s) with an event_type outside the defined set")
    if missing_session:
        report.crit(f"{missing_session} event(s) missing session_id")
    if bad_timestamps:
        report.crit(f"{bad_timestamps} event(s) missing timestamp")


def validate_orders(report, orders, valid_user_ids, valid_product_ids):
    ids = [o["order_id"] for o in orders]
    dupes = [oid for oid, c in Counter(ids).items() if c > 1]
    if dupes:
        report.crit(f"{len(dupes)} duplicate order_id(s): {dupes[:5]}...")

    for o in orders:
        if o["user_id"] not in valid_user_ids:
            report.crit(f"Order {o['order_id']}: references unknown user_id {o['user_id']}")
        if o["product_id"] not in valid_product_ids:
            report.crit(f"Order {o['order_id']}: references unknown product_id {o['product_id']}")
        try:
            if int(o["quantity"]) <= 0:
                report.crit(f"Order {o['order_id']}: non-positive quantity")
        except ValueError:
            report.crit(f"Order {o['order_id']}: non-numeric quantity")
        try:
            if float(o["price"]) < 0:
                report.crit(f"Order {o['order_id']}: negative price")
        except ValueError:
            report.crit(f"Order {o['order_id']}: non-numeric price")


def validate_reviews(report, reviews, valid_user_ids, valid_product_ids):
    ids = [r["review_id"] for r in reviews]
    dupes = [rid for rid, c in Counter(ids).items() if c > 1]
    if dupes:
        report.crit(f"{len(dupes)} duplicate review_id(s): {dupes[:5]}...")

    for r in reviews:
        if r["user_id"] not in valid_user_ids:
            report.crit(f"Review {r['review_id']}: references unknown user_id {r['user_id']}")
        if r["product_id"] not in valid_product_ids:
            report.crit(f"Review {r['review_id']}: references unknown product_id {r['product_id']}")
        try:
            rating = int(r["rating"])
            if not (1 <= rating <= 5):
                report.crit(f"Review {r['review_id']}: rating out of range {rating}")
        except ValueError:
            report.crit(f"Review {r['review_id']}: non-numeric rating")


def main():
    products = read_csv(PRODUCTS_CSV)
    users = read_csv(USERS_CSV)
    events = read_csv(EVENTS_CSV)
    orders = read_csv(ORDERS_CSV)
    reviews = read_csv(REVIEWS_CSV)

    report = Report()

    if not products:
        report.crit(f"No processed products found at {PRODUCTS_CSV}")
    if not users:
        report.crit(f"No processed users found at {USERS_CSV}")

    valid_product_ids = {p["product_id"] for p in products}
    valid_user_ids = {u["user_id"] for u in users}

    validate_products(report, products)
    validate_users(report, users)
    validate_events(report, events, valid_user_ids, valid_product_ids)
    validate_orders(report, orders, valid_user_ids, valid_product_ids)
    validate_reviews(report, reviews, valid_user_ids, valid_product_ids)

    report.print_and_exit()


if __name__ == "__main__":
    main()

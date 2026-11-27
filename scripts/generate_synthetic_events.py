"""Generate repeatable shopping sessions biased toward user preferences."""
import csv
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
random.seed(SEED)


def seeded_uuid() -> str:
    """Derive UUIDs from the seeded random generator for repeatable fixtures."""
    return str(uuid.UUID(int=random.getrandbits(128)))

ROOT = Path(__file__).resolve().parent.parent
USERS_PATH = ROOT / "data" / "processed" / "users.csv"
PRODUCTS_PATH = ROOT / "data" / "processed" / "products.csv"
OUT_PATH = ROOT / "data" / "synthetic" / "events.csv"

SESSIONS_PER_USER_RANGE = (1, 6)
SEARCHES_PER_SESSION_RANGE = (1, 4)
IMPRESSIONS_PER_SEARCH_RANGE = (5, 12)
P_CLICK_ON_PREFERRED_IMPRESSION = 0.55
P_CLICK_ON_OTHER_IMPRESSION = 0.12
P_WISHLIST_GIVEN_CLICK = 0.18
P_ADD_TO_CART_GIVEN_CLICK = 0.22
P_PURCHASE_GIVEN_CART = 0.35
P_REFORMULATION_AFTER_SEARCH = 0.20
P_FILTER_USE_PER_SESSION = 0.30
P_SORT_CHANGE_PER_SESSION = 0.15

BASE_DATE = datetime(2026, 6, 1)

QUERY_TEMPLATES = [
    "{color} {subcategory} for {occasion}",
    "{brand} {category}",
    "{fit} {category} under {price_max}",
    "{style} {category}",
    "{category} for {occasion}",
]


def load_users():
    with USERS_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_products():
    with PRODUCTS_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def matches_preference(product, user):
    if not user.get("preferred_category"):
        return False
    same_category = product["category"] == user["preferred_category"]
    same_brand = product["brand"] == user["preferred_brand"]
    pref_colors = (user.get("preferred_colors") or "").split("|")
    same_color = product["color"] in pref_colors
    same_fit = product["fit"] == user.get("preferred_fit")
    return same_category or same_brand or same_color or same_fit


def build_query_text(product, user):
    template = random.choice(QUERY_TEMPLATES)
    price_max = int(float(product["price"]) + random.choice([200, 500, 1000]))
    return template.format(
        color=product["color"], subcategory=product["subcategory"],
        occasion=product["occasion"], brand=product["brand"],
        category=product["category"], fit=product["fit"],
        style=product["style"], price_max=price_max,
    )


def pick_candidate_pool(products, user, n):
    preferred = [p for p in products if matches_preference(p, user)]
    other = [p for p in products if not matches_preference(p, user)]
    random.shuffle(preferred)
    random.shuffle(other)
    n_preferred = min(len(preferred), max(1, n // 2))
    pool = preferred[:n_preferred] + other[: n - n_preferred]
    random.shuffle(pool)
    return pool[:n]


def main():
    users = load_users()
    products = load_products()
    if not products:
        raise SystemExit(
            "No processed products found — run scripts/process_products.py "
            "first."
        )

    events = []
    current_time = BASE_DATE

    def next_ts():
        nonlocal current_time
        current_time += timedelta(seconds=random.randint(5, 240))
        return current_time.isoformat()

    def add_event(user_id, session_id, event_type, product_id=None,
                  query=None, metadata=None):
        events.append({
            "event_id": seeded_uuid(),
            "user_id": user_id,
            "session_id": session_id,
            "timestamp": next_ts(),
            "product_id": product_id or "",
            "query": query or "",
            "event_type": event_type,
            "metadata": metadata or "{}",
        })

    for user in users:
        user_id = user["user_id"]

        if user_id == "U005":
            continue

        n_sessions = random.randint(*SESSIONS_PER_USER_RANGE)
        for _ in range(n_sessions):
            session_id = seeded_uuid()
            n_searches = random.randint(*SEARCHES_PER_SESSION_RANGE)
            cart_product_ids = []

            for search_idx in range(n_searches):
                pool = pick_candidate_pool(
                    products, user, random.randint(*IMPRESSIONS_PER_SEARCH_RANGE)
                )
                anchor_product = pool[0]
                query_text = build_query_text(anchor_product, user)

                add_event(user_id, session_id, "search", query=query_text,
                          metadata=f'{{"result_count": {len(pool)}}}')

                for position, product in enumerate(pool):
                    add_event(user_id, session_id, "impression",
                              product_id=product["product_id"],
                              query=query_text,
                              metadata=f'{{"position": {position}}}')

                    click_prob = (
                        P_CLICK_ON_PREFERRED_IMPRESSION
                        if matches_preference(product, user)
                        else P_CLICK_ON_OTHER_IMPRESSION
                    )
                    if random.random() < click_prob:
                        add_event(user_id, session_id, "click",
                                  product_id=product["product_id"],
                                  query=query_text,
                                  metadata=f'{{"position": {position}}}')

                        if random.random() < P_WISHLIST_GIVEN_CLICK:
                            add_event(user_id, session_id, "wishlist",
                                      product_id=product["product_id"])

                        if random.random() < P_ADD_TO_CART_GIVEN_CLICK:
                            add_event(user_id, session_id, "add_to_cart",
                                      product_id=product["product_id"])
                            cart_product_ids.append(product["product_id"])

                if random.random() < P_FILTER_USE_PER_SESSION:
                    add_event(user_id, session_id, "filter_use", query=query_text,
                              metadata='{"filter": "price"}')
                if random.random() < P_SORT_CHANGE_PER_SESSION:
                    add_event(user_id, session_id, "sort_change", query=query_text,
                              metadata='{"sort": "price_asc"}')

                is_last_search = search_idx == n_searches - 1
                if not is_last_search and random.random() < P_REFORMULATION_AFTER_SEARCH:
                    add_event(user_id, session_id, "query_reformulation",
                              query=query_text)

            for product_id in cart_product_ids:
                if random.random() < P_PURCHASE_GIVEN_CART:
                    add_event(user_id, session_id, "purchase",
                              product_id=product_id)

            add_event(user_id, session_id, "session_exit")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["event_id", "user_id", "session_id", "timestamp",
                  "product_id", "query", "event_type", "metadata"]
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(events)

    by_type = {}
    for e in events:
        by_type[e["event_type"]] = by_type.get(e["event_type"], 0) + 1

    print(f"Wrote {len(events)} synthetic events to {OUT_PATH}")
    print("Breakdown by type:", by_type)


if __name__ == "__main__":
    main()

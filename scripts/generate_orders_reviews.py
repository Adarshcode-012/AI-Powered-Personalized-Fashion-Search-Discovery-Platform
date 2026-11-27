"""Generate orders and reviews from synthetic purchase events."""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
random.seed(SEED)

ROOT = Path(__file__).resolve().parent.parent
EVENTS_PATH = ROOT / "data" / "synthetic" / "events.csv"
PRODUCTS_PATH = ROOT / "data" / "processed" / "products.csv"
ORDERS_OUT = ROOT / "data" / "processed" / "orders.csv"
REVIEWS_OUT = ROOT / "data" / "processed" / "reviews.csv"

P_REVIEW_GIVEN_PURCHASE = 0.45

REVIEW_TEMPLATES_POSITIVE = [
    "Great {subcategory}, fits true to size and the {color} shade looks "
    "even better in person.",
    "Really happy with this {subcategory} — comfortable for {occasion} "
    "wear and good quality {material}.",
    "Solid pick. The {fit} fit works well and it held up after a few washes.",
]
REVIEW_TEMPLATES_NEUTRAL = [
    "Decent {subcategory} for the price, though the {color} shade is a "
    "little different from the photos.",
    "Okay overall — the {fit} fit runs slightly large, sizing down might help.",
]
REVIEW_TEMPLATES_NEGATIVE = [
    "Not what I expected — the {material} feels thinner than described.",
    "Fit was off for me, would size differently next time.",
]


def load_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def review_text_for_rating(rating, product):
    if rating >= 4:
        template = random.choice(REVIEW_TEMPLATES_POSITIVE)
    elif rating == 3:
        template = random.choice(REVIEW_TEMPLATES_NEUTRAL)
    else:
        template = random.choice(REVIEW_TEMPLATES_NEGATIVE)
    return template.format(
        subcategory=product["subcategory"], color=product["color"],
        occasion=product["occasion"], material=product["material"],
        fit=product["fit"],
    )


def main():
    events = load_csv(EVENTS_PATH)
    products = {p["product_id"]: p for p in load_csv(PRODUCTS_PATH)}

    purchase_events = [e for e in events if e["event_type"] == "purchase"]

    orders = []
    reviews = []
    order_id_counter = 1
    review_id_counter = 1

    for e in purchase_events:
        product = products.get(e["product_id"])
        if product is None:
            continue

        price = float(product["price"])
        discount = float(product["discount"])
        quantity = random.choice([1, 1, 1, 2])
        ts = e["timestamp"]

        orders.append({
            "order_id": f"O{order_id_counter:06d}",
            "user_id": e["user_id"],
            "product_id": e["product_id"],
            "quantity": quantity,
            "price": price,
            "discount": discount,
            "timestamp": ts,
        })
        order_id_counter += 1

        if random.random() < P_REVIEW_GIVEN_PURCHASE:
            rating = random.choices(
                [5, 4, 3, 2, 1], weights=[35, 30, 20, 10, 5], k=1
            )[0]
            review_dt = datetime.fromisoformat(ts) + timedelta(
                days=random.randint(3, 21)
            )
            reviews.append({
                "review_id": f"R{review_id_counter:06d}",
                "user_id": e["user_id"],
                "product_id": e["product_id"],
                "rating": rating,
                "review_text": review_text_for_rating(rating, product),
                "timestamp": review_dt.isoformat(),
            })
            review_id_counter += 1

    ORDERS_OUT.parent.mkdir(parents=True, exist_ok=True)
    with ORDERS_OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["order_id", "user_id", "product_id", "quantity",
                           "price", "discount", "timestamp"])
        writer.writeheader()
        writer.writerows(orders)

    with REVIEWS_OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["review_id", "user_id", "product_id", "rating",
                           "review_text", "timestamp"])
        writer.writeheader()
        writer.writerows(reviews)

    print(f"Wrote {len(orders)} orders to {ORDERS_OUT}")
    print(f"Wrote {len(reviews)} reviews to {REVIEWS_OUT}")
    print("DISCLOSURE: all orders and reviews above are synthetic, derived "
          "from synthetic interaction events — not real transactions.")


if __name__ == "__main__":
    main()

"""Clean and validate the raw catalog before writing seed records."""
import csv
import re
from pathlib import Path
from generate_raw_products import CATEGORIES, COLORS

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "products.csv"
PROCESSED_PATH = ROOT / "data" / "processed" / "products.csv"
REPORT_PATH = ROOT / "data" / "processed" / "products_cleaning_report.txt"

CATEGORY_BY_SUBCATEGORY = {
    subcategory.casefold(): category
    for category, subcategories in CATEGORIES.items()
    for subcategory in subcategories
}

CATEGORY_SYNONYMS = {
    "tee": "t-shirts",
    "tees": "t-shirts",
    "t-shirt": "t-shirts",
    "sneaker": "sneakers",
    "party wear": "party",
}


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def normalize_category(raw_value: str) -> str:
    value = normalize_whitespace(raw_value).lower()
    value = CATEGORY_SYNONYMS.get(value, value)
    return value


def parse_bool(raw_value) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    return str(raw_value).strip().lower() in ("true", "1", "yes")


def main():
    if not RAW_PATH.exists():
        raise SystemExit(
            f"Raw data not found at {RAW_PATH}. Run "
            "scripts/generate_raw_products.py first (or supply a real "
            "sourced dataset at that path — see docs/data-sources.md)."
        )

    with RAW_PATH.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    stats = {
        "input_rows": len(rows),
        "invalid_price_flagged": 0,
        "invalid_discount_flagged": 0,
        "missing_color_filled": 0,
        "category_normalized": 0,
        "duplicates_removed": 0,
        "missing_image": 0,
        "output_rows": 0,
    }

    seen_ids = set()
    cleaned = []

    for row in rows:
        pid = row["product_id"].strip()

        if pid in seen_ids:
            stats["duplicates_removed"] += 1
            continue
        seen_ids.add(pid)

        orig_category = row["category"]
        subcategory = normalize_whitespace(row["subcategory"])
        category = CATEGORY_BY_SUBCATEGORY.get(subcategory.casefold(), normalize_category(orig_category))
        if category != orig_category:
            stats["category_normalized"] += 1

        title = normalize_whitespace(row["title"])
        description = normalize_whitespace(row["description"])
        brand = normalize_whitespace(row["brand"])

        color = normalize_whitespace(row["color"]).lower()
        if not color:
            prefix = f"{subcategory} in ".casefold()
            description_text = description.casefold()
            described_color = (
                description_text.removeprefix(prefix).partition(" with ")[0]
                if description_text.startswith(prefix)
                else ""
            )
            color = described_color if described_color in COLORS else "unspecified"
            stats["missing_color_filled"] += 1

        fit = normalize_whitespace(row["fit"]).lower() or "unspecified"
        material = normalize_whitespace(row["material"]).lower()
        occasion = normalize_whitespace(row["occasion"]).lower()
        style = normalize_whitespace(row["style"]).lower()
        gender = normalize_whitespace(row["gender"]).lower()
        season = normalize_whitespace(row["season"]).lower()
        size = normalize_whitespace(row["size"])

        try:
            price = float(row["price"])
        except ValueError:
            price = None
        price_valid = price is not None and price > 0
        if not price_valid:
            stats["invalid_price_flagged"] += 1

        try:
            discount = float(row["discount"])
        except ValueError:
            discount = None
        discount_valid = discount is not None and 0 <= discount <= 100
        if not discount_valid:
            stats["invalid_discount_flagged"] += 1
            discount = None

        try:
            rating = float(row["rating"])
        except ValueError:
            rating = None
        rating_valid = rating is not None and 1.0 <= rating <= 5.0

        availability = parse_bool(row["availability"])

        image_url = row["image_url"].strip()
        if not image_url:
            stats["missing_image"] += 1

        if not price_valid or not rating_valid:
            continue

        cleaned.append({
            "product_id": pid,
            "brand": brand,
            "category": category,
            "subcategory": subcategory,
            "title": title,
            "description": description,
            "color": color,
            "fit": fit,
            "size": size,
            "material": material,
            "occasion": occasion,
            "style": style,
            "gender": gender,
            "season": season,
            "price": round(price, 2),
            "discount": discount if discount_valid else 0,
            "rating": round(rating, 1),
            "availability": availability,
            "image_url": image_url,
        })

    stats["output_rows"] = len(cleaned)

    PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(cleaned[0].keys())
    with PROCESSED_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(cleaned)

    with REPORT_PATH.open("w", encoding="utf-8") as f:
        f.write("Product cleaning report (generated by scripts/process_products.py)\n")
        f.write("=" * 70 + "\n")
        for k, v in stats.items():
            f.write(f"{k}: {v}\n")

    print(f"Processed {stats['output_rows']} / {stats['input_rows']} rows.")
    print(f"Wrote {PROCESSED_PATH}")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()

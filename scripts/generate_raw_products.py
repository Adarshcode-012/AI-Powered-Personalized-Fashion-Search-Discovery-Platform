"""Generate a deterministic synthetic fashion catalog."""
import csv
import random
from pathlib import Path

SEED = 42

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "raw" / "products.csv"

CATEGORIES = {
    "t-shirts": ["Crew Neck Tee", "Graphic Tee", "Henley Tee", "V-Neck Tee"],
    "shirts": ["Oxford Shirt", "Flannel Shirt", "Linen Shirt", "Denim Shirt"],
    "jeans": ["Slim Jeans", "Straight Jeans", "Bootcut Jeans", "Relaxed Jeans"],
    "trousers": ["Chinos", "Cargo Trousers", "Formal Trousers", "Jogger Pants"],
    "dresses": ["Wrap Dress", "Maxi Dress", "Slip Dress", "Shirt Dress"],
    "skirts": ["A-Line Skirt", "Pleated Skirt", "Denim Skirt", "Midi Skirt"],
    "jackets": ["Bomber Jacket", "Denim Jacket", "Blazer", "Windbreaker"],
    "hoodies": ["Pullover Hoodie", "Zip Hoodie", "Oversized Hoodie", "Cropped Hoodie"],
    "sneakers": ["Running Sneakers", "Court Sneakers", "Chunky Sneakers", "Canvas Sneakers"],
    "shoes": ["Derby Shoes", "Loafers", "Oxford Shoes", "Boots"],
    "sandals": ["Slide Sandals", "Strappy Sandals", "Sport Sandals", "Flip-Flops"],
    "accessories": ["Leather Belt", "Canvas Backpack", "Wool Beanie", "Cotton Cap"],
}

BRANDS = [
    "Urbane Fieldwear", "Northline", "Crestwood Co.", "Solstice Apparel",
    "Meridian Supply", "Baseline Athletics", "Alder & Co.", "Driftwood Trail",
    "Fenwick Studio", "Paloma & Rye", "Ridgeline Outfitters", "Verve Athletic",
]

COLORS = ["black", "white", "navy", "grey", "beige", "olive", "maroon",
          "mustard", "sky blue", "charcoal", "cream", "rust"]

FITS = ["regular", "slim", "oversized", "relaxed", "tailored"]

MATERIALS = ["cotton", "polyester", "linen", "denim", "wool blend",
             "cotton blend", "synthetic mesh", "leather"]

OCCASIONS = ["casual", "party", "formal", "sportswear", "wedding",
             "travel", "college", "office", "brunch"]

STYLES = ["streetwear", "minimal", "classic", "athleisure", "bohemian",
          "preppy", "utility"]

GENDERS = ["men", "women", "unisex"]

SEASONS = ["summer", "winter", "monsoon", "all-season"]

SIZES_BY_CATEGORY = {
    "t-shirts": ["XS", "S", "M", "L", "XL", "XXL"],
    "shirts": ["S", "M", "L", "XL", "XXL"],
    "jeans": ["28", "30", "32", "34", "36"],
    "trousers": ["28", "30", "32", "34", "36"],
    "dresses": ["XS", "S", "M", "L", "XL"],
    "skirts": ["XS", "S", "M", "L"],
    "jackets": ["S", "M", "L", "XL"],
    "hoodies": ["S", "M", "L", "XL", "XXL"],
    "sneakers": ["6", "7", "8", "9", "10", "11"],
    "shoes": ["6", "7", "8", "9", "10", "11"],
    "sandals": ["6", "7", "8", "9", "10"],
    "accessories": ["One Size"],
}

PRICE_BANDS = {
    "t-shirts": (399, 1499),
    "shirts": (799, 2499),
    "jeans": (999, 3499),
    "trousers": (899, 2999),
    "dresses": (999, 3999),
    "skirts": (799, 2499),
    "jackets": (1499, 5999),
    "hoodies": (999, 2999),
    "sneakers": (1499, 6999),
    "shoes": (1499, 5999),
    "sandals": (599, 2499),
    "accessories": (299, 1999),
}

N_PRODUCTS = 600


def build_row(idx: int) -> dict:
    category = random.choice(list(CATEGORIES.keys()))
    subcategory = random.choice(CATEGORIES[category])
    brand = random.choice(BRANDS)
    color = random.choice(COLORS)
    fit = random.choice(FITS) if category not in ("accessories",) else ""
    size = random.choice(SIZES_BY_CATEGORY[category])
    material = random.choice(MATERIALS)
    occasion = random.choice(OCCASIONS)
    style = random.choice(STYLES)
    gender = random.choice(GENDERS)
    season = random.choice(SEASONS)

    lo, hi = PRICE_BANDS[category]
    price = round(random.uniform(lo, hi), 2)

    discount_roll = random.random()
    if discount_roll < 0.25:
        discount = 0
    elif discount_roll < 0.85:
        discount = random.choice([10, 15, 20, 25, 30])
    else:
        discount = random.choice([40, 50, 60])

    rating = round(random.uniform(2.5, 5.0), 1)

    availability = random.random() > 0.08

    has_image = random.random() > 0.03
    image_url = (
        f"https://picsum.photos/seed/product{idx}/600/800" if has_image else ""
    )

    title = f"{brand} {color.title()} {subcategory}"
    description = (
        f"{subcategory} in {color} with a {fit or 'standard'} fit, made from "
        f"{material}. Suited for {occasion} occasions, {style} style."
    )

    return {
        "product_id": f"P{idx:05d}",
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
        "price": price,
        "discount": discount,
        "rating": rating,
        "availability": availability,
        "image_url": image_url,
    }


def main():
    random.seed(SEED)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows = [build_row(i) for i in range(1, N_PRODUCTS + 1)]

    messy_indices = random.sample(range(len(rows)), 12)
    for i, mi in enumerate(messy_indices):
        if i % 4 == 0:
            rows[mi]["price"] = -1
        elif i % 4 == 1:
            rows[mi]["discount"] = 150
        elif i % 4 == 2:
            rows[mi]["category"] = "  T-Shirts  "
        else:
            rows[mi]["color"] = ""

    dup = dict(rows[0])
    rows.append(dup)

    fieldnames = list(rows[0].keys())
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} raw product rows to {OUT_PATH}")


if __name__ == "__main__":
    main()

"""Generate the demo personas and additional synthetic users."""
import csv
import random
from pathlib import Path

SEED = 42
random.seed(SEED)

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "processed" / "users.csv"

GENDERS = ["men", "women", "unisex"]
AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54"]
CATEGORIES = ["t-shirts", "shirts", "jeans", "trousers", "dresses",
              "skirts", "jackets", "hoodies", "sneakers", "shoes",
              "sandals", "accessories"]
BRANDS = [
    "Urbane Fieldwear", "Northline", "Crestwood Co.", "Solstice Apparel",
    "Meridian Supply", "Baseline Athletics", "Alder & Co.", "Driftwood Trail",
    "Fenwick Studio", "Paloma & Rye", "Ridgeline Outfitters", "Verve Athletic",
]
COLORS = ["black", "white", "navy", "grey", "beige", "olive", "maroon",
          "mustard", "sky blue", "charcoal", "cream", "rust"]
FITS = ["regular", "slim", "oversized", "relaxed", "tailored"]

DEMO_USERS = [
    {
        "user_id": "U001",
        "gender": "men",
        "age_group": "18-24",
        "preferred_category": "hoodies",
        "preferred_brand": "Baseline Athletics",
        "average_price": 1400.0,
        "preferred_colors": "black|charcoal",
        "preferred_fit": "oversized",
    },
    {
        "user_id": "U002",
        "gender": "men",
        "age_group": "25-34",
        "preferred_category": "sneakers",
        "preferred_brand": "Verve Athletic",
        "average_price": 4800.0,
        "preferred_colors": "white|sky blue",
        "preferred_fit": "regular",
    },
    {
        "user_id": "U003",
        "gender": "women",
        "age_group": "25-34",
        "preferred_category": "shirts",
        "preferred_brand": "Crestwood Co.",
        "average_price": 2200.0,
        "preferred_colors": "beige|cream",
        "preferred_fit": "tailored",
    },
    {
        "user_id": "U004",
        "gender": "women",
        "age_group": "18-24",
        "preferred_category": "dresses",
        "preferred_brand": "Paloma & Rye",
        "average_price": 1900.0,
        "preferred_colors": "maroon|navy",
        "preferred_fit": "regular",
    },
    {
        "user_id": "U005",
        "gender": "unisex",
        "age_group": "35-44",
        "preferred_category": "",
        "preferred_brand": "",
        "average_price": None,
        "preferred_colors": "",
        "preferred_fit": "",
    },
]

N_SYNTHETIC_USERS = 60


def build_generic_user(idx: int) -> dict:
    return {
        "user_id": f"S{idx:04d}",
        "gender": random.choice(GENDERS),
        "age_group": random.choice(AGE_GROUPS),
        "preferred_category": random.choice(CATEGORIES),
        "preferred_brand": random.choice(BRANDS),
        "average_price": round(random.uniform(500, 6000), 2),
        "preferred_colors": "|".join(random.sample(COLORS, k=2)),
        "preferred_fit": random.choice(FITS),
    }


def main():
    rows = list(DEMO_USERS)
    rows += [build_generic_user(i) for i in range(1, N_SYNTHETIC_USERS + 1)]

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} users ({len(DEMO_USERS)} demo + "
          f"{N_SYNTHETIC_USERS} synthetic) to {OUT_PATH}")


if __name__ == "__main__":
    main()

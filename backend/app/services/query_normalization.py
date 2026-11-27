import re

NORMALIZATION_VERSION = "normalize_v1"

WORD_SYNONYMS = {
    "tees": "t-shirts",
    "tee": "t-shirts",
    "tshirt": "t-shirts",
    "tshirts": "t-shirts",
    "sneaker": "sneakers",
    "trainer": "sneakers",
    "trainers": "sneakers",
    "jean": "jeans",
    "trouser": "trousers",
    "short": "shorts",
    "shirt": "shirts",
    "dress": "dresses",
    "skirt": "skirts",
    "jacket": "jackets",
    "hoodie": "hoodies",
    "shoe": "shoes",
    "sandal": "sandals",
    "accessory": "accessories",
}

PHRASE_SYNONYMS = {
    "t shirts": "t-shirts",
    "t shirt": "t-shirts",
    "t-shirt": "t-shirts",
    "party wear": "party",
    "casual wear": "casual",
    "formal wear": "formal",
}


def _normalize_currency_and_numbers(text: str) -> str:
    """Normalize aliases such as 2k and strip thousands separators from prices."""
    text = text.replace("₹", "")
    text = re.sub(r"\brs\.?\s*(?=\d)", "", text, flags=re.IGNORECASE)

    text = re.sub(r"(\d),(\d{3})\b", r"\1\2", text)

    def _expand_k(match: re.Match) -> str:
        number = float(match.group(1))
        return str(int(number * 1000))

    text = re.sub(r"\b(\d+(?:\.\d+)?)k\b", _expand_k, text)
    return text


def _apply_synonyms(text: str) -> str:
    for phrase, replacement in PHRASE_SYNONYMS.items():
        text = re.sub(rf"(?<![\w-]){re.escape(phrase)}(?![\w-])", replacement, text)
    tokens = text.split()
    tokens = [WORD_SYNONYMS.get(tok, tok) for tok in tokens]
    return " ".join(tokens)


def normalize_query(raw_query: str) -> str:
    text = raw_query.lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = _normalize_currency_and_numbers(text)
    text = re.sub(r"[^\w\s.\-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = _apply_synonyms(text)
    return text

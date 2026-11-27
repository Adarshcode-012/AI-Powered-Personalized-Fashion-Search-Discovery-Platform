import re
from functools import lru_cache
from typing import Optional

from sqlalchemy import select, distinct
from sqlalchemy.orm import Session

from app.models.product import Product
from app.schemas.query_intent import QueryIntent, QueryUnderstandingResult
from app.services.query_normalization import normalize_query, NORMALIZATION_VERSION

FALLBACK_PARSER_VERSION = "fallback_v1"
FALLBACK_MAX_CONFIDENCE = 0.5


class _CatalogVocabulary:
    """Cache known attribute values from the seeded catalog."""

    def __init__(self, session: Session):
        def _values(column):
            rows = session.execute(
                select(distinct(column)).where(column.isnot(None))
            ).all()
            return {str(r[0]).lower() for r in rows if r[0]}

        self.categories = _values(Product.category)
        self.brands = _values(Product.brand)
        self.colors = _values(Product.color)
        self.fits = _values(Product.fit)
        self.materials = _values(Product.material)
        self.occasions = _values(Product.occasion)
        self.styles = _values(Product.style)
        self.genders = _values(Product.gender)
        self.seasons = _values(Product.season)

        self.brand_first_tokens = {b.split()[0]: b for b in self.brands}


_vocab_cache: dict[int, _CatalogVocabulary] = {}


def get_vocabulary(session: Session) -> _CatalogVocabulary:
    key = 0
    if key not in _vocab_cache:
        _vocab_cache[key] = _CatalogVocabulary(session)
    return _vocab_cache[key]


def refresh_vocabulary_cache():
    _vocab_cache.clear()


PRICE_UNDER_RE = re.compile(r"\b(?:under|below|less than|upto|up to)\s+(\d+(?:\.\d+)?)")
PRICE_ABOVE_RE = re.compile(r"\b(?:above|over|more than)\s+(\d+(?:\.\d+)?)")
PRICE_BETWEEN_RE = re.compile(
    r"\bbetween\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)"
)
DISCOUNT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*%?\s*(?:off|discount)\b")


def _extract_price_bounds(text: str, warnings: list[str]) -> tuple[Optional[float], Optional[float]]:
    price_min = price_max = None

    between = PRICE_BETWEEN_RE.search(text)
    if between:
        lo, hi = float(between.group(1)), float(between.group(2))
        price_min, price_max = min(lo, hi), max(lo, hi)
        return price_min, price_max

    under = PRICE_UNDER_RE.search(text)
    if under:
        price_max = float(under.group(1))

    above = PRICE_ABOVE_RE.search(text)
    if above:
        price_min = float(above.group(1))

    if price_min is not None and price_max is not None and price_min > price_max:
        warnings.append(
            f"Contradictory price bounds (min={price_min} > max={price_max}) — both dropped."
        )
        return None, None

    return price_min, price_max


def _match_vocabulary_token(tokens: list[str], vocabulary: set[str]) -> Optional[str]:
    for tok in tokens:
        if tok in vocabulary:
            return tok
    return None


def _match_brand(tokens: list[str], vocab: _CatalogVocabulary) -> Optional[str]:
    joined = " ".join(tokens)
    for brand in vocab.brands:
        if brand in joined:
            return brand
    for tok in tokens:
        if tok in vocab.brand_first_tokens:
            return vocab.brand_first_tokens[tok]
    return None


def parse_query_fallback(session: Session, raw_query: str) -> QueryUnderstandingResult:
    warnings: list[str] = []
    normalized = normalize_query(raw_query)
    vocab = get_vocabulary(session)
    tokens = normalized.split()

    price_min, price_max = _extract_price_bounds(normalized, warnings)

    discount_match = DISCOUNT_RE.search(normalized)
    discount = float(discount_match.group(1)) if discount_match else None

    category = _match_vocabulary_token(tokens, vocab.categories)
    color = _match_vocabulary_token(tokens, vocab.colors)
    fit = _match_vocabulary_token(tokens, vocab.fits)
    material = _match_vocabulary_token(tokens, vocab.materials)
    occasion = _match_vocabulary_token(tokens, vocab.occasions)
    style = _match_vocabulary_token(tokens, vocab.styles)
    gender = _match_vocabulary_token(tokens, vocab.genders)
    season = _match_vocabulary_token(tokens, vocab.seasons)
    brand = _match_brand(tokens, vocab)

    matched_something = any([
        category, color, fit, material, occasion, style, gender, season,
        brand, price_min, price_max, discount,
    ])
    if not matched_something:
        warnings.append(
            "No known attribute, brand, or price bound recognized in this "
            "query — fallback parser has low confidence this query has "
            "any extractable structure."
        )

    confidence = FALLBACK_MAX_CONFIDENCE if matched_something else 0.1

    intent = QueryIntent(
        category=category, color=color, fit=fit, material=material,
        occasion=occasion, style=style, gender=gender, season=season,
        brand=brand, price_min=price_min, price_max=price_max,
        discount=discount,
    )

    return QueryUnderstandingResult(
        raw_query=raw_query, normalized_query=normalized, intent=intent,
        parser_type="fallback", parser_version=FALLBACK_PARSER_VERSION,
        confidence=confidence, warnings=warnings, parse_success=True,
    )

from app.repositories.product_repository import (
    get_lexical_candidates, get_products_by_ids_filtered, _popularity_subquery,
)
from app.services.semantic_retrieval_service import semantic_search
from app.search_config import SEMANTIC_WEIGHT, LEXICAL_WEIGHT, SEMANTIC_CANDIDATE_LIMIT, \
    LEXICAL_CANDIDATE_LIMIT


def _minmax_normalize(scores: dict) -> dict:
    if not scores:
        return {}
    values = list(scores.values())
    lo, hi = min(values), max(values)
    if hi == lo:
        return {k: 1.0 for k in scores}
    return {k: (v - lo) / (hi - lo) for k, v in scores.items()}


def retrieve_candidates(session, normalized_query, retrieval_mode):
    """Merge lexical and semantic candidates before filtering."""
    lexical_raw = {}
    semantic_raw = {}

    if retrieval_mode in ("baseline", "hybrid") and normalized_query.strip():
        lexical_raw = dict(get_lexical_candidates(session, normalized_query, LEXICAL_CANDIDATE_LIMIT))

    if retrieval_mode in ("ai", "hybrid") and normalized_query.strip():
        semantic_raw = dict(semantic_search(session, normalized_query, SEMANTIC_CANDIDATE_LIMIT))

    lexical_norm = _minmax_normalize(lexical_raw)
    semantic_norm = _minmax_normalize(semantic_raw)

    all_ids = set(lexical_norm) | set(semantic_norm)
    candidates = {}
    for pid in all_ids:
        lex_score = lexical_norm.get(pid)
        sem_score = semantic_norm.get(pid)

        if retrieval_mode == "baseline":
            combined = lex_score or 0.0
            method = "lexical"
        elif retrieval_mode == "ai":
            combined = sem_score or 0.0
            method = "semantic"
        else:
            combined = (LEXICAL_WEIGHT * (lex_score or 0.0)
                        + SEMANTIC_WEIGHT * (sem_score or 0.0))
            if lex_score is not None and sem_score is not None:
                method = "hybrid"
            elif lex_score is not None:
                method = "lexical_only"
            else:
                method = "semantic_only"

        candidates[pid] = {
            "score": combined, "retrieval_method": method,
            "lexical_score": lexical_raw.get(pid),
            "semantic_score": semantic_raw.get(pid),
        }

    return candidates


def get_filtered_candidates(session, normalized_query, filters, retrieval_mode):
    """Return the complete filtered candidate set for ranking."""
    if retrieval_mode == "baseline":
        from app.repositories.product_repository import search_products
        rows, total, used_trigram_fallback = search_products(
            session, normalized_query, filters, "relevance", 1, 10_000,
        )
        return [
            {
                "product": row,
                "score": float(row.baseline_score) if row.baseline_score is not None else 0.0,
                "retrieval_method": (
                    "lexical_trigram_fallback" if used_trigram_fallback else "lexical"
                ),
                "lexical_score": (
                    float(row.baseline_score) if row.baseline_score is not None else None
                ),
                "semantic_score": None,
            }
            for row in rows
        ]

    candidates = retrieve_candidates(session, normalized_query, retrieval_mode)

    if not candidates:
        from app.repositories.product_repository import search_products
        rows, total, _ = search_products(session, "", filters, "relevance", 1, 10_000)
        return [
            {
                "product": row, "score": float(row.baseline_score or 0),
                "retrieval_method": "browse", "lexical_score": None,
                "semantic_score": None,
            }
            for row in rows
        ]

    product_map = get_products_by_ids_filtered(session, list(candidates.keys()), filters)
    filtered = [
        {
            "product": product_map[pid],
            "score": meta["score"], "retrieval_method": meta["retrieval_method"],
            "lexical_score": meta["lexical_score"], "semantic_score": meta["semantic_score"],
        }
        for pid, meta in candidates.items() if pid in product_map
    ]
    filtered.sort(key=lambda r: (-r["score"], r["product"].product_id))
    return filtered


def search_hybrid(session, normalized_query, filters, retrieval_mode, sort, page, page_size):
    """Retrieve, filter, sort, and paginate products."""
    if retrieval_mode == "baseline":
        from app.repositories.product_repository import search_products
        rows, total, used_trigram_fallback = search_products(
            session, normalized_query, filters, sort, page, page_size,
        )
        annotated = [
            {
                "product": row,
                "score": float(row.baseline_score) if row.baseline_score is not None else 0.0,
                "retrieval_method": (
                    "lexical_trigram_fallback" if used_trigram_fallback else "lexical"
                ),
                "lexical_score": (
                    float(row.baseline_score) if row.baseline_score is not None else None
                ),
                "semantic_score": None,
            }
            for row in rows
        ]
        return annotated, total

    candidates = retrieve_candidates(session, normalized_query, retrieval_mode)

    if not candidates:
        from app.repositories.product_repository import search_products
        rows, total, _ = search_products(session, "", filters, sort, page, page_size)
        annotated = [
            {
                "product": row, "score": float(row.baseline_score or 0),
                "retrieval_method": "browse", "lexical_score": None,
                "semantic_score": None,
            }
            for row in rows
        ]
        return annotated, total

    product_map = get_products_by_ids_filtered(session, list(candidates.keys()), filters)
    filtered_candidates = {pid: meta for pid, meta in candidates.items() if pid in product_map}
    total = len(filtered_candidates)

    if sort == "price_asc":
        ordered_ids = sorted(filtered_candidates, key=lambda pid: float(product_map[pid].price))
    elif sort == "price_desc":
        ordered_ids = sorted(filtered_candidates, key=lambda pid: -float(product_map[pid].price))
    elif sort == "rating":
        ordered_ids = sorted(
            filtered_candidates, key=lambda pid: (-(float(product_map[pid].rating or 0)), pid),
        )
    elif sort == "popularity":
        pop_stmt = _popularity_subquery().select()
        pop_rows = session.execute(pop_stmt).all()
        pop_map = {r.product_id: r.popularity_score for r in pop_rows}
        ordered_ids = sorted(
            filtered_candidates, key=lambda pid: (-(pop_map.get(pid, 0) or 0), pid),
        )
    else:
        ordered_ids = sorted(
            filtered_candidates, key=lambda pid: (-filtered_candidates[pid]["score"], pid),
        )

    start = (page - 1) * page_size
    page_ids = ordered_ids[start:start + page_size]

    results = [
        {
            "product": product_map[pid],
            "score": filtered_candidates[pid]["score"],
            "retrieval_method": filtered_candidates[pid]["retrieval_method"],
            "lexical_score": filtered_candidates[pid]["lexical_score"],
            "semantic_score": filtered_candidates[pid]["semantic_score"],
        }
        for pid in page_ids
    ]
    return results, total

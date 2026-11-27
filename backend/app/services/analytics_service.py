from sqlalchemy.orm import Session

from app.repositories import analytics_repository as repo


def kpi_summary(session: Session, date_from=None, date_to=None, search_mode=None) -> dict:
    return repo.get_kpi_summary(session, date_from, date_to, search_mode)


def search_funnel(session: Session, date_from=None, date_to=None) -> dict:
    return repo.get_search_funnel(session, date_from, date_to)


def query_performance(session: Session, limit=30, min_sessions=1, date_from=None, date_to=None):
    return repo.get_query_performance(session, limit, min_sessions, date_from, date_to)


def zero_result_queries(session: Session, limit=30, date_from=None, date_to=None):
    return repo.get_zero_result_queries(session, limit, date_from, date_to)


def reformulation_analysis(session: Session, date_from=None, date_to=None):
    return repo.get_reformulation_analysis(session, date_from, date_to)


def product_performance(session: Session, limit=20, min_impressions=3, category=None,
                         date_from=None, date_to=None):
    return repo.get_product_performance(session, limit, min_impressions, category,
                                         date_from, date_to)


def _build_observations(summary: dict, funnel: dict, inventory: dict, shown_products: list) -> list:
    """Summarize observed changes using the returned metrics."""
    obs = []
    search_count = summary.get("search_count") or 0
    if search_count == 0:
        obs.append("This query has no recorded search events in the selected range.")
        return obs

    zero_rate = (summary.get("zero_result_count") or 0) / search_count
    if zero_rate > 0:
        obs.append(
            f"{summary['zero_result_count']}/{search_count} searches for this query "
            f"returned zero results ({round(zero_rate * 100, 1)}%)."
        )

    sessions = funnel.get("sessions_clicked") or 0
    total_sessions = summary.get("sessions") or 0
    if total_sessions:
        click_rate = sessions / total_sessions
        obs.append(
            f"{sessions}/{total_sessions} sessions that searched this query clicked a "
            f"result ({round(click_rate * 100, 1)}%)."
        )
        if click_rate < 0.3:
            obs.append(
                "Click-through for this query is well below the site-wide baseline "
                "(see /analytics/search KPI summary) — worth checking result relevance "
                "and query understanding for this specific query."
            )

    if inventory.get("matching_products", 0) == 0:
        obs.append(
            "No catalog products matched this query's leading term by simple "
            "title/category substring match — possible catalog/inventory gap "
            "(this is a coarse check, not the actual retrieval logic)."
        )
    elif inventory.get("available_products", 0) < inventory.get("matching_products", 0):
        unavailable = inventory["matching_products"] - inventory["available_products"]
        obs.append(
            f"{unavailable} of {inventory['matching_products']} roughly-matching "
            f"catalog products are currently unavailable."
        )

    low_rated_shown = [p for p in shown_products if p.get("rating") is not None and p["rating"] < 3.5]
    if shown_products and len(low_rated_shown) / len(shown_products) > 0.3:
        obs.append(
            f"{len(low_rated_shown)}/{len(shown_products)} products actually shown for "
            f"this query have a rating below 3.5 — worth checking whether ranking is "
            f"surfacing weak-quality products for this query."
        )

    zero_click_shown = [p for p in shown_products if p.get("clicks", 0) == 0]
    if shown_products and len(zero_click_shown) == len(shown_products):
        obs.append(
            "None of the products shown for this query received a click in any "
            "session that searched it."
        )

    if not obs:
        obs.append(
            "No specific issue stood out from this coarse check — this query's "
            "metrics are broadly consistent with a functioning result."
        )
    return obs


def root_cause_report(session: Session, query: str) -> dict:
    data = repo.get_root_cause_data(session, query)
    summary, funnel = data["summary"], data["funnel"]
    inventory, shown = data["inventory"], data["shown_products"]

    return {
        "query": query,
        "search_count": summary["search_count"] or 0,
        "sessions": summary["sessions"] or 0,
        "avg_result_count": float(summary["avg_result_count"]) if summary["avg_result_count"] is not None else None,
        "zero_result_count": summary["zero_result_count"] or 0,
        "sessions_clicked": funnel["sessions_clicked"] or 0,
        "sessions_added_to_cart": funnel["sessions_added_to_cart"] or 0,
        "sessions_purchased": funnel["sessions_purchased"] or 0,
        "matching_catalog_products": inventory["matching_products"] or 0,
        "matching_catalog_available": inventory["available_products"] or 0,
        "avg_matching_price": float(inventory["avg_price"]) if inventory["avg_price"] is not None else None,
        "avg_matching_rating": float(inventory["avg_rating"]) if inventory["avg_rating"] is not None else None,
        "shown_products": shown,
        "observations": _build_observations(summary, funnel, inventory, shown),
    }

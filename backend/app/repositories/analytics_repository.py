from sqlalchemy import text
from sqlalchemy.orm import Session


def _session_filter_sql(alias: str = "e") -> str:
    """Build an optional date filter for the selected events alias."""
    return f"({alias}.timestamp >= :date_from OR :date_from IS NULL) " \
           f"AND ({alias}.timestamp < :date_to_exclusive OR :date_to_exclusive IS NULL)"


def _params(date_from: str = None, date_to: str = None, **extra) -> dict:
    return {
        "date_from": date_from,
        "date_to_exclusive": (f"{date_to}"[:10] + " 23:59:59.999999") if date_to else None,
        **extra,
    }


def get_kpi_summary(session: Session, date_from: str = None, date_to: str = None,
                     search_mode: str = None) -> dict:
    mode_filter = "AND (metadata->>'retrieval_mode') = :search_mode" if search_mode else ""
    params = _params(date_from, date_to, search_mode=search_mode)

    row = session.execute(text(f"""
        WITH search_ev AS (
            SELECT session_id, user_id, (metadata->>'result_count')::int AS result_count
            FROM events e
            WHERE event_type = 'search' AND {_session_filter_sql()} {mode_filter}
        ),
        search_sessions AS (SELECT DISTINCT session_id FROM search_ev),
        purchase_ev AS (
            SELECT session_id FROM events e
            WHERE event_type = 'purchase' AND {_session_filter_sql()}
        ),
        impression_ev AS (
            SELECT session_id FROM events e
            WHERE event_type = 'impression' AND {_session_filter_sql()}
        ),
        click_ev AS (
            SELECT session_id FROM events e
            WHERE event_type = 'click' AND {_session_filter_sql()}
        ),
        atc_ev AS (
            SELECT session_id FROM events e
            WHERE event_type = 'add_to_cart' AND {_session_filter_sql()}
        ),
        reformulation_ev AS (
            SELECT 1 FROM events e
            WHERE event_type = 'query_reformulation' AND {_session_filter_sql()}
        ),
        filter_use_sessions AS (
            SELECT DISTINCT session_id FROM events e
            WHERE event_type = 'filter_use' AND {_session_filter_sql()}
        ),
        session_engagement AS (
            SELECT ss.session_id,
                   EXISTS(SELECT 1 FROM click_ev c WHERE c.session_id = ss.session_id)
                       AS clicked,
                   EXISTS(SELECT 1 FROM atc_ev a WHERE a.session_id = ss.session_id)
                       AS added_to_cart,
                   EXISTS(SELECT 1 FROM purchase_ev p WHERE p.session_id = ss.session_id)
                       AS purchased,
                   EXISTS(SELECT 1 FROM filter_use_sessions f WHERE f.session_id = ss.session_id)
                       AS filtered
            FROM search_sessions ss
        ),
        click_positions AS (
            SELECT (metadata->>'position')::numeric AS position
            FROM events e
            WHERE event_type = 'click' AND metadata ? 'position' AND {_session_filter_sql()}
        ),
        attributed_orders AS (
            SELECT o.price, o.quantity
            FROM events e
            JOIN search_sessions ss ON ss.session_id = e.session_id
            JOIN orders o
              ON o.user_id = e.user_id AND o.product_id = e.product_id
                 AND o.timestamp = e.timestamp
            WHERE e.event_type = 'purchase' AND {_session_filter_sql()}
        )
        SELECT
          (SELECT count(*) FROM search_sessions) AS search_sessions,
          (SELECT count(*) FROM session_engagement WHERE purchased)
            AS search_sessions_with_purchase,
          (SELECT count(*) FROM impression_ev) AS impressions,
          (SELECT count(*) FROM click_ev) AS clicks,
          (SELECT count(*) FROM atc_ev) AS add_to_cart_events,
          (SELECT count(*) FROM session_engagement WHERE NOT clicked AND NOT added_to_cart
             AND NOT purchased) AS abandoned_sessions,
          (SELECT count(*) FROM search_ev WHERE result_count IS NOT NULL)
            AS searches_with_known_result_count,
          (SELECT count(*) FROM search_ev WHERE result_count = 0) AS zero_result_searches,
          (SELECT count(*) FROM search_ev) AS total_searches,
          (SELECT count(*) FROM session_engagement WHERE added_to_cart)
            AS search_sessions_with_atc,
          (SELECT count(*) FROM reformulation_ev) AS reformulations,
          (SELECT round(avg(position), 2) FROM click_positions) AS avg_clicked_position,
          (SELECT count(*) FROM session_engagement WHERE filtered) AS sessions_with_filter,
          (SELECT round(sum(price * quantity)::numeric, 2) FROM attributed_orders)
            AS attributed_revenue
    """), params).mappings().first()

    d = dict(row)
    ss = d["search_sessions"] or 0
    d["search_to_purchase_conversion_pct"] = (
        round(100.0 * d["search_sessions_with_purchase"] / ss, 2) if ss else None)
    d["search_ctr_pct"] = (
        round(100.0 * d["clicks"] / d["impressions"], 2) if d["impressions"] else None)
    d["atc_rate_pct_of_impressions"] = (
        round(100.0 * d["add_to_cart_events"] / d["impressions"], 2)
        if d["impressions"] else None)
    d["abandonment_rate_pct"] = (
        round(100.0 * d["abandoned_sessions"] / ss, 2) if ss else None)
    d["zero_result_rate_pct"] = (
        round(100.0 * d["zero_result_searches"] / d["searches_with_known_result_count"], 2)
        if d["searches_with_known_result_count"] else None)
    d["search_to_cart_pct"] = (
        round(100.0 * d["search_sessions_with_atc"] / ss, 2) if ss else None)
    d["reformulation_rate_pct"] = (
        round(100.0 * d["reformulations"] / d["total_searches"], 2)
        if d["total_searches"] else None)
    d["filter_usage_rate_pct"] = (
        round(100.0 * d["sessions_with_filter"] / ss, 2) if ss else None)
    d["revenue_per_search_session"] = (
        round(float(d["attributed_revenue"]) / ss, 2)
        if ss and d["attributed_revenue"] else None)
    if d["attributed_revenue"] is not None:
        d["attributed_revenue"] = float(d["attributed_revenue"])
    if d["avg_clicked_position"] is not None:
        d["avg_clicked_position"] = float(d["avg_clicked_position"])
    return d


def get_search_funnel(session: Session, date_from: str = None, date_to: str = None) -> dict:
    params = _params(date_from, date_to)
    row = session.execute(text(f"""
        WITH session_flags AS (
          SELECT
            session_id,
            max(CASE WHEN event_type = 'search'      THEN 1 ELSE 0 END) AS has_search,
            max(CASE WHEN event_type = 'impression'  THEN 1 ELSE 0 END) AS has_impression,
            max(CASE WHEN event_type = 'click'       THEN 1 ELSE 0 END) AS has_click,
            max(CASE WHEN event_type = 'wishlist'    THEN 1 ELSE 0 END) AS has_wishlist,
            max(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END) AS has_atc,
            max(CASE WHEN event_type = 'purchase'    THEN 1 ELSE 0 END) AS has_purchase
          FROM events e
          WHERE {_session_filter_sql()}
          GROUP BY session_id
        )
        SELECT
          sum(has_search) AS search_sessions,
          sum(CASE WHEN has_search=1 AND has_impression=1 THEN 1 ELSE 0 END) AS to_impression,
          sum(CASE WHEN has_search=1 AND has_click=1 THEN 1 ELSE 0 END) AS to_click,
          sum(CASE WHEN has_search=1 AND (has_wishlist=1 OR has_atc=1) THEN 1 ELSE 0 END)
            AS to_wishlist_or_cart,
          sum(CASE WHEN has_search=1 AND has_purchase=1 THEN 1 ELSE 0 END) AS to_purchase
        FROM session_flags
    """), params).mappings().first()

    d = dict(row)
    ss = d["search_sessions"] or 0
    for k in ("to_impression", "to_click", "to_wishlist_or_cart", "to_purchase"):
        d[f"pct_{k}"] = round(100.0 * d[k] / ss, 2) if ss else None
    return d


def get_query_performance(session: Session, limit: int = 30, min_sessions: int = 1,
                           date_from: str = None, date_to: str = None) -> list:
    params = _params(date_from, date_to, limit=limit, min_sessions=min_sessions)
    rows = session.execute(text(f"""
        WITH search_events AS (
          SELECT event_id, session_id, user_id, query, timestamp,
                 (metadata->>'result_count')::int AS result_count
          FROM events e
          WHERE event_type = 'search' AND query IS NOT NULL AND query <> ''
            AND {_session_filter_sql()}
        ),
        per_query_sessions AS (
          SELECT query, session_id FROM search_events GROUP BY query, session_id
        ),
        clicks AS (
          SELECT query, session_id, count(*) AS n_clicks
          FROM events WHERE event_type = 'click' AND query IS NOT NULL
          GROUP BY query, session_id
        ),
        atc AS (
          SELECT query, session_id, count(*) AS n_atc
          FROM events WHERE event_type = 'add_to_cart' AND query IS NOT NULL
          GROUP BY query, session_id
        ),
        purchases AS (
          SELECT DISTINCT pq.query, p.session_id
          FROM events p
          JOIN per_query_sessions pq ON pq.session_id = p.session_id
          WHERE p.event_type = 'purchase'
        ),
        purchase_event_counts AS (
          SELECT pq.query, p.session_id, count(*) AS n_purchases
          FROM events p
          JOIN per_query_sessions pq ON pq.session_id = p.session_id
          WHERE p.event_type = 'purchase'
          GROUP BY pq.query, p.session_id
        )
        SELECT
          se.query,
          count(*) AS search_count,
          count(DISTINCT se.user_id) FILTER (WHERE se.user_id IS NOT NULL) AS unique_users,
          count(DISTINCT se.session_id) AS unique_sessions,
          round(avg(se.result_count), 1) AS avg_result_count,
          round(100.0 * count(*) FILTER (WHERE se.result_count = 0) / NULLIF(count(*), 0), 2)
            AS zero_result_rate_pct,
          coalesce(sum(c.n_clicks), 0) AS clicks,
          coalesce(sum(a.n_atc), 0) AS add_to_cart_events,
          coalesce(sum(pec.n_purchases), 0) AS purchase_events,
          count(DISTINCT pu.session_id) AS converting_sessions,
          round(100.0 * count(DISTINCT pu.session_id)
                / NULLIF(count(DISTINCT se.session_id), 0), 2) AS conversion_rate_pct
        FROM search_events se
        LEFT JOIN clicks c ON c.query = se.query AND c.session_id = se.session_id
        LEFT JOIN atc a ON a.query = se.query AND a.session_id = se.session_id
        LEFT JOIN purchases pu ON pu.query = se.query AND pu.session_id = se.session_id
        LEFT JOIN purchase_event_counts pec
          ON pec.query = se.query AND pec.session_id = se.session_id
        GROUP BY se.query
        HAVING count(DISTINCT se.session_id) >= :min_sessions
        ORDER BY search_count DESC
        LIMIT :limit
    """), params).mappings().all()
    return [dict(r) for r in rows]


def get_zero_result_queries(session: Session, limit: int = 30,
                             date_from: str = None, date_to: str = None) -> list:
    params = _params(date_from, date_to, limit=limit)
    rows = session.execute(text(f"""
        SELECT query, count(*) AS zero_result_count,
               count(DISTINCT user_id) FILTER (WHERE user_id IS NOT NULL) AS unique_users
        FROM events e
        WHERE event_type = 'search' AND metadata ? 'result_count'
          AND (metadata->>'result_count')::int = 0
          AND {_session_filter_sql()}
        GROUP BY query
        ORDER BY zero_result_count DESC
        LIMIT :limit
    """), params).mappings().all()
    return [dict(r) for r in rows]


def get_reformulation_analysis(session: Session, date_from: str = None,
                                date_to: str = None) -> dict:
    params = _params(date_from, date_to)
    summary = session.execute(text(f"""
        SELECT
          (SELECT count(*) FROM events e WHERE event_type = 'query_reformulation'
             AND {_session_filter_sql()}) AS reformulation_events,
          (SELECT count(*) FROM events e WHERE event_type = 'search'
             AND {_session_filter_sql()}) AS total_searches
    """), params).mappings().first()
    d = dict(summary)
    d["reformulation_rate_pct"] = (
        round(100.0 * d["reformulation_events"] / d["total_searches"], 2)
        if d["total_searches"] else None)

    pairs = session.execute(text(f"""
        WITH ordered_searches AS (
          SELECT session_id, query, timestamp,
            lag(query) OVER (PARTITION BY session_id ORDER BY timestamp) AS prev_query,
            lag(timestamp) OVER (PARTITION BY session_id ORDER BY timestamp) AS prev_timestamp
          FROM events e
          WHERE event_type = 'search' AND query IS NOT NULL AND {_session_filter_sql()}
        ),
        reformulation_pairs AS (
          SELECT prev_query AS original_query, query AS reformulated_query
          FROM ordered_searches
          WHERE prev_query IS NOT NULL AND prev_query <> query
        )
        SELECT original_query, reformulated_query, count(*) AS occurrences
        FROM reformulation_pairs
        GROUP BY original_query, reformulated_query
        ORDER BY occurrences DESC
        LIMIT 20
    """), params).mappings().all()
    d["pairs"] = [dict(r) for r in pairs]

    conv = session.execute(text(f"""
        WITH session_flags AS (
          SELECT session_id,
            max(CASE WHEN event_type = 'query_reformulation' THEN 1 ELSE 0 END) AS reformulated,
            max(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS purchased
          FROM events e
          WHERE event_type IN ('search', 'query_reformulation', 'purchase')
            AND {_session_filter_sql()}
          GROUP BY session_id
        )
        SELECT reformulated = 1 AS had_reformulation, count(*) AS sessions,
               sum(purchased) AS purchased
        FROM session_flags
        GROUP BY reformulated
    """), params).mappings().all()
    with_r = next((r for r in conv if r["had_reformulation"]), None)
    without_r = next((r for r in conv if not r["had_reformulation"]), None)
    d["conversion_with_reformulation_pct"] = (
        round(100.0 * with_r["purchased"] / with_r["sessions"], 2)
        if with_r and with_r["sessions"] else None)
    d["conversion_without_reformulation_pct"] = (
        round(100.0 * without_r["purchased"] / without_r["sessions"], 2)
        if without_r and without_r["sessions"] else None)
    return d


def get_product_performance(session: Session, limit: int = 20, min_impressions: int = 3,
                             category: str = None,
                             date_from: str = None, date_to: str = None) -> list:
    params = _params(date_from, date_to, limit=limit, min_impressions=min_impressions,
                      category=category)
    category_filter = "AND p.category = :category" if category else ""
    rows = session.execute(text(f"""
        WITH impressions AS (
          SELECT product_id, count(*) AS n_impressions
          FROM events e WHERE event_type = 'impression' AND product_id IS NOT NULL
            AND {_session_filter_sql()}
          GROUP BY product_id
        ),
        clicks AS (
          SELECT product_id, count(*) AS n_clicks
          FROM events e WHERE event_type = 'click' AND product_id IS NOT NULL
            AND {_session_filter_sql()}
          GROUP BY product_id
        ),
        purchases AS (
          SELECT product_id, count(*) AS n_purchases
          FROM events e WHERE event_type = 'purchase' AND product_id IS NOT NULL
            AND {_session_filter_sql()}
          GROUP BY product_id
        )
        SELECT
          p.product_id, p.title, p.category, p.price, p.rating, p.availability,
          coalesce(i.n_impressions, 0) AS impressions,
          coalesce(c.n_clicks, 0) AS clicks,
          round(100.0 * coalesce(c.n_clicks, 0) / NULLIF(i.n_impressions, 0), 2) AS ctr_pct,
          coalesce(pu.n_purchases, 0) AS purchases
        FROM products p
        JOIN impressions i ON i.product_id = p.product_id
        LEFT JOIN clicks c ON c.product_id = p.product_id
        LEFT JOIN purchases pu ON pu.product_id = p.product_id
        WHERE i.n_impressions >= :min_impressions {category_filter}
        ORDER BY ctr_pct ASC NULLS LAST
        LIMIT :limit
    """), params).mappings().all()
    return [
        {**dict(r), "price": float(r["price"]), "rating": float(r["rating"]) if r["rating"] is not None else None}
        for r in rows
    ]


def get_root_cause_data(session: Session, query: str) -> dict:
    params = {"target_query": query}

    summary = session.execute(text("""
        SELECT count(*) AS search_count, count(DISTINCT session_id) AS sessions,
               round(avg((metadata->>'result_count')::int), 1) AS avg_result_count,
               count(*) FILTER (WHERE (metadata->>'result_count')::int = 0) AS zero_result_count
        FROM events WHERE event_type = 'search' AND query = :target_query
    """), params).mappings().first()

    funnel = session.execute(text("""
        WITH target_sessions AS (
          SELECT DISTINCT session_id FROM events
          WHERE event_type = 'search' AND query = :target_query
        ),
        flags AS (
          SELECT ts.session_id,
            max(CASE WHEN e.event_type='click' THEN 1 ELSE 0 END) AS clicked,
            max(CASE WHEN e.event_type='add_to_cart' THEN 1 ELSE 0 END) AS atc,
            max(CASE WHEN e.event_type='purchase' THEN 1 ELSE 0 END) AS purchased
          FROM target_sessions ts
          LEFT JOIN events e ON e.session_id = ts.session_id
          GROUP BY ts.session_id
        )
        SELECT sum(clicked) AS sessions_clicked, sum(atc) AS sessions_added_to_cart,
               sum(purchased) AS sessions_purchased
        FROM flags
    """), params).mappings().first()

    inventory = session.execute(text("""
        SELECT count(*) AS matching_products,
               count(*) FILTER (WHERE availability) AS available_products,
               round(avg(price), 2) AS avg_price, round(avg(rating), 2) AS avg_rating
        FROM products
        WHERE title ILIKE '%' || split_part(:target_query, ' ', 1) || '%'
           OR category ILIKE '%' || split_part(:target_query, ' ', 1) || '%'
    """), params).mappings().first()

    shown = session.execute(text("""
        WITH target_sessions AS (
          SELECT DISTINCT session_id FROM events
          WHERE event_type = 'search' AND query = :target_query
        ),
        shown AS (
          SELECT e.product_id, count(*) AS n_impressions
          FROM events e JOIN target_sessions ts ON ts.session_id = e.session_id
          WHERE e.event_type = 'impression' AND e.product_id IS NOT NULL
          GROUP BY e.product_id
        )
        SELECT p.product_id, p.title, p.category, p.price, p.rating, p.availability,
          s.n_impressions AS impressions,
          (SELECT count(*) FROM events c WHERE c.product_id = p.product_id
             AND c.event_type = 'click'
             AND c.session_id IN (SELECT session_id FROM target_sessions)) AS clicks,
          (SELECT count(*) FROM events pu WHERE pu.product_id = p.product_id
             AND pu.event_type = 'purchase'
             AND pu.session_id IN (SELECT session_id FROM target_sessions)) AS purchases
        FROM shown s JOIN products p ON p.product_id = s.product_id
        ORDER BY p.rating ASC NULLS LAST
    """), params).mappings().all()

    return {
        "summary": dict(summary),
        "funnel": dict(funnel),
        "inventory": dict(inventory),
        "shown_products": [
            {**dict(r), "price": float(r["price"]),
             "rating": float(r["rating"]) if r["rating"] is not None else None,
             "ctr_pct": (round(100.0 * r["clicks"] / r["impressions"], 2)
                         if r["impressions"] else None)}
            for r in shown
        ],
    }

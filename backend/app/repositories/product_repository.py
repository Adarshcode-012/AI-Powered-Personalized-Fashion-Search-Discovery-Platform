from typing import Optional, Tuple, List
from sqlalchemy import select, func, and_, or_, case, literal_column
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.event import Event
from app.search_config import TS_RANK_WEIGHTS, TRIGRAM_FALLBACK_THRESHOLD, \
    TRIGRAM_SIMILARITY_MIN


def _apply_filters(stmt, filters):
    conditions = []

    if filters.availability_only:
        conditions.append(Product.availability.is_(True))
    if filters.category:
        conditions.append(Product.category == filters.category)
    if filters.subcategory:
        conditions.append(func.lower(Product.subcategory) == filters.subcategory.lower())
    if filters.brand:
        conditions.append(func.lower(Product.brand) == filters.brand.lower())
    if filters.color:
        conditions.append(Product.color == filters.color)
    if filters.fit:
        conditions.append(Product.fit == filters.fit)
    if filters.size:
        conditions.append(Product.size == filters.size)
    if filters.occasion:
        conditions.append(Product.occasion == filters.occasion)
    if filters.gender:
        conditions.append(Product.gender == filters.gender)
    if filters.material:
        conditions.append(Product.material == filters.material)
    if filters.style:
        conditions.append(Product.style == filters.style)
    if filters.season:
        conditions.append(Product.season == filters.season)
    if filters.price_min is not None:
        conditions.append(Product.price >= filters.price_min)
    if filters.price_max is not None:
        conditions.append(Product.price <= filters.price_max)
    if filters.discount_min is not None:
        conditions.append(Product.discount >= filters.discount_min)

    if conditions:
        stmt = stmt.where(and_(*conditions))
    return stmt


def _popularity_subquery():
    weight_expr = case(
        (Event.event_type == "purchase", 5),
        (Event.event_type == "add_to_cart", 2),
        (Event.event_type == "click", 1),
        else_=0,
    )
    return (
        select(
            Event.product_id.label("product_id"),
            func.sum(weight_expr).label("popularity_score"),
        )
        .where(Event.product_id.isnot(None))
        .group_by(Event.product_id)
        .subquery()
    )


def search_products(
    session: Session,
    query_text: str,
    filters,
    sort: str,
    page: int,
    page_size: int,
) -> Tuple[List[Product], int, bool]:
    """Return the current page, total count, and whether trigram fallback was used."""
    used_trigram_fallback = False
    has_query = bool(query_text.strip())

    popularity_sq = _popularity_subquery()

    if has_query:
        tsquery = func.plainto_tsquery("english", query_text)
        rank_expr = func.ts_rank_cd(
            literal_column(f"ARRAY{TS_RANK_WEIGHTS}::float4[]"),
            Product.search_vector, tsquery,
        )
        base_stmt = select(
            Product, rank_expr.label("baseline_score"),
            literal_column("1").label("match_source"),
        ).where(Product.search_vector.op("@@")(tsquery))
        base_stmt = _apply_filters(base_stmt, filters)

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        with session.no_autoflush:
            total = session.execute(count_stmt).scalar_one()

        if total < TRIGRAM_FALLBACK_THRESHOLD:
            used_trigram_fallback = True
            similarity_expr = func.strict_word_similarity(query_text, Product.title)
            fallback_stmt = select(
                Product, similarity_expr.label("baseline_score"),
                literal_column("2").label("match_source"),
            ).where(similarity_expr >= TRIGRAM_SIMILARITY_MIN)
            fallback_stmt = _apply_filters(fallback_stmt, filters)

            fulltext_ids_stmt = select(Product.product_id).where(
                Product.search_vector.op("@@")(tsquery)
            )
            fallback_stmt = fallback_stmt.where(
                Product.product_id.notin_(fulltext_ids_stmt)
            )

            combined = base_stmt.union_all(fallback_stmt).subquery()
            final_stmt = select(combined)
            total = session.execute(
                select(func.count()).select_from(combined)
            ).scalar_one()
        else:
            final_stmt = select(base_stmt.subquery())
    else:
        base_stmt = select(
            Product, Product.rating.label("baseline_score"),
            literal_column("1").label("match_source"),
        )
        base_stmt = _apply_filters(base_stmt, filters)
        total = session.execute(
            select(func.count()).select_from(base_stmt.subquery())
        ).scalar_one()
        final_stmt = select(base_stmt.subquery())

    final_cols = final_stmt.selected_columns

    if sort == "price_asc":
        final_stmt = final_stmt.order_by(final_cols.price.asc(), final_cols.product_id.asc())
    elif sort == "price_desc":
        final_stmt = final_stmt.order_by(final_cols.price.desc(), final_cols.product_id.asc())
    elif sort == "rating":
        final_stmt = final_stmt.order_by(final_cols.rating.desc().nulls_last(),
                                          final_cols.product_id.asc())
    elif sort == "popularity":
        final_stmt = final_stmt.outerjoin(
            popularity_sq, popularity_sq.c.product_id == final_cols.product_id
        ).order_by(
            func.coalesce(popularity_sq.c.popularity_score, 0).desc(),
            final_cols.product_id.asc(),
        )
    else:
        final_stmt = final_stmt.order_by(final_cols.match_source.asc(),
                                          final_cols.baseline_score.desc().nulls_last(),
                                          final_cols.product_id.asc())

    paginated_stmt = final_stmt.limit(page_size).offset((page - 1) * page_size)
    rows = session.execute(paginated_stmt).all()

    return rows, total, used_trigram_fallback


def get_lexical_candidates(session: Session, query_text: str, limit: int, filters=None) -> List[Tuple[str, float]]:
    """Return raw full-text scores for matching products."""
    if not query_text.strip():
        return []
    tsquery = func.plainto_tsquery("english", query_text)
    rank_expr = func.ts_rank_cd(
        literal_column(f"ARRAY{TS_RANK_WEIGHTS}::float4[]"),
        Product.search_vector, tsquery,
    )
    stmt = (
        select(Product.product_id, rank_expr.label("score"))
        .where(Product.search_vector.op("@@")(tsquery))
        .order_by(rank_expr.desc(), Product.product_id)
        .limit(limit)
    )
    if filters is not None:
        stmt = _apply_filters(stmt, filters)
    rows = session.execute(stmt).all()
    return [(pid, float(score)) for pid, score in rows]


def get_products_by_ids_filtered(session: Session, product_ids, filters) -> dict:
    if not product_ids:
        return {}
    stmt = select(Product).where(Product.product_id.in_(product_ids))
    stmt = _apply_filters(stmt, filters)
    rows = session.execute(stmt).scalars().all()
    return {p.product_id: p for p in rows}


def get_product_by_id(session: Session, product_id: str) -> Optional[Product]:
    stmt = select(Product).where(Product.product_id == product_id)
    return session.execute(stmt).scalar_one_or_none()

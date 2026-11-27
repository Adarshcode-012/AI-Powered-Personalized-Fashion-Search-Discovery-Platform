"""Validate the seeded database for analytics and write a quality report."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import text  # noqa: E402
from app.db import engine  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT / "data" / "processed" / "analytics-validation.md"

VALID_EVENT_TYPES = {
    "search", "impression", "click", "wishlist", "add_to_cart", "purchase",
    "query_reformulation", "filter_use", "sort_change", "session_exit",
}
PRODUCT_SCOPED_TYPES = {"impression", "click", "wishlist", "add_to_cart", "purchase"}
QUERY_SCOPED_TYPES = {"search", "query_reformulation"}


class Report:
    def __init__(self):
        self.critical = []
        self.warnings = []
        self.stats = {}

    def crit(self, msg):
        self.critical.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def scalar(conn, sql, **params):
    return conn.execute(text(sql), params).scalar()


def run(report: Report):
    with engine.connect() as conn:
        report.stats["events"] = scalar(conn, "SELECT count(*) FROM events")
        report.stats["orders"] = scalar(conn, "SELECT count(*) FROM orders")
        report.stats["products"] = scalar(conn, "SELECT count(*) FROM products")

        dupes = scalar(conn, "SELECT count(*) - count(DISTINCT event_id) FROM events")
        if dupes and dupes > 0:
            report.crit(f"{dupes} duplicate event_id values found (should be impossible — PK).")

        n = scalar(conn, "SELECT count(*) FROM events WHERE timestamp IS NULL")
        if n:
            report.crit(f"{n} events have a NULL timestamp.")

        rows = conn.execute(text(
            "SELECT DISTINCT event_type FROM events"
        )).all()
        invalid_types = {r[0] for r in rows} - VALID_EVENT_TYPES
        if invalid_types:
            report.crit(f"Invalid event_type values present: {sorted(invalid_types)}")

        n = scalar(conn, "SELECT count(*) FROM events WHERE session_id IS NULL OR session_id = ''")
        if n:
            report.crit(f"{n} events have no session_id (required — docs/analytics-requirements.md).")

        n = scalar(conn, """
            SELECT count(*) FROM events c
            WHERE c.event_type = 'click' AND c.product_id IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM events i
                WHERE i.event_type = 'impression' AND i.session_id = c.session_id
                  AND i.product_id = c.product_id
              )
        """)
        if n:
            report.warn(f"{n} click events have no matching impression event "
                        f"(same session + product) — CTR-by-position analysis "
                        f"undercounts these.")

        n = scalar(conn, """
            SELECT count(*) FROM events e
            WHERE e.event_type = 'purchase' AND e.product_id IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM products p WHERE p.product_id = e.product_id)
        """)
        if n:
            report.crit(f"{n} purchase events reference a product_id not in `products` "
                        f"(should be impossible — FK with ON DELETE SET NULL).")

        n = scalar(conn, "SELECT count(*) FROM orders WHERE price < 0 OR quantity <= 0")
        if n:
            report.crit(f"{n} orders have price < 0 or quantity <= 0 (CHECK constraint should "
                        f"have prevented this).")

        now = datetime.now(timezone.utc)
        n = scalar(conn, "SELECT count(*) FROM events WHERE timestamp > :now", now=now)
        if n:
            report.warn(f"{n} events have a timestamp in the future relative to validation "
                        f"run time ({now.isoformat()}).")

        for et in PRODUCT_SCOPED_TYPES:
            n = scalar(conn,
                       "SELECT count(*) FROM events WHERE event_type = :et AND product_id IS NULL",
                       et=et)
            if n:
                report.warn(f"{n} '{et}' events have no product_id "
                            f"(product-scoped per docs/analytics-requirements.md §2).")

        for et in QUERY_SCOPED_TYPES:
            n = scalar(conn,
                       "SELECT count(*) FROM events WHERE event_type = :et "
                       "AND (query IS NULL OR query = '')",
                       et=et)
            if n:
                report.warn(f"{n} '{et}' events have no query text "
                            f"(query-scoped per docs/analytics-requirements.md §2).")

        n = scalar(conn, """
            SELECT count(*) FROM events e
            WHERE e.event_type = 'purchase'
              AND NOT EXISTS (
                SELECT 1 FROM orders o
                WHERE o.user_id = e.user_id AND o.product_id = e.product_id
                  AND o.timestamp = e.timestamp
              )
        """)
        if n:
            report.warn(f"{n} purchase events could not be matched to an order via "
                        f"(user_id, product_id, timestamp) — revenue attribution will "
                        f"undercount these.")

        n = scalar(conn, """
            SELECT count(*) FROM events
            WHERE metadata IS NOT NULL AND jsonb_typeof(metadata) != 'object'
        """)
        if n:
            report.crit(f"{n} events have non-object JSONB metadata (likely double-encoded "
                        f"JSON string — see docs/decisions.md D-P6-2).")


def render_report(report: Report) -> str:
    lines = [
        "# Event Data Quality Report — StyleSearch AI",
        "",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()} "
        f"by `scripts/validate_analytics_data.py` — regenerated on every run, "
        f"never hand-edited.",
        "",
        "**Disclosure:** the underlying event/order/review data in this database "
        "is synthetic interaction data (`scripts/generate_synthetic_events.py`) "
        "unless it was produced by live traffic against a running instance of "
        "this API — see [Demo data](../../README.md#demo-data).",
        "",
        "## Volume",
        "",
        f"- Events: {report.stats.get('events')}",
        f"- Orders: {report.stats.get('orders')}",
        f"- Products: {report.stats.get('products')}",
        "",
        "## Critical findings",
        "",
    ]
    if report.critical:
        lines += [f"- ❌ {m}" for m in report.critical]
    else:
        lines.append("- None.")
    lines += ["", "## Warnings", ""]
    if report.warnings:
        lines += [f"- ⚠️ {m}" for m in report.warnings]
    else:
        lines.append("- None.")
    lines += [
        "",
        "## What this checks (and doesn't)",
        "",
        "This validates the *database*, after seeding/live traffic — it is "
        "complementary to `scripts/validate_data.py`, which validates the "
        "processed CSVs *before* they reach the database (Phase 2). A problem "
        "caught here that isn't caught there indicates either a live-traffic "
        "issue or a seeding-pipeline bug (as D-P6-2 was).",
        "",
    ]
    return "\n".join(lines) + "\n"


def main():
    report = Report()
    run(report)
    REPORT_PATH.write_text(render_report(report), encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    print(f"Critical: {len(report.critical)}, Warnings: {len(report.warnings)}")
    for m in report.critical:
        print(f"  CRITICAL: {m}")
    for m in report.warnings:
        print(f"  WARNING: {m}")
    if report.critical:
        sys.exit(1)


if __name__ == "__main__":
    main()

"""Add PostgreSQL full-text search and trigram indexes."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '1ec87234d0d9'
down_revision: Union[str, Sequence[str], None] = '32aeddb9e240'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.execute("""
        ALTER TABLE products
        ADD COLUMN search_vector tsvector
        GENERATED ALWAYS AS (
            setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
            setweight(to_tsvector('english', coalesce(brand, '') || ' ' ||
                                   coalesce(category, '') || ' ' ||
                                   coalesce(subcategory, '')), 'B') ||
            setweight(to_tsvector('english', coalesce(color, '') || ' ' ||
                                   coalesce(fit, '') || ' ' ||
                                   coalesce(material, '') || ' ' ||
                                   coalesce(occasion, '') || ' ' ||
                                   coalesce(style, '')), 'C') ||
            setweight(to_tsvector('english', coalesce(description, '')), 'D')
        ) STORED
    """)

    op.execute(
        "CREATE INDEX ix_products_search_vector ON products "
        "USING GIN (search_vector)"
    )

    op.execute(
        "CREATE INDEX ix_products_title_trgm ON products "
        "USING GIN (title gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_products_title_trgm")
    op.execute("DROP INDEX IF EXISTS ix_products_search_vector")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS search_vector")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")

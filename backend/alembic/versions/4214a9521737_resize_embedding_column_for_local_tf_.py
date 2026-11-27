"""Resize product vectors to match the local TF-IDF/SVD model."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '4214a9521737'
down_revision: Union[str, Sequence[str], None] = '1ec87234d0d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_DIM = 256


def upgrade() -> None:
    op.execute(f"ALTER TABLE products ALTER COLUMN embedding TYPE vector({NEW_DIM})")


def downgrade() -> None:
    op.execute("ALTER TABLE products ALTER COLUMN embedding TYPE vector(1536)")

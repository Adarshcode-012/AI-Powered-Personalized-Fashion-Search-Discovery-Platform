"""Add experiment lifecycle fields and exposure records."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '77e9b4c91ff3'
down_revision: Union[str, Sequence[str], None] = '4214a9521737'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('experiment_exposures',
    sa.Column('exposure_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('experiment_id', sa.String(), nullable=False),
    sa.Column('subject_id', sa.String(), nullable=False),
    sa.Column('subject_type', sa.String(), nullable=False),
    sa.Column('session_id', sa.String(), nullable=True),
    sa.Column('variant', sa.String(), nullable=False),
    sa.Column('context', sa.String(), nullable=False),
    sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
    sa.ForeignKeyConstraint(['experiment_id'], ['experiments.experiment_id'], ),
    sa.PrimaryKeyConstraint('exposure_id')
    )
    op.create_index(op.f('ix_experiment_exposures_experiment_id'), 'experiment_exposures', ['experiment_id'], unique=False)
    op.create_index(op.f('ix_experiment_exposures_session_id'), 'experiment_exposures', ['session_id'], unique=False)
    op.create_index(op.f('ix_experiment_exposures_subject_id'), 'experiment_exposures', ['subject_id'], unique=False)
    op.add_column('experiments', sa.Column('hypothesis', sa.Text(), nullable=True))
    op.add_column('experiments', sa.Column('control_variant', sa.String(), nullable=True))
    op.add_column('experiments', sa.Column('treatment_variant', sa.String(), nullable=True))
    op.add_column('experiments', sa.Column('traffic_allocation', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('experiments', sa.Column('secondary_metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column('experiments', 'secondary_metrics')
    op.drop_column('experiments', 'traffic_allocation')
    op.drop_column('experiments', 'treatment_variant')
    op.drop_column('experiments', 'control_variant')
    op.drop_column('experiments', 'hypothesis')
    op.drop_index(op.f('ix_experiment_exposures_subject_id'), table_name='experiment_exposures')
    op.drop_index(op.f('ix_experiment_exposures_session_id'), table_name='experiment_exposures')
    op.drop_index(op.f('ix_experiment_exposures_experiment_id'), table_name='experiment_exposures')
    op.drop_table('experiment_exposures')

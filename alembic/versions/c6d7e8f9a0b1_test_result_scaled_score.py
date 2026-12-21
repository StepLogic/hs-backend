"""test_results.scaled_score: estimated SAT score for full mocks

Revision ID: c6d7e8f9a0b1
Revises: b5c6d7e8f9a0
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c6d7e8f9a0b1"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f9a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # app.migrations.run_safe_migrations() adds this at startup, so it may exist.
    existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("test_results")}
    if "scaled_score" not in existing:
        with op.batch_alter_table("test_results") as batch:
            batch.add_column(sa.Column("scaled_score", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("test_results") as batch:
        batch.drop_column("scaled_score")

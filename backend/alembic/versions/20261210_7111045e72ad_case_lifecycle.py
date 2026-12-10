"""case closure and removal from the demo inbox"""

import sqlalchemy as sa

from alembic import op

revision = "7111045e72ad"
down_revision = "3540f8b28680"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("closed_at", sa.DateTime(timezone=True)))
    op.add_column("cases", sa.Column("removed_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("cases", "removed_at")
    op.drop_column("cases", "closed_at")

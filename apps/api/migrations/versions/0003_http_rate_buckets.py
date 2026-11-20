"""Добавить общий счётчик ограничиваемых HTTP-запросов."""

import sqlalchemy as sa
from alembic import op

revision = "0003_http_rate_buckets"
down_revision = "0002_polls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "http_rate_buckets",
        sa.Column("scope", sa.String(20), primary_key=True),
        sa.Column("subject", sa.String(64), primary_key=True),
        sa.Column("window_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("hits", sa.Integer(), nullable=False),
    )
    op.create_index("ix_http_rate_window_at", "http_rate_buckets", ["window_at"])


def downgrade() -> None:
    op.drop_table("http_rate_buckets")

"""Создать опросы, варианты и голоса."""

import sqlalchemy as sa
from alembic import op

revision = "0002_polls"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "polls",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(10), nullable=False),
        sa.Column("question", sa.String(120), nullable=False),
        sa.Column("state", sa.String(6), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("creator_ref", sa.String(255), nullable=False),
        sa.Column("create_key", sa.String(255), nullable=False),
        sa.UniqueConstraint("code", name="uq_polls_code"),
        sa.UniqueConstraint(
            "creator_ref", "create_key", name="uq_polls_creator_create_key"
        ),
        sa.CheckConstraint("char_length(code) = 10", name="ck_polls_code_length"),
        sa.CheckConstraint(
            "char_length(question) >= 1", name="ck_polls_question_length"
        ),
        sa.CheckConstraint(
            "(state = 'draft' AND opened_at IS NULL AND closed_at IS NULL) OR "
            "(state = 'open' AND opened_at IS NOT NULL AND closed_at IS NULL) OR "
            "(state = 'closed' AND opened_at IS NOT NULL AND closed_at IS NOT NULL)",
            name="ck_polls_state_timestamps",
        ),
    )
    op.create_index("ix_polls_expires_at", "polls", ["expires_at"])
    op.create_table(
        "options",
        sa.Column("poll_id", sa.Uuid(), primary_key=True),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(48), nullable=False),
        sa.ForeignKeyConstraint(
            ["poll_id"], ["polls.id"], name="fk_options_poll", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("poll_id", "position", name="uq_options_poll_position"),
        sa.CheckConstraint("position BETWEEN 0 AND 5", name="ck_options_position"),
        sa.CheckConstraint("char_length(label) >= 1", name="ck_options_label_length"),
    )
    op.create_table(
        "votes",
        sa.Column("poll_id", sa.Uuid(), primary_key=True),
        sa.Column("voter_ref", sa.String(255), primary_key=True),
        sa.Column("option_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["poll_id", "option_id"],
            ["options.poll_id", "options.id"],
            name="fk_votes_option",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_votes_poll_option", "votes", ["poll_id", "option_id"])


def downgrade() -> None:
    op.drop_index("ix_votes_poll_option", table_name="votes")
    op.drop_table("votes")
    op.drop_table("options")
    op.drop_index("ix_polls_expires_at", table_name="polls")
    op.drop_table("polls")

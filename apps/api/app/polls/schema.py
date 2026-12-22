from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    Uuid,
)

metadata = MetaData()

polls = Table(
    "polls",
    metadata,
    Column("id", Uuid(), primary_key=True),
    Column("code", String(10), nullable=False),
    Column("question", String(120), nullable=False),
    Column("state", String(6), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("opened_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("creator_ref", String(255), nullable=False),
    Column("create_key", String(255), nullable=False),
    UniqueConstraint("code", name="uq_polls_code"),
    UniqueConstraint("creator_ref", "create_key", name="uq_polls_creator_create_key"),
    CheckConstraint("char_length(code) = 10", name="ck_polls_code_length"),
    CheckConstraint("char_length(question) >= 1", name="ck_polls_question_length"),
    CheckConstraint(
        "(state = 'draft' AND opened_at IS NULL AND closed_at IS NULL) OR "
        "(state = 'open' AND opened_at IS NOT NULL AND closed_at IS NULL) OR "
        "(state = 'closed' AND opened_at IS NOT NULL AND closed_at IS NOT NULL)",
        name="ck_polls_state_timestamps",
    ),
    Index("ix_polls_expires_at", "expires_at"),
)

options = Table(
    "options",
    metadata,
    Column(
        "poll_id",
        Uuid(),
        ForeignKey("polls.id", name="fk_options_poll", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("id", Uuid(), primary_key=True),
    Column("position", Integer(), nullable=False),
    Column("label", String(48), nullable=False),
    UniqueConstraint("poll_id", "position", name="uq_options_poll_position"),
    CheckConstraint("position BETWEEN 0 AND 5", name="ck_options_position"),
    CheckConstraint("char_length(label) >= 1", name="ck_options_label_length"),
)

votes = Table(
    "votes",
    metadata,
    Column("poll_id", Uuid(), primary_key=True),
    Column("voter_ref", String(255), primary_key=True),
    Column("option_id", Uuid(), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    ForeignKeyConstraint(
        ["poll_id", "option_id"],
        ["options.poll_id", "options.id"],
        name="fk_votes_option",
        ondelete="CASCADE",
    ),
    Index("ix_votes_poll_option", "poll_id", "option_id"),
)


rate_buckets = Table(
    "http_rate_buckets",
    metadata,
    Column("scope", String(20), primary_key=True),
    Column("subject", String(64), primary_key=True),
    Column("window_at", DateTime(timezone=True), primary_key=True),
    Column("hits", Integer, nullable=False),
    Index("ix_http_rate_window_at", "window_at"),
)

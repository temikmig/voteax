from collections.abc import Sequence
from datetime import timedelta
from secrets import choice
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, Row, and_, func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.polls.domain import (
    CreatedPoll,
    Option,
    Poll,
    PollConflict,
    PollNotFound,
    PollState,
    PollValidation,
    ResultRow,
    Results,
    Vote,
    validate_poll,
)
from app.polls.schema import options, polls, votes

_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def _code() -> str:
    return "".join(choice(_CODE_ALPHABET) for _ in range(10))


def _poll(row: Row[Any]) -> Poll:
    return Poll(
        row.id,
        row.code,
        row.question,
        PollState(row.state),
        row.created_at,
        row.opened_at,
        row.closed_at,
        row.expires_at,
    )


def _options(connection: Connection, poll_id: UUID) -> tuple[Option, ...]:
    rows = connection.execute(
        select(options).where(options.c.poll_id == poll_id).order_by(options.c.position)
    )
    return tuple(Option(row.id, row.position, row.label) for row in rows)


def _locked_poll(connection: Connection, code: str, *, shared: bool) -> Poll:
    row = connection.execute(
        select(polls).where(polls.c.code == code).with_for_update(read=shared)
    ).one_or_none()
    if row is None:
        raise PollNotFound(code)
    poll = _poll(row)
    if (
        poll.expires_at
        <= connection.execute(select(func.clock_timestamp())).scalar_one()
    ):
        raise PollNotFound(code)
    return poll


def _results(connection: Connection, code: str, *, active_only: bool = True) -> Results:
    counted = polls.join(options, options.c.poll_id == polls.c.id).outerjoin(
        votes,
        and_(votes.c.poll_id == options.c.poll_id, votes.c.option_id == options.c.id),
    )
    query = (
        select(
            polls,
            options.c.id.label("option_id"),
            options.c.position,
            options.c.label,
            func.count(votes.c.option_id).label("vote_count"),
        )
        .select_from(counted)
        .where(polls.c.code == code)
        .group_by(polls.c.id, options.c.poll_id, options.c.id)
        .order_by(options.c.position)
    )
    if active_only:
        query = query.where(polls.c.expires_at > func.statement_timestamp())
    rows = connection.execute(query).all()
    if not rows:
        raise PollNotFound(code)
    return Results(
        _poll(rows[0]),
        tuple(
            ResultRow(Option(row.option_id, row.position, row.label), row.vote_count)
            for row in rows
        ),
    )


def _existing_vote(
    connection: Connection, poll_id: UUID, voter_ref: str
) -> Vote | None:
    row = connection.execute(
        select(votes.c.option_id, votes.c.created_at).where(
            votes.c.poll_id == poll_id, votes.c.voter_ref == voter_ref
        )
    ).one_or_none()
    return None if row is None else Vote(row.option_id, row.created_at, False)


def _same_vote(vote: Vote, option_id: UUID) -> Vote:
    if vote.option_id != option_id:
        raise PollConflict("already_voted")
    return vote


class PollService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine.execution_options(isolation_level="READ COMMITTED")

    def create_poll(
        self, creator_ref: str, create_key: str, question: str, labels: Sequence[str]
    ) -> CreatedPoll:
        question, normalized_labels = validate_poll(question, labels)
        with self.engine.begin() as connection:
            created_at = connection.execute(select(func.clock_timestamp())).scalar_one()
            for _ in range(10):
                row = connection.execute(
                    insert(polls)
                    .values(
                        id=uuid4(),
                        code=_code(),
                        question=question,
                        state=PollState.DRAFT,
                        creator_ref=creator_ref,
                        create_key=create_key,
                        created_at=created_at,
                        expires_at=created_at + timedelta(days=7),
                    )
                    .on_conflict_do_nothing()
                    .returning(polls)
                ).one_or_none()
                if row is not None:
                    poll = _poll(row)
                    created_options = tuple(
                        Option(uuid4(), position, label)
                        for position, label in enumerate(normalized_labels)
                    )
                    connection.execute(
                        insert(options),
                        [
                            dict(
                                poll_id=poll.id,
                                id=entry.id,
                                position=entry.position,
                                label=entry.label,
                            )
                            for entry in created_options
                        ],
                    )
                    return CreatedPoll(poll, created_options, True)
                existing = connection.execute(
                    select(polls).where(
                        polls.c.creator_ref == creator_ref,
                        polls.c.create_key == create_key,
                    )
                ).one_or_none()
                if existing is not None:
                    poll = _poll(existing)
                    if (
                        poll.expires_at
                        <= connection.execute(
                            select(func.clock_timestamp())
                        ).scalar_one()
                    ):
                        raise PollNotFound(poll.code)
                    stored_options = _options(connection, poll.id)
                    if poll.question != question or (
                        tuple(option.label for option in stored_options)
                        != normalized_labels
                    ):
                        raise PollConflict("key_reused")
                    return CreatedPoll(poll, stored_options, False)
            raise RuntimeError("Could not allocate a unique poll code")

    def _open_poll(self, connection: Connection, code: str) -> Poll:
        poll = _locked_poll(connection, code, shared=False)
        if poll.state is PollState.OPEN:
            return poll
        if poll.state is not PollState.DRAFT:
            raise PollConflict("invalid_transition")
        row = connection.execute(
            update(polls)
            .where(polls.c.id == poll.id)
            .values(state=PollState.OPEN, opened_at=func.clock_timestamp())
            .returning(polls)
        ).one()
        return _poll(row)

    def open_poll(self, code: str) -> Poll:
        with self.engine.begin() as connection:
            return self._open_poll(connection, code)

    def open_details(self, code: str) -> CreatedPoll:
        with self.engine.begin() as connection:
            poll = self._open_poll(connection, code)
            return CreatedPoll(poll, _options(connection, poll.id), False)

    def close_poll(self, code: str) -> Results:
        with self.engine.begin() as connection:
            poll = _locked_poll(connection, code, shared=False)
            if poll.state is PollState.DRAFT:
                raise PollConflict("invalid_transition")
            if poll.state is PollState.OPEN:
                connection.execute(
                    update(polls)
                    .where(polls.c.id == poll.id)
                    .values(state=PollState.CLOSED, closed_at=func.clock_timestamp())
                )
            return _results(connection, code, active_only=False)

    def cast_vote(self, code: str, voter_ref: str, option_id: UUID) -> Vote:
        with self.engine.begin() as connection:
            poll = _locked_poll(connection, code, shared=True)
            existing = _existing_vote(connection, poll.id, voter_ref)
            if existing is not None:
                return _same_vote(existing, option_id)
            if poll.state is not PollState.OPEN:
                raise PollConflict("poll_not_open")
            available = connection.execute(
                select(options.c.id).where(
                    options.c.poll_id == poll.id, options.c.id == option_id
                )
            ).scalar_one_or_none()
            if available is None:
                raise PollValidation("option_id", "invalid_option")
            added = connection.execute(
                insert(votes)
                .values(
                    poll_id=poll.id,
                    voter_ref=voter_ref,
                    option_id=option_id,
                    created_at=func.clock_timestamp(),
                )
                .on_conflict_do_nothing(
                    index_elements=[votes.c.poll_id, votes.c.voter_ref]
                )
                .returning(votes.c.option_id, votes.c.created_at)
            ).one_or_none()
            if added is not None:
                return Vote(added.option_id, added.created_at, True)
            existing = _existing_vote(connection, poll.id, voter_ref)
            if existing is None:
                raise RuntimeError("Conflicting vote is missing")
            return _same_vote(existing, option_id)

    def get_details(self, code: str) -> CreatedPoll:
        with self.engine.begin() as connection:
            rows = connection.execute(
                select(
                    polls,
                    options.c.id.label("option_id"),
                    options.c.position,
                    options.c.label,
                )
                .join(options, options.c.poll_id == polls.c.id)
                .where(
                    polls.c.code == code,
                    polls.c.expires_at > func.statement_timestamp(),
                )
                .order_by(options.c.position)
            ).all()
            if not rows:
                raise PollNotFound(code)
            return CreatedPoll(
                _poll(rows[0]),
                tuple(Option(row.option_id, row.position, row.label) for row in rows),
                False,
            )

    def get_vote(self, code: str, voter_ref: str) -> Vote | None:
        with self.engine.begin() as connection:
            poll = _locked_poll(connection, code, shared=True)
            return _existing_vote(connection, poll.id, voter_ref)

    def get_results(self, code: str) -> Results:
        with self.engine.begin() as connection:
            return _results(connection, code)

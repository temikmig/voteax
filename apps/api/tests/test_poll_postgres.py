import os
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, event, func, select, text, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.schema import CreateSchema, DropSchema

from app.db import configure_runtime_engine
from app.polls.domain import (
    CreatedPoll,
    PollConflict,
    PollNotFound,
    PollState,
    PollValidation,
)
from app.polls.schema import metadata, options, polls, votes
from app.polls.service import PollService


@pytest.fixture(scope="session")
def postgres_engine() -> Iterator[Engine]:
    url = os.getenv("VOTEAX_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("VOTEAX_TEST_POSTGRES_URL is not configured")
    admin = create_engine(url)
    assert admin.dialect.name == "postgresql"
    assert admin.url.host in {"127.0.0.1", "localhost", "::1"}
    assert admin.url.database == "poll_integration_test"
    schema = f"poll_stage3_{uuid4().hex}"
    scoped_url = admin.url.update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(scoped_url, pool_size=25)
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    try:
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv(
                "VOTEAX_MIGRATION_DATABASE_URL",
                scoped_url.render_as_string(hide_password=False),
            )
            command.upgrade(config, "0002_polls")
            prior_service = PollService(engine)
            prior = create_open(prior_service, "previous-revision")
            prior_option = prior.options[1]
            prior_service.cast_vote(prior.poll.code, "previous-voter", prior_option.id)
            previous_total = prior_service.close_poll(prior.poll.code)
            command.upgrade(config, "head")
        current_service = PollService(engine)
        assert current_service.get_results(prior.poll.code) == previous_total
        preserved_vote = current_service.get_vote(prior.poll.code, "previous-voter")
        assert preserved_vote is not None
        assert preserved_vote.option_id == prior_option.id
        with engine.begin() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert revision == "0003_http_rate_buckets"
            connection.execute(polls.delete().where(polls.c.id == prior.poll.id))
            assert (
                compare_metadata(MigrationContext.configure(connection), metadata) == []
            )
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def service(postgres_engine: Engine) -> PollService:
    with postgres_engine.begin() as connection:
        connection.execute(votes.delete())
        connection.execute(options.delete())
        connection.execute(polls.delete())
    return PollService(postgres_engine)


def create_open(service: PollService, key: str = "key") -> CreatedPoll:
    created = service.create_poll("creator", key, "Вопрос", ["Да", "Нет"])
    service.open_poll(created.poll.code)
    return created


def test_runtime_transaction_bounds_lock_wait_and_releases_connection(
    postgres_engine: Engine,
) -> None:
    bounded = create_engine(postgres_engine.url, pool_size=1, max_overflow=0)
    configure_runtime_engine(bounded)
    try:
        with postgres_engine.begin() as holder:
            holder.exec_driver_sql("LOCK TABLE polls IN ACCESS EXCLUSIVE MODE")
            with pytest.raises(OperationalError) as failure:
                with bounded.begin() as contender:
                    assert (
                        contender.exec_driver_sql("SHOW statement_timeout").scalar_one()
                        == "5s"
                    )
                    contender.execute(select(polls.c.id))
            assert failure.value.orig.sqlstate == "55P03"
        with bounded.begin() as connection:
            assert connection.exec_driver_sql("SHOW lock_timeout").scalar_one() == "2s"
            connection.execute(select(polls.c.id))
    finally:
        bounded.dispose()


def test_create_normalizes_and_retries_idempotently(service: PollService) -> None:
    first = service.create_poll(
        "creator", "key", "  Cafe\u0301  vote ", [" Да ", "Нет"]
    )
    assert first.poll.question == "Café vote"
    assert first.options[0].label == "Да"
    retry = service.create_poll("creator", "key", "Café vote", ["Да", "Нет"])
    assert retry.created is False
    assert retry.poll.id == first.poll.id
    with pytest.raises(PollConflict, match="key_reused"):
        service.create_poll("creator", "key", "Другое", ["Да", "Нет"])
    with pytest.raises(PollValidation):
        service.create_poll("creator", "duplicate", "Вопрос", [" Да", "да "])


def test_concurrent_create_and_code_collision(
    service: PollService, monkeypatch: pytest.MonkeyPatch
) -> None:
    rendezvous = threading.Barrier(2)

    def before_insert(conn, cursor, statement, params, context, executemany):
        if statement.startswith("INSERT INTO polls"):
            rendezvous.wait(timeout=5)

    event.listen(service.engine, "before_cursor_execute", before_insert)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [
                pool.submit(service.create_poll, "host", "same", "Q", ["A", "B"])
                for _ in range(2)
            ]
            created, retried = sorted(
                (job.result(timeout=8) for job in requests),
                key=lambda result: not result.created,
            )
    finally:
        event.remove(service.engine, "before_cursor_execute", before_insert)
    assert created.created and not retried.created
    assert retried.poll.id == created.poll.id
    assert retried.options == created.options

    replacement = "2222222222" if created.poll.code != "2222222222" else "3333333333"
    codes = iter((created.poll.code, replacement))
    monkeypatch.setattr("app.polls.service._code", lambda: next(codes))
    other = service.create_poll("another_host", "same", "Q", ["A", "B"])
    assert other.poll.code == replacement


def test_simultaneous_different_choices_one_wins(service: PollService) -> None:
    created = create_open(service)
    code = created.poll.code
    rendezvous = threading.Barrier(2)

    def before_vote_insert(conn, cursor, statement, params, context, executemany):
        if statement.startswith("INSERT INTO votes"):
            rendezvous.wait(timeout=5)

    def cast(option_id):
        try:
            return service.cast_vote(code, "same", option_id)
        except PollConflict as error:
            return error.code

    event.listen(service.engine, "before_cursor_execute", before_vote_insert)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcome = list(pool.map(cast, (option.id for option in created.options)))
    finally:
        event.remove(service.engine, "before_cursor_execute", before_vote_insert)
    assert outcome.count("already_voted") == 1
    accepted = next(result for result in outcome if not isinstance(result, str))
    receipt = service.get_vote(code, "same")
    assert receipt is not None
    assert (receipt.option_id, receipt.created_at) == (
        accepted.option_id,
        accepted.created_at,
    )
    assert service.get_results(code).total == 1


def test_duplicate_votes_and_100_distinct_sessions(service: PollService) -> None:
    poll = create_open(service)
    option_ids = [option.id for option in poll.options]
    with ThreadPoolExecutor(max_workers=20) as pool:
        attempts = list(
            pool.map(
                lambda _: service.cast_vote(poll.poll.code, "same", option_ids[0]),
                range(20),
            )
        )
    assert sum(vote.created for vote in attempts) == 1
    assert all(vote.option_id == option_ids[0] for vote in attempts)
    with ThreadPoolExecutor(max_workers=20) as pool:
        list(
            pool.map(
                lambda index: service.cast_vote(
                    poll.poll.code, f"voter-{index}", option_ids[index % 2]
                ),
                range(100),
            )
        )
    results = service.get_results(poll.poll.code)
    assert results.total == 101
    assert [row.count for row in results.rows] == [51, 50]
    assert sum(results.percentages) == 100


def test_vote_conflicts_wrong_option_and_closed_retry(service: PollService) -> None:
    poll = create_open(service)
    foreign = create_open(service, "foreign")
    with pytest.raises(PollValidation, match="invalid_option"):
        service.cast_vote(poll.poll.code, "voter", foreign.options[0].id)
    service.cast_vote(poll.poll.code, "voter", poll.options[0].id)
    with pytest.raises(PollConflict, match="already_voted"):
        service.cast_vote(poll.poll.code, "voter", poll.options[1].id)
    final = service.close_poll(poll.poll.code)
    retry = service.cast_vote(poll.poll.code, "voter", poll.options[0].id)
    assert final.total == 1
    assert retry.created is False
    with pytest.raises(PollConflict, match="poll_not_open"):
        service.cast_vote(poll.poll.code, "new", poll.options[0].id)


def test_empty_and_tied_results_and_transitions(service: PollService) -> None:
    poll = service.create_poll("creator", "empty", "Q", ["A", "B", "C"])
    with pytest.raises(PollConflict, match="invalid_transition"):
        service.close_poll(poll.poll.code)
    service.open_poll(poll.poll.code)
    assert service.open_poll(poll.poll.code).state is PollState.OPEN
    empty = service.close_poll(poll.poll.code)
    assert empty.percentages == (0, 0, 0)
    poll = create_open(service, "tie")
    service.cast_vote(poll.poll.code, "a", poll.options[0].id)
    service.cast_vote(poll.poll.code, "b", poll.options[1].id)
    tied = service.close_poll(poll.poll.code)
    assert len(tied.leaders) == 2
    assert tied.percentages == (50, 50)
    assert service.close_poll(poll.poll.code).total == 2


def test_results_percentages_largest_remainders(service: PollService) -> None:
    poll = create_open(service)
    for voter, option in zip("abc", poll.options * 2, strict=False):
        service.cast_vote(poll.poll.code, voter, option.id)
    result = service.close_poll(poll.poll.code)
    assert result.percentages == (67, 33)


def test_expired_poll_is_not_found(
    service: PollService, postgres_engine: Engine
) -> None:
    poll = create_open(service)
    with postgres_engine.begin() as connection:
        connection.execute(
            update(polls)
            .where(polls.c.id == poll.poll.id)
            .values(expires_at=func.clock_timestamp() - timedelta(seconds=1))
        )
    with pytest.raises(PollNotFound):
        service.get_results(poll.poll.code)
    with pytest.raises(PollNotFound):
        service.cast_vote(poll.poll.code, "v", poll.options[0].id)


def test_foreign_option_rejected_by_database(
    service: PollService, postgres_engine: Engine
) -> None:
    poll = create_open(service)
    other = create_open(service, "other")
    with pytest.raises(IntegrityError):
        with postgres_engine.begin() as connection:
            connection.execute(
                votes.insert().values(
                    poll_id=poll.poll.id,
                    voter_ref="bad",
                    option_id=other.options[0].id,
                    created_at=func.clock_timestamp(),
                )
            )


class LockOrder:
    def __init__(self, engine: Engine, first_lock: str, second_lock: str) -> None:
        self.engine = engine
        self.first_lock = first_lock
        self.second_lock = second_lock
        self.first_acquired = threading.Event()
        self.second_started = threading.Event()
        self.release_first = threading.Event()
        self.first_pid: int = 0
        self.second_pid: int = 0

    def before(self, conn, cursor, statement, params, context, executemany):
        if self.second_lock in statement:
            self.second_pid = conn.connection.driver_connection.info.backend_pid
            self.second_started.set()

    def after(self, conn, cursor, statement, params, context, executemany):
        if self.first_lock in statement:
            self.first_pid = conn.connection.driver_connection.info.backend_pid
            self.first_acquired.set()
            assert self.release_first.wait(8)

    def verify_wait(self) -> None:
        assert self.second_started.wait(5)
        deadline = time.monotonic() + 5.0
        with self.engine.connect() as observer:
            while time.monotonic() < deadline:
                blocking = observer.execute(
                    select(func.pg_blocking_pids(self.second_pid))
                ).scalar_one()
                if self.first_pid in blocking:
                    return
                self.release_first.wait(0.01)
        pytest.fail("PostgreSQL did not confirm the expected blocked lock")


@pytest.mark.parametrize("vote_first", [True, False], ids=["vote-first", "close-first"])
def test_vote_and_close_lock_order(
    service: PollService, postgres_engine: Engine, vote_first: bool
) -> None:
    created = create_open(service)
    code = created.poll.code
    option = created.options[0].id
    locks = ("FOR SHARE", "FOR UPDATE") if vote_first else ("FOR UPDATE", "FOR SHARE")
    order = LockOrder(postgres_engine, *locks)
    event.listen(service.engine, "before_cursor_execute", order.before)
    event.listen(service.engine, "after_cursor_execute", order.after)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            if vote_first:
                voter = pool.submit(service.cast_vote, code, "voter", option)
            else:
                closer = pool.submit(service.close_poll, code)
            try:
                assert order.first_acquired.wait(5)
                if vote_first:
                    closer = pool.submit(service.close_poll, code)
                else:
                    voter = pool.submit(service.cast_vote, code, "voter", option)
                order.verify_wait()
            finally:
                order.release_first.set()
            closed = closer.result(timeout=5)
            if vote_first:
                assert voter.result(timeout=5).created
                assert closed.total == 1
            else:
                with pytest.raises(PollConflict, match="poll_not_open"):
                    voter.result(timeout=5)
                assert closed.total == 0
    finally:
        event.remove(service.engine, "before_cursor_execute", order.before)
        event.remove(service.engine, "after_cursor_execute", order.after)
    assert closed.poll.state is PollState.CLOSED
    assert service.get_results(code) == closed

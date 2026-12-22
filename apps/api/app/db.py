from functools import lru_cache
from time import perf_counter
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection, Dialect, Engine, ExceptionContext

from app.config import Settings
from app.telemetry import trace


def finish_statement(context: object) -> None:
    current = trace.get()
    if (
        current is not None
        and (start := current.pending.pop(id(context), None)) is not None
    ):
        current.db_seconds += perf_counter() - start
        current.db_statements += 1


def configure_runtime_engine(engine: Engine) -> None:
    @event.listens_for(engine, "begin")
    def bound_transaction(connection: Connection) -> None:
        # Keep settings transaction-local on both direct and pooled connections.
        connection.exec_driver_sql(
            "SELECT set_config('statement_timeout', '5000ms', true), "
            "set_config('lock_timeout', '2000ms', true)"
        )

    @event.listens_for(engine, "do_connect")
    def timed_connect(
        dialect: Dialect, record: Any, args: list[Any], kwargs: dict[str, Any]
    ) -> Any:
        current = trace.get()
        started = perf_counter()
        try:
            return dialect.connect(*args, **kwargs)
        finally:
            if current is not None:
                elapsed = perf_counter() - started
                current.db_connect_seconds += elapsed
                current.db_seconds += elapsed

    @event.listens_for(engine, "before_cursor_execute")
    def before_statement(
        connection: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        current = trace.get()
        if current is not None:
            current.pending[id(context)] = perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after_statement(
        connection: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        finish_statement(context)

    @event.listens_for(engine, "handle_error")
    def on_database_error(context: ExceptionContext) -> None:
        finish_statement(context.execution_context)
        current = trace.get()
        if current is not None:
            sqlstate = getattr(context.original_exception, "sqlstate", None)
            current.db_failure = {
                "55P03": "lock_timeout",
                "57014": "statement_timeout",
            }.get(str(sqlstate), "database_error")


@lru_cache(maxsize=1)
def database_engine() -> Engine:
    engine = create_engine(
        Settings().runtime_database_url(),
        connect_args={"connect_timeout": 2},
        pool_size=2,
        max_overflow=0,
        pool_timeout=1,
        pool_pre_ping=True,
        hide_parameters=True,
    )
    configure_runtime_engine(engine)
    return engine

"""Structured, value-free HTTP and database diagnostics."""

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings


@dataclass
class RequestTrace:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    pending: dict[int, float] = field(default_factory=dict)
    db_seconds: float = 0.0
    db_connect_seconds: float = 0.0
    db_statements: int = 0
    db_failure: str | None = None


trace: ContextVar[RequestTrace | None] = ContextVar("voteax_trace", default=None)


def request_id() -> str:
    current = trace.get()
    return current.request_id if current is not None else str(uuid4())


def emit(event: str, **fields: object) -> None:
    print(
        json.dumps(
            {
                "event": event,
                "time": datetime.now(UTC).isoformat(),
                "revision": Settings().revision,
                **fields,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )


class RequestTelemetry:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        current = RequestTrace()
        token = trace.set(current)
        started = perf_counter()
        status = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = current.request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            trace.reset(token)
            # Scope paths, query strings and request headers may contain user values.
            route = getattr(scope.get("route"), "path", None)
            emit(
                "http_request",
                request_id=current.request_id,
                route=route or "<unmatched>",
                status=status,
                duration_ms=round((perf_counter() - started) * 1000, 3),
                db_ms=round(current.db_seconds * 1000, 3),
                db_connect_ms=round(current.db_connect_seconds * 1000, 3),
                db_statements=current.db_statements,
                db_failure=current.db_failure,
            )

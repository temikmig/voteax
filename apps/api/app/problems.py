from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from starlette.exceptions import HTTPException

from app.access import AccessUnavailable
from app.polls.domain import PollConflict, PollNotFound, PollValidation
from app.telemetry import request_id, trace


class FieldIssue(BaseModel):
    field: str
    code: str


class ProblemBody(BaseModel):
    status: int
    code: str
    request_id: str
    errors: list[FieldIssue] | None = None


class Problem(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        errors: Sequence[FieldIssue] = (),
        retry_after: int | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.errors = list(errors)
        self.retry_after = retry_after


def problem_response(problem: Problem) -> JSONResponse:
    identifier = request_id()
    headers = {"Cache-Control": "private, no-store", "X-Request-ID": identifier}
    if problem.retry_after is not None:
        headers["Retry-After"] = str(problem.retry_after)
    body = ProblemBody(
        status=problem.status,
        code=problem.code,
        request_id=identifier,
        errors=problem.errors or None,
    )
    return JSONResponse(
        body.model_dump(exclude_none=True),
        status_code=problem.status,
        media_type="application/problem+json",
        headers=headers,
    )


def install_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def explicit_problem(request: Request, error: Problem) -> JSONResponse:
        return problem_response(error)

    @app.exception_handler(PollValidation)
    async def invalid_poll(request: Request, error: PollValidation) -> JSONResponse:
        return problem_response(
            Problem(
                422,
                "validation_error",
                [FieldIssue(field=error.field, code=error.code)],
            )
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        fields = [
            FieldIssue(
                field=(
                    "body"
                    if issue["type"] == "extra_forbidden"
                    else ".".join(map(str, issue["loc"][1:])) or "body"
                ),
                code="invalid_field",
            )
            for issue in error.errors()
        ]
        return problem_response(Problem(422, "validation_error", fields))

    @app.exception_handler(PollConflict)
    async def poll_conflict(request: Request, error: PollConflict) -> JSONResponse:
        return problem_response(Problem(409, error.code))

    @app.exception_handler(PollNotFound)
    async def missing_poll(request: Request, error: PollNotFound) -> JSONResponse:
        return problem_response(Problem(404, "poll_not_found"))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(
            error.status_code, "http_error"
        )
        result = problem_response(Problem(error.status_code, code))
        if error.headers:
            result.headers.update(error.headers)
        return result

    @app.exception_handler(AccessUnavailable)
    @app.exception_handler(OperationalError)
    @app.exception_handler(DatabaseTimeout)
    async def unavailable(request: Request, error: Exception) -> JSONResponse:
        current = trace.get()
        if current is not None and isinstance(error, DatabaseTimeout):
            current.db_failure = "pool_timeout"
        return problem_response(Problem(503, "service_unavailable"))

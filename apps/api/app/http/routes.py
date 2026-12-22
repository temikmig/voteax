from datetime import datetime
from hmac import compare_digest
from ipaddress import ip_address
from os import getenv
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Engine

from app.access import Access
from app.config import Settings
from app.db import database_engine
from app.http.storage import charge, cleanup_expired
from app.polls.domain import CreatedPoll, PollState, Results, Vote
from app.polls.service import PollService
from app.problems import Problem
from app.telemetry import emit, request_id


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmptyPayload(Payload):
    pass


class CreatePayload(Payload):
    question: str
    options: list[str]


class HostKeyPayload(Payload):
    key: str


class VotePayload(Payload):
    option_id: UUID


class OptionBody(BaseModel):
    id: UUID
    position: int
    label: str


class PollBody(BaseModel):
    code: str
    question: str
    state: PollState
    expires_at: datetime
    options: list[OptionBody]


class HostBody(PollBody):
    host_url: str


class CreateBody(BaseModel):
    code: str
    state: PollState
    expires_at: datetime
    host_url: str


class ReceiptBody(BaseModel):
    option_id: UUID
    created_at: datetime


class CountBody(BaseModel):
    id: UUID
    label: str
    count: int


class ResultsBody(BaseModel):
    state: PollState
    question: str
    total: int
    options: list[CountBody]


class CleanupBody(BaseModel):
    polls: int
    rate_buckets: int


def problem_docs(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {
        status: {
            "description": "Ошибка запроса",
            **(
                {"headers": {"Retry-After": {"schema": {"type": "integer"}}}}
                if status == 429
                else {}
            ),
            "content": {
                "application/problem+json": {
                    "schema": {"$ref": "#/components/schemas/ProblemBody"}
                }
            },
        }
        for status in statuses
    }


router = APIRouter(prefix="/api/v1", tags=["polls"])
Code = Annotated[str, Path(pattern=r"^[2-9A-HJKMNP-Z]{10}$")]
Db = Annotated[Engine, Depends(database_engine)]


def access_dependency() -> Access:
    return Access(Settings())


Permissions = Annotated[Access, Depends(access_dependency)]
_POST = (400, 403, 413, 415, 422, 503)
_READ = (404, 422, 503)


def require_client_header(
    marker: Annotated[Literal["voteax-web"], Header(alias="X-Poll-Client")],
) -> None:
    pass


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


def public(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def public_poll(details: CreatedPoll) -> PollBody:
    poll = details.poll
    return PollBody(
        code=poll.code,
        question=poll.question,
        state=poll.state,
        expires_at=poll.expires_at,
        options=[
            OptionBody(id=x.id, position=x.position, label=x.label)
            for x in details.options
        ],
    )


def receipt(vote: Vote) -> ReceiptBody:
    return ReceiptBody(option_id=vote.option_id, created_at=vote.created_at)


def result_body(result: Results) -> ResultsBody:
    return ResultsBody(
        state=result.poll.state,
        question=result.poll.question,
        total=result.total,
        options=[
            CountBody(id=row.option.id, label=row.option.label, count=row.count)
            for row in result.rows
        ],
    )


def session_or_fail(access: Access, request: Request) -> str:
    session = access.session(request)
    if session is None:
        raise Problem(401, "session_required")
    return session


def require_host(access: Access, request: Request, code: str, engine: Engine) -> None:
    if not access.has_host(request, code):
        PollService(engine).get_details(code)
        raise Problem(403, "host_required")


def limit_origin(engine: Engine, access: Access, request: Request, scope: str) -> None:
    source = request.client.host if request.client else "unknown"
    if getenv("VERCEL") == "1":
        forwarded = request.headers.getlist("x-vercel-forwarded-for")
        if len(forwarded) == 1:
            try:
                source = str(ip_address(forwarded[0]))
            except ValueError:
                pass
    charge(engine, scope, access.subject_ref(source), 60)


@router.post(
    "/session",
    dependencies=[Depends(require_client_header)],
    operation_id="openSession",
    status_code=204,
    responses=problem_docs(*_POST),
)
def open_session(
    payload: EmptyPayload, request: Request, access: Permissions
) -> Response:
    response = Response(status_code=204)
    private(response)
    access.set_session(request, response, access.session(request))
    return response


@router.post(
    "/polls",
    dependencies=[Depends(require_client_header)],
    operation_id="createPoll",
    status_code=201,
    responses={200: {"model": CreateBody}, **problem_docs(*_POST, 401, 404, 409, 429)},
)
def create_poll(
    payload: CreatePayload,
    request: Request,
    response: Response,
    engine: Db,
    access: Permissions,
    key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=255)],
) -> CreateBody:
    sid = session_or_fail(access, request)
    access.ensure_host_configured()
    limit_origin(engine, access, request, "create_origin")
    creator = access.creator_ref(sid)
    charge(engine, "create_session", access.subject_ref(creator), 12)
    created = PollService(engine).create_poll(
        creator, key, payload.question, payload.options
    )
    poll = created.poll
    access.set_host(request, response, poll.code, poll.expires_at)
    private(response)
    if not created.created:
        response.status_code = 200
    return CreateBody(
        code=poll.code,
        state=poll.state,
        expires_at=poll.expires_at,
        host_url=access.host_link(poll.code, poll.expires_at),
    )


@router.get("/polls/{code}", operation_id="getPoll", responses=problem_docs(*_READ))
def get_poll(code: Code, response: Response, engine: Db) -> PollBody:
    public(response)
    return public_poll(PollService(engine).get_details(code))


@router.post(
    "/polls/{code}/host/access",
    dependencies=[Depends(require_client_header)],
    operation_id="exchangeHostAccess",
    status_code=204,
    responses=problem_docs(*_POST, 404, 429),
)
def exchange_host(
    code: Code,
    payload: HostKeyPayload,
    request: Request,
    engine: Db,
    access: Permissions,
) -> Response:
    limit_origin(engine, access, request, "host_origin")
    charge(engine, "host_poll", access.subject_ref(code), 60)
    poll = PollService(engine).get_details(code).poll
    if not access.valid_host_key(code, payload.key):
        raise Problem(403, "invalid_host_key")
    response = Response(status_code=204)
    private(response)
    access.set_host(request, response, code, poll.expires_at)
    return response


@router.get(
    "/polls/{code}/host",
    operation_id="getHostPoll",
    responses=problem_docs(*_READ, 403),
)
def get_host(
    code: Code, request: Request, response: Response, engine: Db, access: Permissions
) -> HostBody:
    require_host(access, request, code, engine)
    details = PollService(engine).get_details(code)
    private(response)
    return HostBody(
        **public_poll(details).model_dump(),
        host_url=access.host_link(code, details.poll.expires_at),
    )


@router.post(
    "/polls/{code}/host/open",
    dependencies=[Depends(require_client_header)],
    operation_id="openPoll",
    responses=problem_docs(*_POST, 404, 409),
)
def open_poll(
    payload: EmptyPayload,
    code: Code,
    request: Request,
    response: Response,
    engine: Db,
    access: Permissions,
) -> PollBody:
    require_host(access, request, code, engine)
    private(response)
    return public_poll(PollService(engine).open_details(code))


@router.post(
    "/polls/{code}/host/close",
    dependencies=[Depends(require_client_header)],
    operation_id="closePoll",
    responses=problem_docs(*_POST, 404, 409),
)
def close_poll(
    payload: EmptyPayload,
    code: Code,
    request: Request,
    response: Response,
    engine: Db,
    access: Permissions,
) -> ResultsBody:
    require_host(access, request, code, engine)
    private(response)
    return result_body(PollService(engine).close_poll(code))


@router.post(
    "/polls/{code}/votes",
    dependencies=[Depends(require_client_header)],
    operation_id="castVote",
    status_code=201,
    responses={200: {"model": ReceiptBody}, **problem_docs(*_POST, 401, 404, 409)},
)
def cast_vote(
    code: Code,
    payload: VotePayload,
    request: Request,
    response: Response,
    engine: Db,
    access: Permissions,
) -> ReceiptBody:
    sid = session_or_fail(access, request)
    vote = PollService(engine).cast_vote(
        code, access.voter_ref(sid, code), payload.option_id
    )
    private(response)
    if not vote.created:
        response.status_code = 200
    return receipt(vote)


@router.get(
    "/polls/{code}/me", operation_id="getMyVote", responses=problem_docs(*_READ)
)
def get_me(
    code: Code, request: Request, response: Response, engine: Db, access: Permissions
) -> ReceiptBody | None:
    sid = access.session(request)
    service = PollService(engine)
    private(response)
    if sid is None:
        service.get_details(code)
        return None
    vote = service.get_vote(code, access.voter_ref(sid, code))
    return receipt(vote) if vote else None


@router.get(
    "/polls/{code}/results",
    operation_id="getPollResults",
    responses=problem_docs(*_READ),
)
def results(code: Code, response: Response, engine: Db) -> ResultsBody:
    public(response)
    return result_body(PollService(engine).get_results(code))


@router.get(
    "/internal/cleanup", operation_id="cleanupExpired", responses=problem_docs(403, 503)
)
def cleanup(request: Request, response: Response, engine: Db) -> CleanupBody:
    configured = Settings().cleanup_secret
    authorization = request.headers.get("authorization", "")
    secret = configured.get_secret_value().encode() if configured else b""
    if len(secret) < 32 or not compare_digest(
        authorization.encode(), b"Bearer " + secret
    ):
        raise Problem(403, "cleanup_forbidden")
    private(response)
    polls = rate_buckets = 0
    for _ in range(5):
        deleted_polls, deleted_buckets = cleanup_expired(engine)
        polls += deleted_polls
        rate_buckets += deleted_buckets
        if max(deleted_polls, deleted_buckets) < 100:
            break
    emit(
        "cleanup_succeeded",
        request_id=request_id(),
        polls=polls,
        rate_buckets=rate_buckets,
    )
    return CleanupBody(polls=polls, rate_buckets=rate_buckets)

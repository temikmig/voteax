from collections.abc import Iterator
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, update
from test_poll_postgres import postgres_engine  # noqa: F401

from app.db import database_engine
from app.main import create_app
from app.polls.schema import polls

_ORIGIN = "https://voteax.test"
_HEADERS = {"Origin": _ORIGIN, "X-Poll-Client": "voteax-web"}
_BODY = {"question": "Где голосуем?", "options": ["Здесь", "Там"]}


@pytest.fixture
def clients(
    postgres_engine: Engine,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, TestClient, TestClient]]:
    monkeypatch.setenv("VOTEAX_ALLOWED_ORIGINS", _ORIGIN)
    for name in ("SESSION", "HOST", "REF", "CLEANUP"):
        monkeypatch.setenv(f"VOTEAX_{name}_SECRET", name * 32)
    app = create_app()
    app.dependency_overrides[database_engine] = lambda: postgres_engine
    with (
        TestClient(app, base_url=_ORIGIN, headers=_HEADERS) as host,
        TestClient(app, base_url=_ORIGIN, headers=_HEADERS) as audience,
        TestClient(app, base_url=_ORIGIN, headers=_HEADERS) as another_host,
    ):
        yield host, audience, another_host


def create(client: TestClient) -> tuple[str, str, str]:
    assert client.post("/api/v1/session", json={}).status_code == 204
    key = str(uuid4())
    response = client.post(
        "/api/v1/polls", json=_BODY, headers={"Idempotency-Key": key}
    )
    assert response.status_code == 201
    body = response.json()
    return f"/api/v1/polls/{body['code']}", body["host_url"], key


def test_http_lifecycle(clients: tuple[TestClient, TestClient, TestClient]) -> None:
    host, audience, another_host = clients
    path, host_url, key = create(host)
    repeat = host.post("/api/v1/polls", json=_BODY, headers={"Idempotency-Key": key})
    assert repeat.status_code == 200 and repeat.json()["code"] == path.split("/")[-1]
    assert (
        host.post(
            "/api/v1/polls",
            json={**_BODY, "question": "Другой"},
            headers={"Idempotency-Key": key},
        ).json()["code"]
        == "key_reused"
    )
    assert "; Secure" in repeat.headers["set-cookie"]
    assert f"Path={path}/host" in repeat.headers["set-cookie"]
    assert repeat.headers["cache-control"] == "private, no-store"
    poll = audience.get(path)
    assert poll.json()["state"] == "draft"
    assert "host_url" not in poll.json() and "set-cookie" not in poll.headers
    options = poll.json()["options"]
    assert audience.get(f"{path}/me").json() is None
    assert audience.get(f"{path}/host").status_code == 403
    vote_request = {"option_id": options[0]["id"]}
    assert audience.post(f"{path}/votes", json=vote_request).status_code == 401
    fragment = parse_qs(urlsplit(host_url).fragment)
    assert (
        another_host.post(
            f"{path}/host/access", json={"key": fragment["key"][0]}
        ).status_code
        == 204
    )
    assert another_host.get(f"{path}/host").json()["host_url"].startswith("/host/")
    assert another_host.post(f"{path}/host/open", json={}).json()["state"] == "open"
    assert audience.post("/api/v1/session", json={}).status_code == 204
    vote = audience.post(f"{path}/votes", json=vote_request)
    assert vote.status_code == 201
    assert audience.get(f"{path}/me").json() == vote.json()
    assert host.post(f"{path}/host/close", json={}).json()["total"] == 1
    repeat_vote = audience.post(f"{path}/votes", json=vote_request)
    assert repeat_vote.status_code == 200 and repeat_vote.json() == vote.json()
    changed = audience.post(f"{path}/votes", json={"option_id": options[1]["id"]})
    assert changed.status_code == 409 and changed.json()["code"] == "already_voted"
    projection = audience.get(f"{path}/results")
    assert projection.json()["state"] == "closed" and projection.json()["total"] == 1
    assert "set-cookie" not in projection.headers
    assert projection.headers["cache-control"] == "no-store"


def test_mutation_guards_and_scopes(
    clients: tuple[TestClient, TestClient, TestClient],
) -> None:
    host, audience, _ = clients
    assert (
        host.post(
            "/api/v1/session", json={}, headers={"Origin": "https://other.invalid"}
        ).status_code
        == 403
    )
    assert host.post("/api/v1/session", content="{}").status_code == 415
    assert host.post("/api/v1/session", json={"body": "x" * 17000}).status_code == 413
    invalid = host.post("/api/v1/session", json={"private-field": "private-value"})
    assert invalid.status_code == 422
    assert "private-" not in invalid.text
    path, link, _ = create(host)
    other, _, _ = create(audience)
    token = parse_qs(urlsplit(link).fragment)["key"][0]
    wrong_host = audience.post(f"{other}/host/access", json={"key": token})
    assert wrong_host.status_code == 403
    assert host.get(f"{other}/host").status_code == 403
    assert host.get(f"{path}/host").status_code == 200


def test_expiry_cleanup_and_limiter(
    clients: tuple[TestClient, TestClient, TestClient],
    postgres_engine: Engine,  # noqa: F811
) -> None:
    host, _, _ = clients
    path, _, _ = create(host)
    for _ in range(130):
        rejected = host.post(f"{path}/host/access", json={"key": "invalid"})
        if rejected.status_code == 429:
            break
    assert (
        rejected.status_code == 429 and 1 <= int(rejected.headers["retry-after"]) <= 60
    )
    with postgres_engine.begin() as conn:
        conn.execute(
            update(polls)
            .where(polls.c.code == path.split("/")[-1])
            .values(expires_at=func.clock_timestamp() - timedelta(seconds=1))
        )
    assert host.get(path).status_code == 404
    assert host.get(f"{path}/host").status_code == 404
    assert host.get("/api/v1/internal/cleanup").status_code == 403
    cleanup_headers = {"Authorization": f"Bearer {'CLEANUP' * 32}"}
    assert (
        host.get("/api/v1/internal/cleanup", headers=cleanup_headers).json()["polls"]
        == 1
    )
    assert (
        host.get("/api/v1/internal/cleanup", headers=cleanup_headers).json()["polls"]
        == 0
    )

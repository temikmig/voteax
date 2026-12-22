import json
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.db import database_engine
from app.main import create_app


def test_database_unavailable_is_linked_to_sanitized_log(monkeypatch, capsys) -> None:
    monkeypatch.setenv(
        "VOTEAX_DATABASE_URL", "postgresql+psycopg://user:unused@127.0.0.1:1/voteax"
    )
    monkeypatch.setenv("VOTEAX_REVISION", "test-sha")
    database_engine.cache_clear()
    try:
        with TestClient(create_app()) as client:
            response = client.get(
                "/api/v1/polls/ABCDEFGH23/results?diagnostic=private-query",
                headers={
                    "Cookie": "voteax_session=private-session",
                    "Authorization": "Bearer private-auth",
                    "X-Request-ID": "private-request",
                },
            )
            readiness = client.get("/api/v1/health/ready")
    finally:
        database_engine().dispose()
        database_engine.cache_clear()

    assert response.status_code == readiness.status_code == 503
    identifier = response.headers["X-Request-ID"]
    assert UUID(identifier).version == 4
    assert response.json() == {
        "status": 503,
        "code": "service_unavailable",
        "request_id": identifier,
    }
    output = capsys.readouterr().out
    assert "private-" not in output
    assert "ABCDEFGH23" not in output
    request, health = map(json.loads, output.splitlines())
    assert request["route"] == "/api/v1/polls/{code}/results"
    assert request["status"] == 503
    assert request["revision"] == "test-sha"
    assert request["request_id"] == identifier
    assert request["db_connect_ms"] <= request["db_ms"] <= request["duration_ms"]
    assert request["db_failure"] == "database_error"
    assert health["route"] == "/api/v1/health/ready"
    assert health["request_id"] == readiness.headers["X-Request-ID"]


def test_middleware_rejection_has_one_request_id(capsys) -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/v1/polls/ABCDEFGH23/host/access", json={"key": "private-body"}
        )

    assert response.status_code == 403
    entry = json.loads(capsys.readouterr().out)
    assert entry["route"] == "<unmatched>"
    assert entry["db_statements"] == 0
    assert "private-body" not in json.dumps(entry)
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert entry["request_id"] == response.json()["request_id"]


def test_cleanup_event_is_emitted_only_for_success(monkeypatch, capsys) -> None:
    secret = "private-cleanup" * 4
    monkeypatch.setenv("VOTEAX_CLEANUP_SECRET", secret)
    monkeypatch.setattr("app.http.routes.cleanup_expired", lambda engine: (1, 2))
    engine = create_engine("sqlite://")
    app = create_app()
    app.dependency_overrides[database_engine] = lambda: engine
    try:
        with TestClient(app) as client:
            forbidden = client.get("/api/v1/internal/cleanup")
            completed = client.get(
                "/api/v1/internal/cleanup",
                headers={"Authorization": f"Bearer {secret}"},
            )
    finally:
        engine.dispose()
    assert forbidden.status_code == 403
    assert completed.status_code == 200
    output = capsys.readouterr().out
    assert secret not in output
    failure, cleanup, request = map(json.loads, output.splitlines())
    assert failure["event"] == request["event"] == "http_request"
    assert cleanup["event"] == "cleanup_succeeded"
    assert cleanup["polls"] == 1
    assert cleanup["rate_buckets"] == 2
    assert (
        cleanup["request_id"]
        == request["request_id"]
        == completed.headers["X-Request-ID"]
    )

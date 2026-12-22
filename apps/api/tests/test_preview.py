import pytest
from fastapi.testclient import TestClient

from app.config import Settings, psycopg_url
from app.main import create_app


@pytest.mark.parametrize("environment", ["preview", "production"])
def test_preview_probe_cookie_is_scoped(monkeypatch, environment: str) -> None:
    monkeypatch.setenv("VOTEAX_PREVIEW_PROBE", "1")
    monkeypatch.setenv("VERCEL_ENV", environment)
    with TestClient(create_app(), base_url="https://testserver") as client:
        response = client.get("/api/v1/_preview/cookie")
        if environment == "production":
            assert response.status_code == 404
            return
        assert response.json() == {"received": False}
        cookie = response.headers["Set-Cookie"]
        assert cookie == (
            "voteax_preview_probe=1; HttpOnly; Max-Age=60; "
            "Path=/api/v1/_preview/cookie; SameSite=strict; Secure"
        )
        assert client.get("/api/v1/_preview/cookie").json() == {"received": True}


def test_connection_urls_use_psycopg_and_explicit_runtime_url(monkeypatch) -> None:
    monkeypatch.setenv(
        "VOTEAX_DATABASE_URL",
        "postgresql://voteax@pooler.example/voteax?sslmode=require",
    )
    url = Settings().runtime_database_url()
    assert url.drivername == "postgresql+psycopg"
    assert url.host == "pooler.example"
    assert url.query["sslmode"] == "require"

    assert (
        psycopg_url("postgres://voteax@direct.example/voteax").drivername
        == "postgresql+psycopg"
    )

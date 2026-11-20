from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.db import database_engine
from app.health import migration_head
from app.main import create_app


def test_liveness_returns_build_revision(monkeypatch) -> None:
    monkeypatch.setenv("VOTEAX_REVISION", "test-sha")
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "revision": "test-sha"}


def test_readiness_checks_database_schema_revision() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    application = create_app()
    application.dependency_overrides[database_engine] = lambda: engine

    try:
        with TestClient(application) as client:
            response = client.get("/api/v1/health/ready")
            assert response.status_code == 503
            assert response.json()["status"] == "not_ready"

            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "CREATE TABLE alembic_version (version_num text)"
                )
                connection.exec_driver_sql(
                    "INSERT INTO alembic_version VALUES ('obsolete')"
                )
            assert client.get("/api/v1/health/ready").status_code == 503

            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE alembic_version SET version_num = ?", (migration_head(),)
                )
            assert client.get("/api/v1/health/ready").status_code == 200
    finally:
        engine.dispose()

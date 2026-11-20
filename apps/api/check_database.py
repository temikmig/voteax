import sys

from fastapi.testclient import TestClient

from app.main import create_app

with TestClient(create_app()) as client:
    response = client.get("/api/v1/health/ready")
    if response.status_code != 200 or response.json()["status"] != "ok":
        sys.exit(
            f"Проверка PostgreSQL и ревизии Alembic не пройдена: {response.status_code}"
        )
    print("PostgreSQL доступна, ревизия Alembic соответствует приложению.")

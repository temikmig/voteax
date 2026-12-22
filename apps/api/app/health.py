from pathlib import Path
from typing import Annotated, Literal

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout

from app.config import Settings
from app.db import database_engine
from app.telemetry import trace

router = APIRouter(prefix="/api/v1/health", tags=["health"])


class HealthStatus(BaseModel):
    status: Literal["ok", "not_ready"]
    revision: str


def migration_head() -> str | None:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    return ScriptDirectory.from_config(config).get_current_head()


@router.get("/live", operation_id="healthLive")
def live() -> HealthStatus:
    return HealthStatus(status="ok", revision=Settings().revision)


@router.get(
    "/ready",
    operation_id="healthReady",
    responses={503: {"model": HealthStatus}},
)
def ready(
    response: Response, engine: Annotated[Engine, Depends(database_engine)]
) -> HealthStatus:
    try:
        with engine.connect() as connection:
            if connection.dialect.name == "postgresql":
                connection.exec_driver_sql("SET LOCAL statement_timeout = '1500ms'")
            heads = connection.execute(text("SELECT version_num FROM alembic_version"))
            expected_head = migration_head()
            compatible = expected_head is not None and heads.scalars().all() == [
                expected_head
            ]
        if not compatible and (current := trace.get()) is not None:
            current.db_failure = "schema_mismatch"
    except SQLAlchemyError as error:
        compatible = False
        if isinstance(error, DatabaseTimeout) and (current := trace.get()) is not None:
            current.db_failure = "pool_timeout"

    if not compatible:
        response.status_code = 503
    return HealthStatus(
        status="ok" if compatible else "not_ready",
        revision=Settings().revision,
    )

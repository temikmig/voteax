"""Verify live schema compatibility or initialize a first-release database."""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.config import psycopg_url


def main() -> None:
    raw = os.environ.get("VOTEAX_MIGRATION_DATABASE_URL", "")
    if not raw:
        raise ValueError("Missing environment-scoped direct DSN")
    url = psycopg_url(raw)
    if not url.host or "-pooler" in url.host:
        raise ValueError("Migration requires the direct SQL host")
    if url.host != os.environ.get(
        "VOTEAX_RELEASE_DB_HOST"
    ) or url.database != os.environ.get("VOTEAX_RELEASE_DB_NAME"):
        raise ValueError("Migration DSN does not match the declared release database")
    config = Config(str(Path(__file__).resolve().parents[1] / "apps/api/alembic.ini"))
    head = ScriptDirectory.from_config(config).get_current_head()
    if not head:
        raise ValueError("No migration head")
    engine = create_engine(
        url, hide_parameters=True, connect_args={"connect_timeout": 5}
    )
    try:
        with engine.connect() as connection:
            current = (
                connection.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
                if inspect(connection).has_table("alembic_version")
                else []
            )
        # The current MVP binary's readiness requires its exact head.
        if os.environ.get("PREVIOUS_URL"):
            if current != [head]:
                raise ValueError(
                    "Changing the live head cannot preserve this rollback contract"
                )
        else:
            command.upgrade(config, "head")
            with engine.connect() as connection:
                versions = (
                    connection.execute(text("SELECT version_num FROM alembic_version"))
                    .scalars()
                    .all()
                )
            if versions != [head]:
                raise ValueError("Unexpected applied migration revision")
    finally:
        engine.dispose()
    print(f"Verified Alembic revision {head}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # A migration driver error could otherwise expose connection details.
        raise SystemExit(
            f"Migration rejected or failed ({type(exc).__name__})"
        ) from None

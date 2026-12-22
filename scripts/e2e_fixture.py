"""Isolated database fixture operations for browser tests."""

import os
import re
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url


def database_url() -> URL:
    url = make_url(os.environ.get("VOTEAX_E2E_DB_URL", ""))
    ci_service = (
        os.environ.get("GITHUB_ACTIONS") == "true"
        and url.host == "e2e-postgres"
        and url.port == 5432
    )
    if (
        url.get_backend_name() != "postgresql"
        or (url.host not in ("127.0.0.1", "localhost", "::1") and not ci_service)
        or url.database != "voteax_e2e"
        or url.query
    ):
        raise SystemExit("VOTEAX_E2E_DB_URL must use isolated database voteax_e2e")
    return url.set(drivername="postgresql+psycopg")


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: e2e_fixture.py expire|delete CODE")
    operation, code = sys.argv[1:]
    statements = {
        "expire": "UPDATE polls SET expires_at = clock_timestamp() - interval '1 sec'"
        " WHERE code = :code",
        "delete": "DELETE FROM polls WHERE code = :code",
    }
    if operation not in statements or re.fullmatch(r"[A-Z0-9]{10}", code) is None:
        raise SystemExit("Invalid fixture operation or poll code")
    engine = create_engine(database_url(), hide_parameters=True)
    try:
        with engine.begin() as connection:
            result = connection.execute(text(statements[operation]), {"code": code})
            if result.rowcount != 1:
                raise RuntimeError("Fixture poll was not found")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

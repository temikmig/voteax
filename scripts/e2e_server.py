"""Start the production frontend and API on loopback with an isolated database."""

import os
import signal
import subprocess
import time
from secrets import token_urlsafe

from e2e_fixture import database_url


def main() -> int:
    url = database_url().render_as_string(hide_password=False)
    env = {
        **os.environ,
        "VOTEAX_DATABASE_URL": url,
        "VOTEAX_MIGRATION_DATABASE_URL": url,
        "VOTEAX_ALLOWED_ORIGINS": "http://127.0.0.1:13108",
        **{
            f"VOTEAX_{name}_SECRET": token_urlsafe(32)
            for name in ("SESSION", "HOST", "REF", "CLEANUP")
        },
    }
    subprocess.run(
        [
            "uv",
            "run",
            "--locked",
            "--project",
            "apps/api",
            "alembic",
            "-c",
            "apps/api/alembic.ini",
            "upgrade",
            "head",
        ],
        env=env,
        check=True,
    )
    stopping = False

    def stop(_number: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    processes: list[subprocess.Popen[bytes]] = []
    try:
        processes.append(
            subprocess.Popen(
                [
                    "uv",
                    "run",
                    "--locked",
                    "--project",
                    "apps/api",
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    "apps/api",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "18108",
                    "--no-access-log",
                ],
                env=env,
                start_new_session=True,
            ),
        )
        processes.append(
            subprocess.Popen(
                ["pnpm", "--filter", "@voteax/web", "run", "start", "--port", "13108"],
                start_new_session=True,
            ),
        )
        while not stopping:
            for process in processes:
                code = process.poll()
                if code is not None:
                    return code or 1
            time.sleep(0.25)
        return 0
    finally:
        for process in processes:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from secrets import token_urlsafe

from dotenv import dotenv_values

COMMANDS = (
    (
        "uv",
        "run",
        "--locked",
        "--project",
        "apps/api",
        "--env-file",
        ".env",
        "uvicorn",
        "--no-access-log",
        "app.main:app",
        "--app-dir",
        "apps/api",
        "--reload",
        "--reload-dir",
        "apps/api/app",
    ),
    ("pnpm", "--filter", "@voteax/web", "run", "dev"),
)


def stop(_number: int, _frame: object) -> None:
    raise KeyboardInterrupt


def main() -> int:
    signal.signal(signal.SIGTERM, stop)
    processes: list[subprocess.Popen[bytes]] = []
    try:
        local_values = dotenv_values(".env")
        api_env = os.environ.copy()
        for name in ("SESSION", "HOST", "REF"):
            key = f"VOTEAX_{name}_SECRET"
            if key not in api_env and not local_values.get(key):
                api_env[key] = token_urlsafe(32)
        for command in COMMANDS:
            environment = api_env if command is COMMANDS[0] else None
            processes.append(
                subprocess.Popen(command, env=environment, start_new_session=True)
            )
        while True:
            for process in processes:
                code = process.poll()
                if code is not None:
                    return code if code > 0 else 1
            time.sleep(0.25)
    except KeyboardInterrupt:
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
    sys.exit(main())

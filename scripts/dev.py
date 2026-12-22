from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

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
        for command in COMMANDS:
            processes.append(subprocess.Popen(command, start_new_session=True))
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

"""Run browser measurements against a clean loopback stand."""

import argparse
import json
import os
import re
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

import psycopg

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:13108"
PG_PORT = 55486


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def wait_ready(server: subprocess.Popen[bytes], revision: str) -> None:
    opener = build_opener(ProxyHandler({}), NoRedirect())
    until = time.monotonic() + 45
    while time.monotonic() < until:
        if server.poll() is not None:
            raise RuntimeError("Browser stand exited before readiness")
        try:
            with opener.open(f"{ORIGIN}/api/v1/health/ready", timeout=1) as response:
                body = json.load(response)
                if response.status == 200 and body == {
                    "status": "ok",
                    "revision": revision,
                }:
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(0.25)
    raise RuntimeError("Browser stand readiness timeout")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--revision", help="Exact 40-character published runtime SHA")
    parser.add_argument("--screen-delay", action="store_true")
    parser.add_argument("--media", action="store_true")
    args = parser.parse_args()
    if not (args.screen_delay or args.media):
        parser.error("Choose --screen-delay or --media")

    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("VOTEAX_", "VERCEL_", "NEXT_PUBLIC_"))
        and not re.fullmatch(
            r"https?_proxy|all_proxy|no_proxy|node_use_env_proxy", key, re.IGNORECASE
        )
    }
    if "VOTEAX_E2E_CHROMIUM" in os.environ:
        env["VOTEAX_E2E_CHROMIUM"] = os.environ["VOTEAX_E2E_CHROMIUM"]
    env["API_INTERNAL_URL"] = "http://127.0.0.1:18108"
    env["VOTEAX_E2E_DB_URL"] = (
        f"postgresql+psycopg://voteax@127.0.0.1:{PG_PORT}/voteax_e2e"
    )
    revision = (
        args.revision
        or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    )
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        parser.error("Use a full Git SHA")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            revision,
            "--",
            "apps/api",
            "apps/web",
            "package.json",
            "pnpm-lock.yaml",
        ],
        cwd=ROOT,
        check=True,
    )
    env["VOTEAX_REVISION"] = revision
    (args.output / "browser-stand.json").write_text(
        json.dumps({"revision": revision, "origin": ORIGIN, "same_machine": True})
        + "\n",
        encoding="utf-8",
    )
    pg_bin = args.pg_bin.resolve()

    subprocess.run(["make", "build"], cwd=ROOT, env=env, check=True)
    for port in (PG_PORT, 13108, 18108):
        with socket.socket() as test_socket:
            test_socket.bind(("127.0.0.1", port))
    with tempfile.TemporaryDirectory(prefix="voteax-browser-") as directory:
        data = str(Path(directory) / "data")
        subprocess.run(
            [str(pg_bin / "initdb"), "-D", data, "-A", "trust", "-U", "voteax"],
            stdout=subprocess.DEVNULL,
            check=True,
        )
        with (args.output / "browser-server.log").open("wb") as log:
            control = [str(pg_bin / "pg_ctl"), "-D", data]
            subprocess.run(
                [
                    *control,
                    "-l",
                    str(Path(directory) / "postgres.log"),
                    "-o",
                    f"-h 127.0.0.1 -p {PG_PORT} -k {directory}",
                    "-w",
                    "start",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
            try:
                with psycopg.connect(
                    f"postgresql://voteax@127.0.0.1:{PG_PORT}/postgres",
                    autocommit=True,
                ) as connection:
                    connection.execute("CREATE DATABASE voteax_e2e")
                server = subprocess.Popen(
                    [
                        "uv",
                        "run",
                        "--locked",
                        "--project",
                        "apps/api",
                        "python",
                        "scripts/e2e_server.py",
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                try:
                    wait_ready(server, revision)
                    command = [
                        "node",
                        "load/browser.cjs",
                        "--origin",
                        ORIGIN,
                        "--output",
                        str(args.output),
                    ]
                    if args.screen_delay:
                        command.append("--screen-delay")
                    if args.media:
                        command.append("--media")
                    subprocess.run(command, cwd=ROOT, env=env, check=True)
                finally:
                    if server.poll() is None:
                        os.killpg(server.pid, signal.SIGTERM)
                        try:
                            server.wait(timeout=20)
                        except subprocess.TimeoutExpired:
                            os.killpg(server.pid, signal.SIGKILL)
                            server.wait()
            finally:
                subprocess.run(
                    [*control, "-m", "fast", "-w", "stop"],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )


if __name__ == "__main__":
    main()

"""Run k6 against a disposable single-machine Voteax stand on IPv4 loopback."""

import argparse
import json
import os
import platform
import random
import re
import socket
import subprocess
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("write-uniform", "write-hot", "read", "mixed", "race")
SEED = 26042
LABELS = ["Индексы", "Очереди", "Транзакции", "Сеть"]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def api(origin, path, *, body=None, cookie="", key=""):
    headers = {"Accept": "application/json"}
    if body is not None:
        headers |= {
            "Content-Type": "application/json",
            "X-Poll-Client": "voteax-web",
            "Origin": origin,
        }
    if key:
        headers["Idempotency-Key"] = key
    if cookie:
        headers["Cookie"] = cookie
    raw_body = None if body is None else json.dumps(body).encode()
    client = build_opener(ProxyHandler({}), NoRedirect())
    try:
        response = client.open(
            Request(origin + "/api/v1" + path, raw_body, headers), timeout=12
        )
    except HTTPError as error:
        response = error
    with response:
        payload = response.read()
        return (
            response.status,
            json.loads(payload) if payload else None,
            response.headers,
        )


def issued_cookie(headers, name):
    cookies = SimpleCookie()
    for value in headers.get_all("Set-Cookie", []):
        cookies.load(value)
    return name + "=" + cookies[name].value


def request(origin, path, expected, **kwargs):
    status, payload, headers = api(origin, path, **kwargs)
    if status != expected:
        code = payload.get("code") if isinstance(payload, dict) else None
        raise RuntimeError(f"Unexpected HTTP {status}, expected {expected}: {code}")
    return payload, headers


def session(origin):
    _, headers = request(origin, "/session", 204, body={})
    return issued_cookie(headers, "voteax_session")


@contextmanager
def stand(pg_bin, directory, revision):
    pg_port, api_port = free_port(), free_port()
    while pg_port == api_port:
        api_port = free_port()
    data = directory / "db"
    db_url = f"postgresql://voteax@127.0.0.1:{pg_port}/postgres"
    origin = f"http://127.0.0.1:{api_port}"
    clean = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("VOTEAX_", "PG", "K6_", "CRON_SECRET", "VERCEL"))
        and k.upper() not in {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NODE_OPTIONS"}
    }
    app_env = clean | {
        "VOTEAX_DATABASE_URL": db_url,
        "VOTEAX_MIGRATION_DATABASE_URL": db_url,
        "VOTEAX_ALLOWED_ORIGINS": origin,
        "VOTEAX_REVISION": revision,
        **{
            f"VOTEAX_{name}_SECRET": token_urlsafe(32)
            for name in ("SESSION", "HOST", "REF", "CLEANUP")
        },
    }
    subprocess.run(
        [
            pg_bin / "initdb",
            "-D",
            data,
            "-A",
            "trust",
            "-U",
            "voteax",
            "--no-instructions",
        ],
        env=clean,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    ctl = [pg_bin / "pg_ctl", "-D", data, "-l", directory / "postgres.log"]
    subprocess.run(
        [
            *ctl,
            "-o",
            f"-h 127.0.0.1 -p {pg_port} -k {directory} "
            "-c shared_preload_libraries=pg_stat_statements",
            "-w",
            "start",
        ],
        env=clean,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    app = None
    uv = ["uv", "run", "--locked", "--project", "apps/api"]
    try:
        subprocess.run(
            [*uv, "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
            cwd=ROOT,
            env=app_env,
            check=True,
        )
        log_path = directory / "api.log"
        with log_path.open("w") as log:
            app = subprocess.Popen(
                [
                    *uv,
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    "apps/api",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(api_port),
                    "--no-access-log",
                ],
                cwd=ROOT,
                env=app_env,
                stdout=log,
                stderr=log,
            )
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if app.poll() is not None:
                raise RuntimeError("Stand API exited before readiness")
            try:
                status, payload, _ = api(origin, "/health/ready")
                if status == 200 and payload["revision"] == revision:
                    break
            except URLError:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("Stand API did not become ready")
        yield origin, db_url, clean, log_path
    finally:
        if app and app.poll() is None:
            app.terminate()
            try:
                app.wait(10)
            except subprocess.TimeoutExpired:
                app.kill()
                app.wait()
        subprocess.run(
            [*ctl, "-m", "fast", "-w", "stop"],
            env=clean,
            check=True,
            stdout=subprocess.DEVNULL,
        )


def seed_read(connection, code, options):
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO votes (poll_id,voter_ref,option_id,created_at) "
            "SELECT id,%s,%s,clock_timestamp() FROM polls WHERE code=%s",
            [(f"fixture-{i}", options[i % len(options)], code) for i in range(1000)],
        )
    connection.commit()


def create(origin):
    sender = session(origin)
    poll, headers = request(
        origin,
        "/polls",
        201,
        body={"question": "Что разберём на следующей встрече?", "options": LABELS},
        cookie=sender,
        key=uuid4().hex,
    )
    code = poll["code"]
    host = issued_cookie(headers, "voteax_host")
    open_poll, _ = request(
        origin, f"/polls/{code}/host/open", 200, body={}, cookie=host
    )
    return code, host, [option["id"] for option in open_poll["options"]]


def assignment(n, pattern, options):
    if pattern == "write-hot":
        hot = n * 9 // 10
        result = [options[0]] * hot
        result.extend(options[1 + i % (len(options) - 1)] for i in range(n - hot))
    else:
        result = [options[i % len(options)] for i in range(n)]
    random.Random(SEED).shuffle(result)
    return result


def plan_trial(origin, connection, profile, n, smoke):
    code, host, options = create(origin)
    if profile == "read":
        seed_read(connection, code, options)
        voters = []
    else:
        choices = assignment(n, profile, options)
        with ThreadPoolExecutor(max_workers=12) as pool:
            voters = [
                {"cookie": cookie, "option": choices[i]}
                for i, cookie in enumerate(pool.map(session, [origin] * n))
            ]
    return dict(
        origin=origin,
        code=code,
        host=host,
        votes=voters,
        warmup=1 if smoke else 30,
        profile=profile,
        readerRate=n // 2 if profile in ("read", "mixed") else 0,
        readSeconds=14 if smoke and profile == "mixed" else 4 if smoke else 90,
        voteOffset=2 if smoke else 30,
        closeAt=10 if smoke else 75,
    ), options


def reconcile(origin, connection, plan, options, records):
    code = plan["code"]
    expected = Counter()
    if plan["profile"] == "read":
        expected.update({option: 250 for option in options})
    ambiguous_missing = 0
    unresolved = 0
    recovered = 0
    receipt_mismatches = 0
    for point in records:
        if point["kind"] != "vote":
            continue
        entry = plan["votes"][point["index"]]
        if point["valid"]:
            expected[entry["option"]] += 1
        elif not point["conflict"]:
            receipt_mismatches += point["status"] in (200, 201)
            try:
                status, saved, _ = api(
                    origin, f"/polls/{code}/me", cookie=entry["cookie"]
                )
            except (URLError, TimeoutError, json.JSONDecodeError):
                unresolved += 1
                continue
            if status != 200:
                unresolved += 1
            elif saved is None:
                ambiguous_missing += 1
            elif isinstance(saved, dict) and saved.get("option_id") == entry["option"]:
                expected[entry["option"]] += 1
                recovered += 1
            else:
                unresolved += 1
    result = {}
    api_counts = []
    try:
        status, response, _ = api(origin, f"/polls/{code}/results")
        if status == 200 and isinstance(response, dict):
            by_option = {
                option["id"]: option["count"] for option in response["options"]
            }
            api_counts = [by_option[option] for option in options]
            result = response
    except (URLError, TimeoutError, json.JSONDecodeError, KeyError, TypeError):
        pass  # Keep the raw trial and mark result integrity unverified.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT option_id, count(*) FROM votes WHERE poll_id = "
            "(SELECT id FROM polls WHERE code = %s) GROUP BY option_id",
            (code,),
        )
        stored = {str(key): value for key, value in cursor.fetchall()}
    connection.commit()
    want = [expected[option] for option in options]
    database = [stored.get(option, 0) for option in options]
    closes = [point.get("counts") for point in records if point["kind"] == "close"]
    must_close = plan["profile"] in ("mixed", "race")
    close_agrees = not must_close or (
        closes == [database] and result.get("state") == "closed"
    )
    return dict(
        expected=want,
        database=database,
        api=api_counts,
        state=result.get("state"),
        consistent=(
            not unresolved
            and not receipt_mismatches
            and close_agrees
            and want == database == api_counts
            and result.get("total") == sum(want)
        ),
        unresolved_not_recorded=ambiguous_missing,
        unresolved_receipts=unresolved,
        recovered_receipts=recovered,
        receipt_mismatches=receipt_mismatches,
        close_agrees=close_agrees,
    )


def telemetry(path, offset):
    results = []
    with path.open("rb") as stream:
        stream.seek(offset)
        for line in stream:
            if not line.startswith(b"{"):
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (
                event.get("event") == "http_request"
                and event.get("route") == "/api/v1/polls/{code}/results"
                and event.get("status") == 200
            ):
                results.append(event)
    if not results:
        return {"successful_results_including_warmup": 0}
    return {
        "successful_results_including_warmup": len(results),
        "median_db_ms": median(row["db_ms"] for row in results),
        "median_server_ms": median(row["duration_ms"] for row in results),
        "sql_statements_total": sum(row["db_statements"] for row in results),
    }


def pg_telemetry(connection):
    row = connection.execute(
        "SELECT coalesce(sum(calls),0)::bigint, "
        "coalesce(sum(total_exec_time),0)::float8, "
        "coalesce(sum(calls) FILTER (WHERE query ILIKE "
        "'%count(votes.option_id)%vote_count%'),0)::bigint, "
        "coalesce(sum(total_exec_time) FILTER (WHERE query ILIKE "
        "'%count(votes.option_id)%vote_count%'),0)::float8 "
        "FROM pg_stat_statements"
    ).fetchone()
    connection.commit()
    return dict(
        zip(
            ("all_calls", "all_exec_ms", "aggregate_calls", "aggregate_exec_ms"),
            row,
            strict=True,
        )
    )


def trial(connection, origin, environment, args, profile, n, index, revision, api_log):
    plan, options = plan_trial(origin, connection, profile, n, args.smoke)
    name = f"{profile}-{n}-t{index}"
    ledger = args.out / f"{name}.ledger.jsonl"
    summary = args.out / f"{name}.summary.json"
    offset = api_log.stat().st_size
    connection.execute("SELECT pg_stat_statements_reset()")
    connection.commit()
    with tempfile.TemporaryDirectory(prefix="voteax-load-plan-") as raw_dir:
        plan_file = Path(raw_dir) / "plan.json"
        plan_file.write_text(json.dumps(plan))
        k6_environment = environment | {
            "VOTEAX_LOAD_PLAN": str(plan_file),
            "VOTEAX_LOAD_SUMMARY": str(summary),
        }
        process = subprocess.run(
            [
                "k6",
                "run",
                "--quiet",
                "--no-usage-report",
                "--log-format",
                "raw",
                "--console-output",
                ledger,
                ROOT / "load/scenario.js",
            ],
            env=k6_environment,
            check=False,
        )
    if process.returncode:
        raise RuntimeError(f"k6 {name} failed ({process.returncode})")
    server_telemetry = telemetry(api_log, offset)
    sql_telemetry = pg_telemetry(connection)
    records = (
        [json.loads(line) for line in ledger.read_text().splitlines()]
        if ledger.exists()
        else []
    )
    metrics = json.loads(summary.read_text())["metrics"]

    def metric(key, field="count"):
        return metrics.get(key, {}).get("values", {}).get(field, 0)

    integrity = reconcile(origin, connection, plan, options, records)
    actual_reads = metric("result_attempts")
    successful_reads = metric("result_ok")
    result = {
        "profile": profile,
        "n": n,
        "trial": index,
        "revision": revision,
        "seed": SEED,
        "attempts": metric("measured_attempts"),
        "errors": metric("unexpected"),
        "read_attempts": actual_reads,
        "vote_attempts": metric("vote_attempts"),
        "planned_reads": plan["readSeconds"] * plan["readerRate"],
        "planned_votes": len(plan["votes"]),
        "dropped": metric("dropped_iterations"),
        "extra_vote_slots": metric("extra_vote_slots"),
        "extra_read_slots": metric("extra_read_slots"),
        "read_rps": actual_reads / plan["readSeconds"],
        "read_window_seconds": plan["readSeconds"],
        "vote_rps": metric("vote_attempts") / 5,
        "successful_read_aggregations": successful_reads,
        "aggregations_per_second": successful_reads / plan["readSeconds"],
        "read_status_counts": {
            "200": successful_reads,
            "429": metric("result_429"),
            "other4xx": metric("result_other_4xx"),
            "5xx": metric("result_5xx"),
            "other": metric("result_other"),
        },
        "read_stats_ms": metrics.get("result_ms", {}).get("values", {}),
        "read_peak_stats_ms": metrics.get("result_peak_ms", {}).get("values", {}),
        "vote_stats_ms": metrics.get("vote_ms", {}).get("values", {}),
        "status_counts": dict(Counter(f"{p['kind']}:{p['status']}" for p in records)),
        "integrity": integrity,
        "server_telemetry": server_telemetry,
        "sql_telemetry_including_warmup": sql_telemetry,
    }
    result["complete"] = (
        result["dropped"] == 0
        and result["planned_reads"] == actual_reads
        and result["planned_votes"] == result["vote_attempts"]
        and bool(integrity["api"])
        and not integrity["unresolved_receipts"]
        and (
            profile != "race"
            or any(p["kind"] == "replay_setup" and p["completed"] for p in records)
        )
    )
    (args.out / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        f"{name}: {result['attempts']} attempts, {result['errors']} unexpected, "
        f"{result['dropped']} dropped, integrity={integrity['consistent']}",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--revision", help="Published SHA of the identical runtime")
    parser.add_argument("--trial", action="append", type=int, choices=(1, 2, 3))
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--size", action="append", type=int, choices=(100, 500, 1000))
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    current = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    revision = args.revision or current
    if re.fullmatch(r"[a-f0-9]{40}", revision) is None:
        parser.error("--revision requires the full Git SHA")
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
    run_info = {
        "revision": revision,
        "harness_head": current,
        "seed": SEED,
        "database": "isolated PostgreSQL native",
        "postgres": subprocess.check_output(
            [args.pg_bin / "postgres", "--version"], text=True
        ).strip(),
        "k6": subprocess.check_output(["k6", "version"], text=True).strip(),
        "platform": platform.platform(),
        "network": "IPv4 loopback",
        "cpu_count": os.cpu_count(),
        "app_processes": 1,
        "same_machine": True,
    }
    hardware = subprocess.run(
        ["sysctl", "-n", "hw.model", "hw.memsize"], capture_output=True, text=True
    ).stdout.splitlines()
    if len(hardware) == 2:
        run_info["hardware_model"] = hardware[0]
        run_info["hardware_memory_bytes"] = int(hardware[1])
    with tempfile.TemporaryDirectory(prefix="voteax-local-load-") as working:
        with stand(args.pg_bin, Path(working), revision) as (
            origin,
            db_url,
            environment,
            api_log,
        ):
            with psycopg.connect(db_url) as connection:
                connection.execute("CREATE EXTENSION pg_stat_statements")
                run_info["postgres_settings"] = dict(
                    connection.execute(
                        "SELECT name, setting || COALESCE(unit, '') FROM pg_settings "
                        "WHERE name IN ('shared_buffers','work_mem','max_connections',"
                        "'fsync','synchronous_commit','max_wal_size') ORDER BY name"
                    ).fetchall()
                )
                connection.commit()
                (args.out / "stand.json").write_text(
                    json.dumps(run_info, indent=2) + "\n"
                )
                for index in args.trial or ([1] if args.smoke else [1, 2, 3]):
                    for profile in args.profile or PROFILES:
                        sizes = args.size or (
                            [10]
                            if args.smoke
                            else [1000]
                            if profile == "race"
                            else [100, 500, 1000]
                        )
                        for n in sizes:
                            trial(
                                connection,
                                origin,
                                environment,
                                args,
                                profile,
                                n,
                                index,
                                revision,
                                api_log,
                            )


if __name__ == "__main__":
    main()

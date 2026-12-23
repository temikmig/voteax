"""Manage isolated, expiring Preview leases from a trusted CI entry point."""

import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from http.cookies import SimpleCookie
from pathlib import Path
from secrets import token_urlsafe
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from release_cloud import host

LEASE_HOURS = 72
LEASE = re.compile(r"voteax-r([1-9][0-9]*)-pr([1-9][0-9]*)-[1-9][0-9]*-[1-9][0-9]*")
POLL_CODE = re.compile(r"[A-Z0-9]{10}")
SHA = re.compile(r"[0-9a-f]{40}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def env(name: str, pattern: str = r"[^\r\n]+") -> str:
    value = os.getenv(name, "")
    if not re.fullmatch(pattern, value):
        raise ValueError(f"{name} is missing or invalid")
    return value


def api(
    provider: str, path: str, method: str = "GET", data: Any = None
) -> dict[str, Any]:
    base, token = {
        "neon": ("https://console.neon.tech/api/v2", "PREVIEW_NEON_API_KEY"),
        "vercel": ("https://api.vercel.com", "VERCEL_TOKEN"),
    }[provider]
    headers = {"Authorization": f"Bearer {env(token)}", "Accept": "application/json"}
    payload = None
    if data is not None:
        payload = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = Request(base + path, headers=headers, data=payload, method=method)
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            raw = response.read()
            return dict(json.loads(raw)) if raw else {}
    except HTTPError as error:
        if method == "DELETE" and error.code == 404:
            return {}
        raise RuntimeError(f"{provider} {method} failed (HTTP {error.code})") from None


def neon_project() -> str:
    return "/projects/" + env("PREVIEW_NEON_PROJECT_ID", r"[a-z0-9-]+")


def parent_branch() -> str:
    return env("PREVIEW_NEON_PARENT_BRANCH_ID", r"br-[a-z0-9-]+")


def vercel_project() -> tuple[str, str]:
    return (
        env("PREVIEW_VERCEL_PROJECT_ID", r"prj_[A-Za-z0-9]+"),
        env("PREVIEW_VERCEL_SCOPE", r"[a-z0-9-]+"),
    )


def lease_matches(name: str, pr: str) -> bool:
    match = LEASE.fullmatch(name)
    repo_id = env("GITHUB_REPOSITORY_ID", r"[1-9][0-9]*")
    return bool(match and match[1] == repo_id and (pr == "expired" or match[2] == pr))


def require_protected_project(project: str, scope: str) -> None:
    details = api("vercel", f"/v9/projects/{project}?{urlencode({'slug': scope})}")
    protection = details.get("ssoProtection") or {}
    if details.get("id") != project or protection.get("deploymentType") not in {
        "all_except_custom_domains",
        "prod_deployment_urls_and_all_previews",
        "all",
        "preview",
    }:
        raise RuntimeError("configure Vercel Authentication for the Preview project")


def cleanup(pr: str) -> None:
    project, scope = vercel_project()
    owner = env("GITHUB_REPOSITORY", r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
    cutoff = int((datetime.now(UTC) - timedelta(hours=LEASE_HOURS)).timestamp() * 1000)
    count = 0
    cursor = None
    for _ in range(100):
        params = {"projectId": project, "slug": scope, "limit": 100}
        if cursor is not None:
            params["until"] = cursor
        page = api("vercel", "/v6/deployments?" + urlencode(params))
        for deployment in page["deployments"]:
            meta = deployment.get("meta") or {}
            identifier = deployment.get("uid", "")
            if (
                deployment.get("projectId") == project
                and deployment.get("target") in (None, "preview")
                and meta.get("voteaxRepo") == owner
                and lease_matches(meta.get("voteaxLease", ""), pr)
                and re.fullmatch(r"dpl_[A-Za-z0-9]+", identifier)
                and (pr != "expired" or int(deployment["created"]) < cutoff)
            ):
                api(
                    "vercel",
                    f"/v13/deployments/{identifier}?{urlencode({'slug': scope})}",
                    "DELETE",
                )
                count += 1
        cursor = page.get("pagination", {}).get("next")
        if cursor is None:
            break
    else:
        raise RuntimeError("Vercel lease pagination limit reached")

    # The Neon TTL covers expired branches even if Vercel cleanup is interrupted.
    branches = api("neon", neon_project() + "/branches")["branches"]
    for branch in branches:
        expires = branch.get("expires_at")
        if (
            branch.get("parent_id") == parent_branch()
            and lease_matches(branch.get("name", ""), pr)
            and not branch.get("default")
            and isinstance(expires, str)
            and (
                pr != "expired" or datetime.fromisoformat(expires) <= datetime.now(UTC)
            )
        ):
            identifier = branch["id"]
            if not re.fullmatch(r"br-[a-z0-9-]+", identifier):
                raise ValueError("unexpected Neon branch ID")
            api("neon", neon_project() + f"/branches/{identifier}", "DELETE")
    print(f"Removed {count} managed Preview deployment(s).", flush=True)


def provision(name: str, migration_role: str, runtime_role: str) -> tuple[str, str]:
    expires = datetime.now(UTC) + timedelta(hours=LEASE_HOURS)
    response = api(
        "neon",
        neon_project() + "/branches",
        "POST",
        {
            "branch": {
                "name": name,
                "parent_id": parent_branch(),
                "expires_at": expires.isoformat(),
            },
            "endpoints": [{"type": "read_write"}],
        },
    )
    branch = response["branch"]["id"]
    expiration = response["branch"].get("expires_at")
    if (
        not re.fullmatch(r"br-[a-z0-9-]+", branch)
        or response["branch"].get("parent_id") != parent_branch()
        or not expiration
        or abs(datetime.fromisoformat(expiration) - expires) > timedelta(seconds=2)
    ):
        raise RuntimeError("Neon did not confirm the requested branch and expiration")

    def connection(role: str, pooled: bool) -> str:
        params = {
            "branch_id": branch,
            "database_name": env("PREVIEW_NEON_DATABASE", r"[a-z_][a-z0-9_]*"),
            "role_name": role,
            "pooled": "true" if pooled else "false",
        }
        for attempt in range(12):
            try:
                uri = api(
                    "neon", neon_project() + "/connection_uri?" + urlencode(params)
                )["uri"]
                print(f"::add-mask::{uri}", flush=True)
                return str(uri)
            except RuntimeError:
                if attempt == 11:
                    raise
                time.sleep(3)
        raise AssertionError("unreachable")

    return (
        connection(migration_role, False),
        connection(runtime_role, True),
    )


def child_env() -> dict[str, str]:
    return {
        name: os.environ[name]
        for name in ("PATH", "HOME", "LANG")
        if name in os.environ
    }


def migrate(direct: str, runtime: str, role: str) -> str:
    from psycopg import connect, sql
    from sqlalchemy.engine import make_url

    trusted_api = Path(__file__).resolve().parents[1] / "apps/api"
    command = [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"]
    result = subprocess.run(
        command,
        cwd=trusted_api,
        env={**child_env(), "VOTEAX_MIGRATION_DATABASE_URL": direct},
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("isolated Preview migration failed")
    password = token_urlsafe(32)
    print(f"::add-mask::{password}", flush=True)
    with connect(direct) as connection:
        connection.execute(
            sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                sql.Identifier(role), sql.Literal(password)
            )
        )
        connection.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role))
        )
        connection.execute(
            sql.SQL("GRANT SELECT ON TABLE alembic_version TO {}").format(
                sql.Identifier(role)
            )
        )
        connection.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE "
                "polls, options, votes, http_rate_buckets TO {}"
            ).format(sql.Identifier(role))
        )
    runtime = (
        make_url(runtime).set(password=password).render_as_string(hide_password=False)
    )
    print(f"::add-mask::{runtime}", flush=True)
    with connect(runtime) as connection:
        result = connection.execute(
            "SELECT version_num, has_schema_privilege(current_user, 'public', 'CREATE')"
            " FROM alembic_version"
        ).fetchone()
        if result is None or result[1]:
            raise RuntimeError("Preview runtime role has unexpected schema access")
    print("Изолированная база Preview мигрирована.", flush=True)
    return runtime


def call(
    argv: list[str], cwd: Path, *, content: bytes | None = None, timeout: int = 50
) -> bytes:
    result = subprocess.run(
        argv,
        cwd=cwd,
        env=child_env(),
        input=content,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Vercel CLI {argv[1]} failed (exit {result.returncode})")
    return result.stdout


def preview_origin(
    project: str, scope: str, repo: str, lease: str, revision: str
) -> str:
    metadata = {"voteaxRepo": repo, "voteaxLease": lease, "gitCommitSha": revision}
    params = {
        "projectId": project,
        "slug": scope,
        "state": "READY",
        **{f"meta-{name}": value for name, value in metadata.items()},
    }
    deployments = api("vercel", "/v7/deployments?" + urlencode(params))["deployments"]
    matches = [
        entry.get("url")
        for entry in deployments
        if entry.get("projectId") == project
        and entry.get("target") in (None, "preview")
        and all(
            (entry.get("meta") or {}).get(name) == value
            for name, value in metadata.items()
        )
    ]
    if len(matches) != 1 or not isinstance(matches[0], str):
        raise RuntimeError(
            "Vercel did not confirm exactly one matching Preview deployment"
        )
    try:
        return "https://" + host(matches[0])
    except ValueError:
        raise RuntimeError("unexpected Preview deployment hostname") from None


def smoke(origin: str, revision: str, protection_secret: str) -> None:
    from release_cloud import Scripts

    opener = build_opener(NoRedirect())
    try:
        with opener.open(Request(origin + "/"), timeout=25):
            raise RuntimeError("Preview is accessible without authentication")
    except HTTPError as error:
        if error.code not in {302, 307, 401, 403}:
            raise RuntimeError(
                f"Unexpected Preview protection HTTP {error.code}"
            ) from None

    def page(path: str) -> bytes:
        request = Request(
            origin + path, headers={"x-vercel-protection-bypass": protection_secret}
        )
        with opener.open(request, timeout=25) as response:
            return bytes(response.read())

    html = page("/").decode()
    assets = Scripts()
    assets.feed(html)
    if "Опросник VoteAX" not in html or not assets.assets or not page(assets.assets[0]):
        raise RuntimeError("Unexpected Preview page or missing Next.js static asset")

    def request(
        path: str,
        status: int,
        payload: dict[str, Any] | None = None,
        cookie: str = "",
        key: str = "",
    ) -> tuple[Any, SimpleCookie[str]]:
        headers = {
            "Cache-Control": "no-cache",
            "x-vercel-protection-bypass": protection_secret,
        }
        if payload is not None:
            headers.update(
                {
                    "Origin": origin,
                    "Content-Type": "application/json",
                    "X-Poll-Client": "voteax-web",
                }
            )
        if cookie:
            headers["Cookie"] = cookie
        if key:
            headers["Idempotency-Key"] = key
        outgoing = Request(
            origin + path,
            headers=headers,
            data=json.dumps(payload).encode() if payload is not None else None,
        )
        cookies: SimpleCookie[str] = SimpleCookie()
        try:
            with build_opener(NoRedirect()).open(outgoing, timeout=25) as response:
                if response.status != status:
                    raise RuntimeError(
                        f"Preview expected HTTP {status}, got {response.status}"
                    )
                body = response.read()
                for value in response.headers.get_all("Set-Cookie", []):
                    cookies.load(value)
        except HTTPError as error:
            raise RuntimeError(f"Preview lifecycle got HTTP {error.code}") from None
        return (json.loads(body) if body else None, cookies)

    def signed_cookie(cookies: SimpleCookie[str], name: str) -> str:
        value = cookies[name].value
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", value):
            raise ValueError("unexpected Preview cookie")
        return f"{name}={value}"

    ready, _ = request("/api/v1/health/ready", 200)
    if ready != {"status": "ok", "revision": revision}:
        raise RuntimeError("Preview readiness or revision mismatch")
    _, session = request("/api/v1/session", 204, {})
    poll, cookies = request(
        "/api/v1/polls",
        201,
        {"question": "Проверка Preview", "options": ["Первый", "Второй"]},
        signed_cookie(session, "voteax_session"),
        str(uuid4()),
    )
    if not POLL_CODE.fullmatch(poll["code"]):
        raise ValueError("unexpected Preview poll code")
    root = f"/api/v1/polls/{poll['code']}"
    host = signed_cookie(cookies, "voteax_host")
    _, voter_cookies = request("/api/v1/session", 204, {})
    voter = signed_cookie(voter_cookies, "voteax_session")
    opened, _ = request(root + "/host/open", 200, {}, host)
    vote = {"option_id": opened["options"][0]["id"]}
    receipt, _ = request(root + "/votes", 201, vote, voter)
    replay, _ = request(root + "/votes", 200, vote, voter)
    own, _ = request(root + "/me", 200, cookie=voter)
    closed, _ = request(root + "/host/close", 200, {}, host)
    public, _ = request(root + "/results", 200)
    if (
        receipt != replay
        or receipt != own
        or receipt["option_id"] != vote["option_id"]
        or closed != public
        or closed["total"] != 1
        or closed["state"] != "closed"
        or [item["count"] for item in closed["options"]] != [1, 0]
    ):
        raise RuntimeError("Preview lifecycle result mismatch")


def deploy(pr: str, revision: str) -> None:
    if not SHA.fullmatch(revision):
        raise ValueError("invalid Preview revision")
    project, scope = vercel_project()
    protection_secret = env("PREVIEW_AUTOMATION_BYPASS_SECRET")
    env("VERCEL_TOKEN")
    env("PREVIEW_NEON_API_KEY")
    neon_project()
    parent_branch()
    env("PREVIEW_NEON_DATABASE", r"[a-z_][a-z0-9_]*")
    migration_role = env("PREVIEW_NEON_MIGRATION_ROLE", r"[a-z_][a-z0-9_]*")
    runtime_role = env("PREVIEW_NEON_RUNTIME_ROLE", r"[a-z_][a-z0-9_]*")
    if migration_role == runtime_role:
        raise ValueError("migration and runtime roles must differ")
    repo = env("GITHUB_REPOSITORY", r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
    require_protected_project(project, scope)
    repo_id = env("GITHUB_REPOSITORY_ID", r"[1-9][0-9]*")
    run = env("GITHUB_RUN_ID", r"[1-9][0-9]*")
    attempt = env("GITHUB_RUN_ATTEMPT", r"[1-9][0-9]*")
    lease = f"voteax-r{repo_id}-pr{pr}-{run}-{attempt}"
    temporary = Path(env("RUNNER_TEMP"))
    candidate = temporary / "voteax-candidate"
    cli = [
        str(temporary / "voteax-vercel/node_modules/.bin/vercel"),
        "--scope",
        scope,
        "--token",
        env("VERCEL_TOKEN"),
    ]
    direct, runtime = provision(lease, migration_role, runtime_role)
    runtime = migrate(direct, runtime, runtime_role)
    settings = {"VOTEAX_DATABASE_URL": runtime, "VOTEAX_REVISION": revision}
    for key in ("SESSION", "HOST", "REF", "CLEANUP"):
        secret = token_urlsafe(32)
        print(f"::add-mask::{secret}", flush=True)
        settings[f"VOTEAX_{key}_SECRET"] = secret
    args = [
        cli[0],
        "deploy",
        "--project",
        project,
        "--environment",
        "preview",
        "--yes",
        *cli[1:],
        "--meta",
        f"voteaxRepo={repo}",
        "--meta",
        f"voteaxLease={lease}",
        "--meta",
        f"gitCommitSha={revision}",
    ]
    for key, value in settings.items():
        args.extend(["--env", f"{key}={value}"])
    call(args, candidate, timeout=720)
    origin = preview_origin(project, scope, repo, lease, revision)
    print(f"Vercel confirmed the exact protected candidate at {origin}.", flush=True)
    smoke(origin, revision, protection_secret)
    with Path(env("GITHUB_STEP_SUMMARY")).open("a") as summary:
        summary.write(
            f"\n- SHA `{revision}`\n- Preview {origin}\n"
            "- Миграция и HTTP-сценарий прошли\n"
        )
    print("Проверка HTTP-сценария Preview прошла.", flush=True)


def main() -> None:
    args = sys.argv[1:]
    if (
        len(args) == 2
        and args[0] == "cleanup"
        and (args[1] == "expired" or re.fullmatch(r"[1-9][0-9]*", args[1]))
    ):
        cleanup(args[1])
    elif (
        len(args) == 3 and args[0] == "deploy" and re.fullmatch(r"[1-9][0-9]*", args[1])
    ):
        deploy(args[1], args[2])
    else:
        raise ValueError("invalid Preview command")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if type(error) is RuntimeError:
            print(str(error), file=sys.stderr)
        else:
            print(f"Preview failed ({type(error).__name__})", file=sys.stderr)
        raise SystemExit(1) from None

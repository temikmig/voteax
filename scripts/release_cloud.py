"""Read-only release checks and guarded Vercel promotion."""

import argparse
import json
import os
import re
import subprocess
import time
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from release_verify import require


class AliasChangeRejected(Exception):
    """Safe diagnostic containing only the operation and its HTTP status."""

    def __init__(self, action: str, status: int) -> None:
        super().__init__(f"Vercel {action} API returned HTTP {status}")
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        source = dict(attrs).get("src")
        if (
            tag == "script"
            and source
            and re.fullmatch(r"/_next/static/[A-Za-z0-9._/-]+\.js", source)
        ):
            self.assets.append(source)


def host(value: str) -> str:
    require(
        bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.vercel\.app", value)),
        "Expected an exact Vercel hostname",
    )
    return value


def settings() -> tuple[str, str]:
    team = os.environ.get("VERCEL_TEAM_ID", "")
    project = os.environ.get("VERCEL_PROJECT_ID", "")
    require(bool(re.fullmatch(r"team_[A-Za-z0-9]+", team)), "Invalid Vercel team ID")
    require(
        bool(re.fullmatch(r"prj_[A-Za-z0-9]+", project)), "Invalid Vercel project ID"
    )
    return team, project


def metadata(path: str, *, missing_ok: bool = False) -> dict[str, Any] | None:
    team, _ = settings()
    access_token = os.environ.get("VERCEL_TOKEN")
    if not access_token:
        result = vercel("api", path, "--raw", "--include", check=False)
        if result.returncode:
            if missing_ok and re.search(rb"\(404\)", result.stderr):
                return None
            raise ValueError("Vercel CLI metadata request failed")
        _, sep, body = result.stdout.partition(b"\n\n")
        if not sep:
            _, sep, body = result.stdout.partition(b"\r\n\r\n")
        require(bool(sep), "Malformed Vercel CLI metadata")
        fetched: dict[str, Any] = json.loads(body)
        return fetched
    req = Request(
        "https://api.vercel.com" + path + "&" + urlencode({"teamId": team}),
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as result:
            data: dict[str, Any] = json.load(result)
    except HTTPError as exc:
        if exc.code == 404 and missing_ok:
            return None
        raise
    return data


def deployment(identifier: str) -> dict[str, Any]:
    _, project = settings()
    data = metadata(f"/v13/deployments/{quote(identifier, safe='')}?")
    assert data is not None
    require(
        data.get("projectId") == project
        and data.get("target") == "production"
        and data.get("readyState") == "READY",
        "Unexpected deployment project, target or readiness",
    )
    return data


def deployment_id(value: Any) -> str:
    require(
        isinstance(value, str) and bool(re.fullmatch(r"dpl_[A-Za-z0-9]+", value)),
        "Invalid Vercel deployment ID",
    )
    return str(value)


def alias(public: str) -> str | None:
    _, project = settings()
    data = metadata(f"/v4/aliases/{host(public)}?", missing_ok=True)
    if data is None:
        return None
    require(
        data.get("projectId") == project and not data.get("redirect"),
        "Production alias belongs to another configuration",
    )
    return deployment_id(data.get("deploymentId"))


def project_state() -> str | None:
    team, project = settings()
    data = metadata(f"/v9/projects/{project}?rollbackInfo=true")
    assert data is not None
    require(
        data.get("id") == project and data.get("accountId") == team,
        "Project ownership mismatch",
    )
    request = data.get("lastAliasRequest")
    if request is None:
        return None
    status = request.get("jobStatus")
    require(
        status in {"pending", "in-progress", "succeeded", "failed", "skipped"},
        "Unknown production alias operation state",
    )
    return str(status)


def wait_alias_job() -> None:
    for _ in range(13):
        if project_state() not in {"pending", "in-progress"}:
            return
        time.sleep(5)
    raise ValueError("Alias change still active; owner verification required")


def change_alias(action: str, target: str) -> None:
    team, project = settings()
    target = deployment_id(target)
    version, accepted = {"promote": ("v10", {201, 202}), "rollback": ("v1", {201})}[
        action
    ]
    token = os.environ.get("VERCEL_TOKEN")
    require(bool(token), "Vercel alias changes require the configured production token")
    query = urlencode({"teamId": team})
    req = Request(
        f"https://api.vercel.com/{version}/projects/{project}/{action}/{target}?{query}",
        headers={"Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as result:
            status = result.status
    except HTTPError as exc:
        status = exc.code
        exc.close()
    if status not in accepted:
        raise AliasChangeRejected(action, status)


def wait_alias_transition(public: str, target: str) -> None:
    for _ in range(36):
        if (
            project_state() not in {"pending", "in-progress"}
            and alias(public) == target
        ):
            return
        time.sleep(5)
    raise ValueError("Production alias did not settle on the expected deployment")


def apply_alias_change(action: str, public: str, target: str) -> None:
    try:
        change_alias(action, target)
    except AliasChangeRejected as exc:
        # A conflicting or failed provider request can outlive its HTTP response.
        print(exc, flush=True)
        if exc.status < 500:
            wait_alias_job()
            if alias(public) != target:
                raise
    except (ConnectionError, TimeoutError, URLError):
        # A client timeout cannot cancel an accepted Vercel operation.
        print(
            "Alias API response lost; owner must confirm if verification fails",
            flush=True,
        )
    wait_alias_transition(public, target)


def vercel(*args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    binary = os.environ.get("VOTEAX_VERCEL_CLI")
    command = [binary] if binary else ["npx", "--yes", "vercel@69.7.0"]
    access_token = os.environ.get("VERCEL_TOKEN")
    authorization = ["--token", access_token] if access_token else []
    split = args.index("--") if "--" in args else len(args)
    result = subprocess.run(
        [
            *command,
            *args[:split],
            *authorization,
            "--scope",
            os.environ["VERCEL_SCOPE"],
            *args[split:],
        ],
        capture_output=True,
        check=False,
        timeout=1200,
    )
    if check:
        require(result.returncode == 0, "Vercel CLI operation failed")
    return result


def cli(*args: str) -> bytes:
    return vercel(*args).stdout


def staged_hostname(project: str, marker: str, sha: str) -> str:
    expected = {"voteaxRelease": marker, "gitCommitSha": sha}
    params = {
        "projectId": project,
        "state": "READY",
        "target": "production",
        **{f"meta-{key}": value for key, value in expected.items()},
    }
    records = metadata("/v7/deployments?" + urlencode(params))
    assert records is not None
    matches = [
        item.get("url")
        for item in records["deployments"]
        if item.get("projectId") == project
        and item.get("target") == "production"
        and all(
            (item.get("meta") or {}).get(key) == value
            for key, value in expected.items()
        )
    ]
    require(
        len(matches) == 1, "Expected one Vercel deployment for this release attempt"
    )
    staged = matches[0]
    require(isinstance(staged, str), "Vercel did not return the staged hostname")
    return host(staged)


def protection_headers() -> dict[str, str]:
    secret = os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET", "")
    require(
        bool(secret and not re.search(r"[\r\n]", secret)),
        "Configure an explicitly authorized release automation credential",
    )
    return {"x-vercel-protection-bypass": secret}


def smoke(domain: str, sha: str, *, protected: bool) -> None:
    domain = host(domain)
    require(bool(re.fullmatch(r"[0-9a-f]{40}", sha)), "Invalid expected revision")
    headers = protection_headers() if protected else {}

    def get(path: str, status: int = 200) -> bytes:
        request = Request("https://" + domain + path, headers=headers)
        try:
            with build_opener(NoRedirect()).open(request, timeout=20) as result:
                require(result.status == status, "Public smoke HTTP status mismatch")
                return bytes(result.read())
        except HTTPError as exc:
            if exc.code != status:
                raise
            return bytes(exc.read())

    html = get("/").decode()
    require("Создать опрос" in html, "Unexpected app HTML")
    resources = Scripts()
    resources.feed(html)
    require(
        bool(resources.assets) and bool(get(resources.assets[0])), "Next asset missing"
    )
    for route in ("live", "ready"):
        status = json.loads(get(f"/api/v1/health/{route}"))
        require(
            status == {"status": "ok", "revision": sha}, f"Unexpected {route} or SHA"
        )
    # Read a deliberately unassigned valid code; prove routing and DB access.
    missing = json.loads(get("/api/v1/polls/ZZZZZZZZZZ", status=404))
    require(missing.get("code") == "poll_not_found", "Unexpected public API response")


def verify_previous(public: str, previous: str, sha: str) -> str | None:
    wait_alias_job()
    current_id = alias(public)
    if not previous:
        require(current_id is None and not sha, "First release requires no live alias")
        return None
    old = deployment_id(deployment(host(previous)).get("id"))
    require(current_id == old, "Production alias has moved")
    smoke(previous, sha, protected=True)
    return old


def publish(public: str, staged: str, sha: str, previous: str, old_sha: str) -> None:
    old_id = verify_previous(public, previous, old_sha)
    candidate_id = deployment_id(deployment(host(staged)).get("id"))
    smoke(staged, sha, protected=True)
    wait_alias_job()
    require(alias(public) == old_id, "Production alias has moved")
    apply_alias_change("promote", public, candidate_id)
    try:
        smoke(public, sha, protected=False)
    except Exception:
        wait_alias_job()
        if alias(public) == candidate_id and old_id:
            apply_alias_change("rollback", public, old_id)
            verify_previous(public, previous, old_sha)
            smoke(public, old_sha, protected=False)
            print("Previous deployment restored and verified")
        else:
            print("No safe automatic rollback target; owner action required")
        raise
    print(f"Verified published revision {sha} at https://{public}")


def stage(public: str, source: str, sha: str, previous: str, old_sha: str) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", sha)), "Invalid expected revision")
    protection_headers()
    verify_previous(public, previous, old_sha)
    _, project = settings()
    marker = uuid4().hex
    cli(
        "deploy",
        source,
        "--prod",
        "--skip-domain",
        "--yes",
        "--project",
        project,
        "--env",
        f"VOTEAX_REVISION={sha}",
        "--meta",
        f"voteaxRelease={marker}",
        "--meta",
        f"gitCommitSha={sha}",
    )
    staged = staged_hostname(project, marker, sha)
    candidate = deployment(staged)
    require(
        alias(public) != candidate["id"],
        "Staged deployment unexpectedly has public alias",
    )
    smoke(staged, sha, protected=True)
    print(staged)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["previous", "stage", "publish"])
    parser.add_argument("public")
    parser.add_argument("previous")
    parser.add_argument("previous_sha")
    parser.add_argument("--staged", default="")
    parser.add_argument("--source", default="")
    parser.add_argument("--sha", default="")
    args = parser.parse_args()
    try:
        if args.command == "previous":
            verify_previous(args.public, args.previous, args.previous_sha)
        elif args.command == "stage":
            stage(args.public, args.source, args.sha, args.previous, args.previous_sha)
        else:
            publish(
                args.public, args.staged, args.sha, args.previous, args.previous_sha
            )
    except Exception as exc:
        # CLI output and cloud bodies can contain credentials. Never print them.
        raise SystemExit(
            f"Release verification failed ({type(exc).__name__})"
        ) from None


if __name__ == "__main__":
    main()

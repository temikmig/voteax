"""Verify an exact GitHub revision and the required CI jobs before deployment."""

import argparse
import json
import os
import re
import subprocess
from typing import Any
from urllib.request import Request, urlopen

JOBS = {"web", "api", "e2e", "workflows", "required"}


def api(path: str) -> Any:
    repo = os.environ.get("GH_REPO", "")
    token = os.environ.get("GH_TOKEN", "")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo):
        raise ValueError("Invalid GitHub repository")
    if not token:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise ValueError("Missing GitHub job token")
        result = subprocess.run(
            ["gh", "api", f"repos/{repo}/{path}"],
            capture_output=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise OSError("GitHub metadata request failed")
        return json.loads(result.stdout)
    req = Request(
        f"https://api.github.com/repos/{repo}/{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(req, timeout=15) as result:
        return json.load(result)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify(mode: str, sha: str, pr: str | None) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", sha)), "Expected a full Git SHA")
    repo = os.environ.get("GH_REPO", "")
    event = "push" if mode == "production" else "pull_request"
    if mode == "production":
        require(api("git/ref/heads/main")["object"]["sha"] == sha, "main has moved")
    else:
        require(bool(pr and pr.isascii() and pr.isdecimal()), "Invalid PR number")
        pull = api(f"pulls/{pr}")
        head_repo = pull["head"].get("repo") or {}
        require(
            pull["state"] == "open"
            and pull["base"]["ref"] == "main"
            and head_repo.get("full_name") == repo
            and pull["user"]["login"].casefold() == repo.split("/", 1)[0].casefold()
            and pull["head"]["sha"] == sha,
            "PR is closed, untrusted or has moved",
        )

    runs = api(
        f"actions/workflows/ci.yml/runs?head_sha={sha}&event={event}&per_page=30"
    )["workflow_runs"]
    matching = [
        run
        for run in runs
        if run["head_sha"] == sha
        and run["event"] == event
        and run["head_repository"]["full_name"] == repo
        and (
            run["head_branch"] == "main"
            if mode == "production"
            else any(str(item["number"]) == pr for item in run["pull_requests"])
        )
    ]
    require(bool(matching), "No matching CI run")
    run = max(matching, key=lambda item: item["id"])
    trigger = os.environ.get("VOTEAX_TRIGGER_CI_RUN", "")
    if mode == "preview" and trigger:
        require(
            str(run["id"]) == trigger and run["run_attempt"] == 1,
            "Preview trigger is not the latest first-attempt CI run",
        )
        owner = repo.split("/", 1)[0].casefold()
        require(
            all(
                run[key]["login"].casefold() == owner
                for key in ("actor", "triggering_actor")
            ),
            "Preview trigger did not come from the owner",
        )
    require(
        run["status"] == "completed" and run["conclusion"] == "success",
        "Latest matching CI run has not passed",
    )
    jobs = api(
        f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100"
    )["jobs"]
    completed = {
        job["name"]
        for job in jobs
        if job["status"] == "completed" and job["conclusion"] == "success"
    }
    require(JOBS <= completed, "One or more required jobs were skipped or unsuccessful")
    print(f"Verified {mode} SHA {sha}; CI run {run['id']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preview", "production"])
    parser.add_argument("sha")
    parser.add_argument("pr", nargs="?")
    args = parser.parse_args()
    try:
        verify(args.mode, args.sha, args.pr)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        # Never include an untrusted provider response or credential in CI logs.
        if (
            type(exc) is ValueError
            and exc.args
            and exc.args[0]
            in {
                "Expected a full Git SHA",
                "main has moved",
                "Invalid PR number",
                "PR is closed, untrusted or has moved",
                "No matching CI run",
                "Preview trigger is not the latest first-attempt CI run",
                "Preview trigger did not come from the owner",
                "Latest matching CI run has not passed",
                "One or more required jobs were skipped or unsuccessful",
            }
        ):
            raise SystemExit(exc.args[0]) from None
        raise SystemExit("Failed to verify GitHub CI metadata") from None


if __name__ == "__main__":
    main()

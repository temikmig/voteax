"""Offline behavior checks for release control. No provider writes."""

import importlib
from pathlib import Path
from unittest.mock import MagicMock, Mock, call

import pytest

SHA = "a" * 40
OLD = "old-immutable.vercel.app"
NEW = "new-immutable.vercel.app"
PUBLIC = "public.vercel.app"


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    return importlib.import_module("release_verify"), importlib.import_module(
        "release_cloud"
    )


def test_staged_deploy_resolves_exact_metadata_without_parsing_cli_output(
    modules, monkeypatch, capsys
):
    _, cloud = modules
    project = "prj_123"
    marker = "4" * 32
    found = {
        "projectId": project,
        "target": "production",
        "url": NEW,
        "meta": {"voteaxRelease": marker, "gitCommitSha": SHA},
    }
    candidates = [
        {**found, "projectId": "prj_other"},
        {**found, "target": "preview"},
        {**found, "meta": {**found["meta"], "gitCommitSha": "b" * 40}},
        found,
    ]
    query = Mock(return_value={"deployments": candidates})
    command = Mock(return_value=b"unexpected CLI format\n")
    monkeypatch.setattr(cloud, "metadata", query)
    monkeypatch.setattr(cloud, "cli", command)
    monkeypatch.setattr(cloud, "uuid4", Mock(return_value=Mock(hex=marker)))
    monkeypatch.setattr(cloud, "settings", Mock(return_value=("team_123", project)))
    monkeypatch.setattr(cloud, "protection_headers", Mock())
    monkeypatch.setattr(cloud, "verify_previous", Mock())
    monkeypatch.setattr(cloud, "deployment", Mock(return_value={"id": "staged"}))
    monkeypatch.setattr(cloud, "alias", Mock(return_value="live"))
    smoke = Mock()
    monkeypatch.setattr(cloud, "smoke", smoke)

    cloud.stage(PUBLIC, "archive", SHA, OLD, "b" * 40)

    assert capsys.readouterr().out == NEW + "\n"
    assert "--skip-domain" in command.call_args.args
    assert f"voteaxRelease={marker}" in command.call_args.args
    assert f"meta-voteaxRelease={marker}" in query.call_args.args[0]
    smoke.assert_called_once_with(NEW, SHA, protected=True)
    query.return_value = {"deployments": [found, {**found, "url": None}]}
    with pytest.raises(ValueError, match="one Vercel deployment"):
        cloud.staged_hostname(project, marker, SHA)
    query.return_value = {"deployments": [{**found, "url": "external.invalid"}]}
    with pytest.raises(ValueError, match="exact Vercel hostname"):
        cloud.staged_hostname(project, marker, SHA)


@pytest.mark.parametrize(
    "previous, installed, should_upgrade",
    [(OLD, ["head"], False), (OLD, ["older"], False), ("", [], True)],
)
def test_release_database_privileges(
    modules, monkeypatch, previous, installed, should_upgrade
):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "apps/api"))
    migrate = importlib.import_module("release_migrate")
    monkeypatch.setenv("PREVIOUS_URL", previous)
    monkeypatch.setenv(
        "VOTEAX_MIGRATION_DATABASE_URL", "postgresql://test@direct.invalid/test"
    )
    monkeypatch.setenv("VOTEAX_RELEASE_DB_HOST", "direct.invalid")
    monkeypatch.setenv("VOTEAX_RELEASE_DB_NAME", "test")
    monkeypatch.setattr(
        migrate.ScriptDirectory,
        "from_config",
        Mock(return_value=Mock(get_current_head=Mock(return_value="head"))),
    )
    engine = MagicMock()
    execute = engine.connect.return_value.__enter__.return_value.execute
    execute.return_value.scalars.return_value.all.side_effect = (
        [installed, ["head"]] if installed else [["head"]]
    )
    monkeypatch.setattr(migrate, "create_engine", Mock(return_value=engine))
    monkeypatch.setattr(
        migrate,
        "inspect",
        Mock(return_value=Mock(has_table=Mock(return_value=bool(installed)))),
    )
    upgrade = Mock()
    monkeypatch.setattr(migrate.command, "upgrade", upgrade)

    if previous and installed != ["head"]:
        with pytest.raises(ValueError, match="rollback contract"):
            migrate.main()
    else:
        migrate.main()
    assert upgrade.called == should_upgrade


def test_missing_protection_credential_does_not_run_provider_cli(modules, monkeypatch):
    _, cloud = modules
    monkeypatch.delenv("VERCEL_AUTOMATION_BYPASS_SECRET", raising=False)
    command = Mock()
    monkeypatch.setattr(cloud, "cli", command)
    with pytest.raises(ValueError, match="authorized release automation credential"):
        cloud.stage(PUBLIC, "archive", SHA, "", "")
    command.assert_not_called()


def test_ci_requires_latest_green_attempt_and_all_jobs(modules, monkeypatch):
    verify, _ = modules
    monkeypatch.setenv("GH_REPO", "owner/repo")
    run = {
        "id": 17,
        "run_attempt": 2,
        "head_sha": SHA,
        "head_repository": {"full_name": "owner/repo"},
        "head_branch": "main",
        "event": "push",
        "status": "completed",
        "conclusion": "success",
    }
    jobs = [
        {"name": name, "status": "completed", "conclusion": "success"}
        for name in sorted(verify.JOBS)
    ]
    reply = Mock(
        side_effect=[
            {"object": {"sha": SHA}},
            {"workflow_runs": [run]},
            {"jobs": jobs},
        ]
    )
    monkeypatch.setattr(verify, "api", reply)
    verify.verify("production", SHA, None)
    assert reply.call_args == call("actions/runs/17/attempts/2/jobs?per_page=100")

    reply.side_effect = [
        {"object": {"sha": SHA}},
        {"workflow_runs": [run]},
        {"jobs": jobs[:-1]},
    ]
    with pytest.raises(ValueError, match="required jobs"):
        verify.verify("production", SHA, None)

    reply.side_effect = [
        {"object": {"sha": SHA}},
        {"workflow_runs": [run, {**run, "id": 18, "conclusion": "failure"}]},
    ]
    with pytest.raises(ValueError, match="Latest"):
        verify.verify("production", SHA, None)


def test_automatic_preview_requires_current_owner_pr_and_trigger_run(
    modules, monkeypatch
):
    verify, _ = modules
    repo = "owner/repo"
    monkeypatch.setenv("GH_REPO", repo)
    monkeypatch.setenv("VOTEAX_TRIGGER_CI_RUN", "17")
    pr = {
        "state": "open",
        "base": {"ref": "main"},
        "head": {"sha": SHA, "repo": {"full_name": repo}},
        "user": {"login": "Owner"},
    }
    run = {
        "id": 17,
        "run_attempt": 1,
        "event": "pull_request",
        "head_sha": SHA,
        "head_repository": {"full_name": repo},
        "pull_requests": [{"number": 5}],
        "actor": {"login": "Owner"},
        "triggering_actor": {"login": "owner"},
        "status": "completed",
        "conclusion": "success",
    }
    jobs = [
        {"name": name, "status": "completed", "conclusion": "success"}
        for name in sorted(verify.JOBS)
    ]
    reply = Mock(side_effect=[pr, {"workflow_runs": [run]}, {"jobs": jobs}])
    monkeypatch.setattr(verify, "api", reply)
    verify.verify("preview", SHA, "5")
    assert reply.call_args == call("actions/runs/17/attempts/1/jobs?per_page=100")

    for rejected in (
        {**pr, "user": {"login": "other"}},
        {**pr, "state": "closed"},
        {**pr, "head": {**pr["head"], "repo": {"full_name": "other/repo"}}},
        {**pr, "head": {**pr["head"], "sha": "b" * 40}},
    ):
        reply.reset_mock(side_effect=True)
        reply.side_effect = [rejected]
        with pytest.raises(ValueError, match="closed, untrusted or has moved"):
            verify.verify("preview", SHA, "5")
        assert reply.call_count == 1

    for rejected in ({**run, "id": 18}, {**run, "run_attempt": 2}):
        reply.reset_mock(side_effect=True)
        reply.side_effect = [
            pr,
            {"workflow_runs": [run, rejected] if rejected["id"] == 18 else [rejected]},
        ]
        with pytest.raises(ValueError, match="latest first-attempt CI run"):
            verify.verify("preview", SHA, "5")
        assert reply.call_count == 2

    reply.reset_mock(side_effect=True)
    reply.side_effect = [
        pr,
        {"workflow_runs": [{**run, "triggering_actor": {"login": "other"}}]},
    ]
    with pytest.raises(ValueError, match="trigger did not come from the owner"):
        verify.verify("preview", SHA, "5")
    assert reply.call_count == 2


def test_promotion_timeout_does_not_assert_old_alias(modules, monkeypatch, capsys):
    _, cloud = modules
    monkeypatch.setattr(cloud, "verify_previous", Mock())
    monkeypatch.setattr(cloud, "deployment", Mock(return_value={"id": "candidate"}))
    monkeypatch.setattr(cloud, "smoke", Mock())
    command = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(cloud, "cli", command)
    monkeypatch.setattr(cloud, "alias", Mock(return_value="old"))
    monkeypatch.setattr(cloud, "wait_alias_job", Mock())
    with pytest.raises(TimeoutError):
        cloud.publish(PUBLIC, NEW, SHA, OLD, SHA)
    assert "owner must confirm" in capsys.readouterr().out
    assert command.call_count == 1


def test_failed_public_smoke_rolls_back_only_candidate(modules, monkeypatch):
    _, cloud = modules
    prior = Mock()
    monkeypatch.setattr(cloud, "verify_previous", prior)
    monkeypatch.setattr(cloud, "deployment", Mock(return_value={"id": "candidate"}))
    monkeypatch.setattr(cloud, "wait_alias_job", Mock())
    monkeypatch.setattr(cloud, "alias", Mock(return_value="candidate"))
    command = Mock()
    monkeypatch.setattr(cloud, "cli", command)
    smoke = Mock(side_effect=[None, ValueError("unhealthy"), None])
    monkeypatch.setattr(cloud, "smoke", smoke)
    with pytest.raises(ValueError, match="unhealthy"):
        cloud.publish(PUBLIC, NEW, SHA, OLD, "b" * 40)
    assert [item.args[0] for item in command.call_args_list] == ["promote", "rollback"]
    assert smoke.call_args == call(PUBLIC, "b" * 40, protected=False)
    assert prior.call_count == 2

    monkeypatch.setattr(cloud, "alias", Mock(side_effect=["candidate", "another"]))
    command.reset_mock()
    smoke.side_effect = [None, ValueError("unhealthy")]
    with pytest.raises(ValueError, match="unhealthy"):
        cloud.publish(PUBLIC, NEW, SHA, OLD, SHA)
    assert [item.args[0] for item in command.call_args_list] == ["promote"]

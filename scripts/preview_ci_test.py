"""Provider-free regression tests for Preview deployment and cleanup scope."""

import os
import unittest
from unittest.mock import patch

from preview_ci import cleanup, lease_matches, preview_origin


class PreviewOriginTest(unittest.TestCase):
    def test_selects_one_exact_preview_from_provider_metadata(self) -> None:
        commit = "1" * 40
        lease = "voteax-r42-pr5-77-1"
        selected = {
            "projectId": "prj_123",
            "target": "preview",
            "url": "expected.vercel.app",
            "meta": {
                "voteaxRepo": "owner/voteax",
                "voteaxLease": lease,
                "gitCommitSha": commit,
            },
        }
        other = {**selected, "projectId": "prj_other", "url": "other.vercel.app"}
        production = {**selected, "target": "production"}
        with patch(
            "preview_ci.api",
            return_value={"deployments": [other, production, selected]},
        ) as request:
            result = preview_origin(
                "prj_123", "preview-team", "owner/voteax", lease, commit
            )
        self.assertEqual(result, "https://expected.vercel.app")
        self.assertIn("meta-voteaxLease=" + lease, request.call_args.args[1])
        with (
            patch("preview_ci.api", return_value={"deployments": [selected, selected]}),
            self.assertRaisesRegex(RuntimeError, "exactly one"),
        ):
            preview_origin("prj_123", "preview-team", "owner/voteax", lease, commit)


class CleanupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = {
            "GITHUB_REPOSITORY": "owner/voteax",
            "GITHUB_REPOSITORY_ID": "42",
            "PREVIEW_VERCEL_PROJECT_ID": "prj_123",
            "PREVIEW_VERCEL_SCOPE": "preview-team",
            "PREVIEW_NEON_PROJECT_ID": "preview-project-123",
            "PREVIEW_NEON_PARENT_BRANCH_ID": "br-empty-template",
        }

    def test_exact_repository_and_pr(self) -> None:
        with patch.dict(os.environ, self.env):
            self.assertTrue(lease_matches("voteax-r42-pr5-77-1", "5"))
            self.assertFalse(lease_matches("voteax-r42-pr50-77-1", "5"))
            self.assertFalse(lease_matches("voteax-r41-pr5-77-1", "5"))
            self.assertFalse(lease_matches("test-voteax-r42-pr5-77-1", "5"))

    def test_cleanup_keeps_production_and_other_resources(self) -> None:
        wanted = {
            "uid": "dpl_good",
            "projectId": "prj_123",
            "target": None,
            "created": 123,
            "meta": {
                "voteaxRepo": "owner/voteax",
                "voteaxLease": "voteax-r42-pr5-77-1",
            },
        }
        branch = {
            "id": "br-good",
            "parent_id": "br-empty-template",
            "name": "voteax-r42-pr5-77-1",
            "default": False,
            "expires_at": "2025-01-01T00:00:00Z",
        }
        with (
            patch.dict(os.environ, self.env),
            patch(
                "preview_ci.api",
                side_effect=[
                    {
                        "deployments": [
                            wanted,
                            {**wanted, "uid": "dpl_prod", "target": "production"},
                            {**wanted, "uid": "dpl_other", "projectId": "prj_else"},
                        ],
                        "pagination": {"next": None},
                    },
                    {},
                    {
                        "branches": [
                            branch,
                            {**branch, "id": "br-default", "default": True},
                            {**branch, "id": "br-other", "parent_id": "br-production"},
                        ]
                    },
                    {},
                ],
            ) as request,
        ):
            cleanup("5")
        deletions = [
            call.args for call in request.call_args_list if len(call.args) == 3
        ]
        self.assertEqual(
            deletions,
            [
                (
                    "vercel",
                    "/v13/deployments/dpl_good?slug=preview-team",
                    "DELETE",
                ),
                ("neon", "/projects/preview-project-123/branches/br-good", "DELETE"),
            ],
        )

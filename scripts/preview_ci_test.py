"""Provider-free regression tests for Preview cleanup scope."""

import os
import unittest
from unittest.mock import patch

from preview_ci import cleanup, lease_matches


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

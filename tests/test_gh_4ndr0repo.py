import importlib.machinery
import importlib.util
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "gh-4ndr0repo"


def load_module():
    loader = importlib.machinery.SourceFileLoader("gh_4ndr0repo_mod", str(SCRIPT_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestGh4ndr0repo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()

    def test_pr_eligible_check_filters_release_and_bot_checks(self):
        self.assertFalse(self.mod.is_pr_eligible_check("Publish GitHub Release"))
        self.assertFalse(self.mod.is_pr_eligible_check("Dependabot"))
        self.assertFalse(self.mod.is_pr_eligible_check("Build (x86_64-unknown-linux-gnu)"))
        self.assertFalse(self.mod.is_pr_eligible_check("Build (aarch64-apple-darwin)"))
        self.assertFalse(self.mod.is_pr_eligible_check("Metrics"))
        self.assertFalse(self.mod.is_pr_eligible_check("pages build and deployment"))
        self.assertTrue(self.mod.is_pr_eligible_check("Lane A (ubuntu-latest)"))
        self.assertTrue(self.mod.is_pr_eligible_check("Analyze (rust)"))
        self.assertTrue(self.mod.is_pr_eligible_check("Build & Verify"))

    def test_discover_live_checks_excludes_non_pr_checks(self):
        def fake_api(method, path, payload=None, dry_run=False):
            if path.endswith("/commits/main"):
                return True, {"sha": "abc1234"}
            if path.endswith("/check-runs"):
                return True, {
                    "check_runs": [
                        {"name": "Publish GitHub Release", "conclusion": "success"},
                        {"name": "Dependabot", "conclusion": "success"},
                        {"name": "Build (x86_64-unknown-linux-gnu)", "conclusion": "success"},
                        {"name": "Lane A (ubuntu-latest)", "conclusion": "success"},
                        {"name": "Analyze (rust)", "conclusion": "success"},
                        {"name": "Analyze (actions)", "conclusion": "failure"},
                    ]
                }
            return False, "unexpected"

        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api):
            checks = self.mod.discover_live_checks("4ndr0666/repoforge", "main")
        self.assertEqual(checks, ["Lane A (ubuntu-latest)", "Analyze (rust)"])

    def test_audit_prints_constant_security_labels(self):
        def fake_api(method, path, payload=None, dry_run=False):
            if path == "/repos/4ndr0666/demo":
                return True, {
                    "license": {"spdx_id": "Apache-2.0"},
                    "description": "demo",
                    "homepage": "https://example.com",
                    "topics": ["rust"],
                    "default_branch": "main",
                    "security_and_analysis": {
                        "secret_scanning": {"status": "enabled"},
                        "secret_scanning_push_protection": {"status": "disabled"},
                    },
                }
            return False, "skip"

        args = mock.Mock(repo="4ndr0666/demo")
        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            rc = self.mod.cmd_audit(args)
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("Secret Scan    : enabled | Push Protection: disabled/unknown", out)


if __name__ == "__main__":
    unittest.main()

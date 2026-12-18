import importlib.machinery
import importlib.util
import io
import subprocess
import tempfile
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
        self.assertFalse(self.mod.is_pr_eligible_check(".github/dependabot.yml"))
        self.assertFalse(self.mod.is_pr_eligible_check("Dependabot Updates"))
        self.assertFalse(self.mod.is_pr_eligible_check("Build (x86_64-unknown-linux-gnu)"))
        self.assertFalse(self.mod.is_pr_eligible_check("Build (aarch64-apple-darwin)"))
        self.assertFalse(self.mod.is_pr_eligible_check("Metrics"))
        self.assertFalse(self.mod.is_pr_eligible_check("pages build and deployment"))
        self.assertTrue(self.mod.is_pr_eligible_check("Lane A (ubuntu-latest)"))
        self.assertTrue(self.mod.is_pr_eligible_check("Analyze (rust)"))
        self.assertTrue(self.mod.is_pr_eligible_check("Analyze (actions)"))
        self.assertTrue(self.mod.is_pr_eligible_check("CodeQL (python)"))
        self.assertTrue(self.mod.is_pr_eligible_check("Build & Verify"))

    def test_discover_live_checks_single_call_and_filters_non_pr_checks(self):
        calls = []

        def fake_api(method, path, payload=None, dry_run=False):
            calls.append((method, path))
            if path == "/repos/4ndr0666/repoforge/commits/main/check-runs?per_page=100":
                return True, {
                    "check_runs": [
                        {"name": "Publish GitHub Release", "status": "completed", "conclusion": "success"},
                        {"name": "Dependabot", "status": "completed", "conclusion": "success"},
                        {"name": ".github/dependabot.yml", "status": "completed", "conclusion": "success"},
                        {"name": "Build (x86_64-unknown-linux-gnu)", "status": "completed", "conclusion": "success"},
                        {"name": "Lane A (ubuntu-latest)", "status": "completed", "conclusion": "success"},
                        {"name": "Analyze (rust)", "status": "completed", "conclusion": "success"},
                        {"name": "Analyze (actions)", "status": "completed", "conclusion": "failure"},
                        {"name": "Analyze (python)", "status": "in_progress", "conclusion": None},
                    ]
                }
            return False, f"unexpected: {path}"

        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            checks = self.mod.discover_live_checks("4ndr0666/repoforge", "main")
        self.assertEqual(checks, ["Lane A (ubuntu-latest)", "Analyze (rust)"])
        self.assertEqual(len(calls), 1)
        self.assertIn("Analyze (python)", buf.getvalue())

    def test_render_templates_includes_code_of_conduct(self):
        templates = self.mod.render_templates("4ndr0666/demo", "py", 2026)
        self.assertIn("CODE_OF_CONDUCT.md", templates)
        coc = templates["CODE_OF_CONDUCT.md"]
        self.assertIn("Contributor Covenant Code of Conduct", coc)
        self.assertIn("https://github.com/4ndr0666/demo/security/advisories/new", coc)

    def test_scaffold_idempotency_and_dir_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            args = mock.Mock(dir=str(root), repo="4ndr0666/demo", lang="sh", force=False, dry_run=False)
            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                rc1 = self.mod.cmd_scaffold(args)
            self.assertEqual(rc1, 0)
            self.assertTrue((root / "CODE_OF_CONDUCT.md").exists())
            self.assertIn("WROTE", buf1.getvalue())

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = self.mod.cmd_scaffold(args)
            self.assertEqual(rc2, 0)
            self.assertNotIn("WROTE", buf2.getvalue())
            self.assertIn("SKIP (exists)", buf2.getvalue())

    def test_audit_prints_constant_security_labels_and_explicit_failures(self):
        calls = []

        def fake_api(method, path, payload=None, dry_run=False):
            calls.append(path)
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
            if path == "/repos/4ndr0666/demo/community/profile":
                return True, {
                    "health_percentage": 85,
                    "files": {
                        "code_of_conduct": None,
                        "contributing": {"url": "x"},
                        "license": {"url": "x"},
                        "readme": {"url": "x"},
                    },
                }
            if path == "/repos/4ndr0666/demo/commits/main/check-runs?per_page=100":
                return True, {
                    "check_runs": [
                        {"name": "Build & Verify", "status": "completed", "conclusion": "success", "head_sha": "abcdef123456"}
                    ]
                }
            return False, "HTTP 403: API rate limit exceeded"

        args = mock.Mock(repo="4ndr0666/demo")
        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            rc = self.mod.cmd_audit(args)
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("Secret Scan    : enabled | Push Protection: disabled/unknown", out)
        self.assertIn("85%", out)
        self.assertIn("code_of_conduct", out)
        self.assertIn("RATE-LIMITED", out)
        # 6 API calls total (no redundant /commits/{branch} call)
        self.assertEqual(len(calls), 6)

    def test_harden_fails_closed_when_repo_fetch_fails(self):
        def fake_api(method, path, payload=None, dry_run=False):
            return False, "HTTP 401: Bad credentials"

        args = mock.Mock(
            repo="4ndr0666/demo",
            lang="py",
            desc=None,
            homepage=None,
            topics=None,
            checks=None,
            ruleset_name="main-protection",
            no_signed_commits=False,
            dry_run=False,
        )
        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            rc = self.mod.cmd_harden(args)
        self.assertEqual(rc, 1)
        self.assertIn("AUTH ERROR", buf.getvalue())

    def test_harden_skips_ruleset_post_when_rulesets_get_fails(self):
        methods_seen = []

        def fake_api(method, path, payload=None, dry_run=False):
            methods_seen.append((method, path))
            if method == "GET" and path == "/repos/4ndr0666/demo":
                return True, {"default_branch": "main", "has_wiki": False, "has_projects": False}
            if method == "GET" and path == "/repos/4ndr0666/demo/rulesets":
                return False, "HTTP 502: Bad Gateway"
            return True, {}

        args = mock.Mock(
            repo="4ndr0666/demo",
            lang="py",
            desc=None,
            homepage=None,
            topics=None,
            checks="Build & Verify",
            ruleset_name="main-protection",
            no_signed_commits=False,
            dry_run=False,
        )
        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            rc = self.mod.cmd_harden(args)
        self.assertEqual(rc, 1)
        self.assertNotIn(("POST", "/repos/4ndr0666/demo/rulesets"), methods_seen)

    def test_gh_api_handles_timeout_cleanly(self):
        with mock.patch.object(
            self.mod, "run", side_effect=subprocess.TimeoutExpired(cmd=["gh", "api"], timeout=30)
        ):
            ok, msg = self.mod.gh_api("GET", "/repos/4ndr0666/demo")
        self.assertFalse(ok)
        self.assertIn("timed out", msg)



    def test_harden_skips_ruleset_when_all_live_checks_pending(self):
        methods_seen = []

        def fake_api(method, path, payload=None, dry_run=False):
            methods_seen.append((method, path))
            if method == "GET" and path == "/repos/4ndr0666/scr":
                return True, {"default_branch": "main", "has_wiki": False, "has_projects": False}
            if method == "GET" and path == "/repos/4ndr0666/scr/commits/main/check-runs?per_page=100":
                return True, {
                    "check_runs": [
                        {"name": "Shellcheck", "status": "in_progress", "conclusion": None},
                        {"name": "Analyze (python)", "status": "queued", "conclusion": None},
                    ]
                }
            if method == "GET" and path == "/repos/4ndr0666/scr/rulesets":
                return True, [{"id": 29873039, "name": "main-protection", "target": "branch"}]
            return True, {}

        args = mock.Mock(
            repo="4ndr0666/scr",
            lang="sh",
            desc=None,
            homepage=None,
            topics=None,
            checks=None,
            ruleset_name="main-protection",
            no_signed_commits=False,
            dry_run=False,
        )
        buf = io.StringIO()
        with mock.patch.object(self.mod, "gh_api", side_effect=fake_api), redirect_stdout(buf):
            rc = self.mod.cmd_harden(args)
        self.assertEqual(rc, 1)
        out = buf.getvalue()
        self.assertIn("Shellcheck", out)
        self.assertIn("skipping ruleset mutation", out)
        self.assertNotIn(("POST", "/repos/4ndr0666/scr/rulesets"), methods_seen)
        self.assertNotIn(("PUT", "/repos/4ndr0666/scr/rulesets/29873039"), methods_seen)
        self.assertNotIn("Build & Verify", out)


if __name__ == "__main__":
    unittest.main()

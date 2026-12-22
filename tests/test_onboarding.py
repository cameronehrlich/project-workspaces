import json
import os
from contextlib import chdir
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import Workspace

from project_workspaces import manifest, workspace


class PromptTests(Workspace):
    def terminal(self, *answers):
        self.enterContext(
            patch("project_workspaces.onboarding.can_prompt", return_value=True)
        )
        self.enterContext(patch("project_workspaces.cli.can_prompt", return_value=True))
        self.enterContext(patch("builtins.input", side_effect=answers))

    def test_offer_default_root(self):
        del os.environ["PROJECT_SHARED_ROOT"]
        default = manifest.default_root()
        default.parent.mkdir(parents=True)
        self.terminal("invalid name", "demo", "yes", "")
        self.assertIn("project setup demo", self.invoke("init"))
        self.assertEqual((self.local / "shared").resolve(), default / "demo")

    def test_no_provider_or_missing_override(self):
        self.terminal("yes")
        self.root.rmdir()
        self.invoke("init", "demo", status=1)
        self.assertFalse(self.root.exists())
        del os.environ["PROJECT_SHARED_ROOT"]
        self.invoke("init", "demo", status=1)
        self.assertFalse(manifest.default_root().exists())

    def test_cancel_leaves_no_root(self):
        del os.environ["PROJECT_SHARED_ROOT"]
        default = manifest.default_root()
        default.parent.mkdir(parents=True)
        self.terminal("n", "y", EOFError, "y", KeyboardInterrupt)
        for _ in range(3):
            self.invoke("init", "demo", status=1)
            self.assertFalse(default.exists())
            self.assertFalse(self.local.exists())

    def test_scripted_modes_never_prompt(self):
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", side_effect=AssertionError("unexpected prompt")),
        ):
            self.invoke("init", "--json", status=2)
            self.invoke("init", "demo", "--dry-run")
            self.invoke("init", "demo", "--no-input")
            self.invoke("init", "next", "--json")

    def test_dry_runs_and_invalid_names(self):
        with patch("subprocess.run", side_effect=AssertionError("unexpected git call")):
            data = self.invoke(
                "init",
                "demo",
                "--repo",
                "example/app",
                "--https",
                "--dry-run",
                "--json",
            )
            self.assertEqual(data["actions"][-1]["transport"], "https")
            self.assertEqual(data["findings"][0]["code"], "unverified_remote")
            for bad in (
                "x/output",
                "user/.hidden",
                "https://bad:secret@host/share",
                "other/App",
                "../../path",
                "bad/x.git",
            ):
                r = self.invoke(
                    "init",
                    "demo",
                    "--repo",
                    "example/app",
                    "--repo",
                    bad,
                    "--json",
                    status=1,
                )
                self.assertNotIn("secret", json.dumps(r))
            self.assertFalse(self.shared.exists())
            self.assertFalse(self.local.exists())


class AddTests(GitWorkspace):
    def setUp(self):
        super().setUp()
        self.file = self.shared / "project.json"

    def add(self, *args, status=0):
        return self.invoke(
            "add", "demo", "example/sample", *args, "--json", status=status
        )

    def test_init_reprompts_and_clones(self):
        with (
            patch("project_workspaces.onboarding.can_prompt", return_value=True),
            patch(
                "builtins.input",
                side_effect=["oops", "example/sample", "other/Sample", ""],
            ),
        ):
            out = self.invoke("init", "demo")
        self.assertIn("owner/repository", out)
        self.assertEqual(
            json.loads(self.file.read_text())["repositories"],
            {"sample": "example/sample"},
        )
        self.assertTrue((self.local / "sample/.git").is_dir())
        self.assertEqual(self.setup()["actions"], [])

    def test_add_from_child_and_repeat_with_edits(self):
        self.invoke("init", "demo", "--json")
        before = self.file.read_bytes()
        preview = self.add("--as", "app", "--branch", "dev", "--dry-run")
        self.assertEqual(before, self.file.read_bytes())
        self.assertFalse(self.app.exists())
        with chdir(self.local):
            added = self.invoke(
                "add", "example/sample", "--as", "app", "--branch", "dev", "--json"
            )
        self.assert_plan_applied(preview, added)
        self.assertEqual(git(self.app, "branch", "--show-current"), "dev")
        stamp = self.file.stat().st_mtime_ns
        (self.app / "private").write_text("keep")
        with chdir(self.app):
            repeated = self.invoke(
                "add", "example/sample", "--as", "app", "--branch", "dev", "--json"
            )
        self.assertEqual(repeated["actions"], [])
        self.assertEqual(stamp, self.file.stat().st_mtime_ns)
        self.assertEqual((self.app / "private").read_text(), "keep")

    def test_optional_and_conflicts(self):
        self.invoke("init", "demo", "--repo", "example/sample", "--json")
        self.add("--as", "app", "--optional")
        old = self.file.read_bytes()
        self.assertFalse(self.app.exists())
        for key in ("App", "app", "../app", "output", "shared", "AGENTS.md"):
            self.add("--as", key, status=1)
        self.invoke("add", "demo", "other/sample", "--json", status=1)
        self.assertEqual(old, self.file.read_bytes())
        self.assertEqual(self.setup()["actions"][0]["status"], "skipped")
        self.setup("--repo", "app")
        self.assertTrue((self.app / ".git").is_dir())

    def test_no_manifest_update_on_clone_failure_or_conflict(self):
        self.invoke("init", "demo", "--json")
        old = self.file.read_bytes()
        self.invoke("add", "demo", "example/missing", "--json", status=1)
        self.assertEqual(old, self.file.read_bytes())
        self.app.symlink_to(self.source)
        self.add("--as", "app", status=1)
        self.assertEqual(old, self.file.read_bytes())
        self.assertTrue(self.app.is_symlink())

    def test_preserve_existing_checkout_and_reject_wrong_origin(self):
        self.invoke("init", "demo", "--json")
        git(self.local, "clone", "git@github.com:example/sample.git", "app")
        (self.app / "notes").write_text("local changes")
        before = self.file.read_bytes()
        self.invoke("add", "demo", "other/repo", "--as", "app", "--json", status=1)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(
            [a["kind"] for a in self.add("--as", "app")["actions"]], ["update"]
        )
        self.assertEqual((self.app / "notes").read_text(), "local changes")

    def test_changed_during_clone(self):
        self.invoke("init", "demo", "--json")
        original = workspace.git.clone

        def edit(*args):
            original(*args)
            self.file.write_text("concurrent edit")

        with patch.object(workspace.git, "clone", side_effect=edit):
            r = self.add(status=1)
        self.assertEqual(r["projects"][0]["status"], "partial")
        self.assertEqual(self.file.read_text(), "concurrent edit")
        self.assertTrue((self.local / "sample/.git").exists())

    def test_https_new_workspace_and_second_mac(self):
        git(self.source, "config", "uploadpack.allowFilter", "true")
        with patch.dict(
            os.environ, {"GIT_CONFIG_VALUE_0": "https://github.com/example/"}
        ):
            self.invoke("init", "demo", "--repo", "example/sample", "--https", "--json")
            self.add("--branch", "dev", "--as", "alt", "--https")
            second = self.home / "second"
            second.mkdir()
            with patch.dict(os.environ, HOME=str(second)):
                self.setup("--https")
                self.assertEqual(
                    git(second / "demo/alt", "branch", "--show-current"), "dev"
                )
                for parent in (self.local, second / "demo"):
                    for key in ("sample", "alt"):
                        self.assertEqual(
                            git(
                                parent / key,
                                "config",
                                "remote.origin.partialclonefilter",
                            ),
                            "blob:none",
                        )
                self.assertEqual(self.setup("--https")["actions"], [])
                self.invoke("doctor", "demo", "--json")

    def test_invalid_or_changed_links_do_not_update(self):
        self.invoke("init", "demo", "--json")
        original = self.file.read_bytes()
        link = self.local / "shared"
        link.unlink()
        link.symlink_to(self.home)
        self.add("--optional", status=1)
        self.assertEqual(self.file.read_bytes(), original)

    def test_failed_replace_preserves_old_file(self):
        self.invoke("init", "demo", "--json")
        original = self.file.read_bytes()
        with patch("os.replace", side_effect=OSError):
            self.add("--optional", status=1)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(
            {p.name for p in self.shared.iterdir()}, {"AGENTS.md", "project.json"}
        )

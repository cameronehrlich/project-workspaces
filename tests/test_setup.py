import json
import os
from unittest.mock import patch

from git_fixture import GitWorkspace, git

from project_workspaces.workspace import Workspace


class SetupTests(GitWorkspace):
    def test_partial_clone_fetches_current_files_and_keeps_history_offline(self):
        git(self.source, "config", "uploadpack.allowFilter", "true")
        old = git(self.source, "rev-parse", "HEAD:AGENTS.md")
        (self.source / "AGENTS.md").write_text("Current guide")
        git(
            self.source,
            "-c",
            "user.name=Example",
            "-c",
            "user.email=example@example.org",
            "commit",
            "-am",
            "Replace guide",
        )
        os.environ["GIT_NO_LAZY_FETCH"] = "1"
        self.define({"app": "example/sample"})
        self.setup()
        self.assertEqual((self.app / "AGENTS.md").read_text(), "Current guide")
        self.assertEqual(git(self.app, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(
            git(self.app, "config", "remote.origin.partialclonefilter"), "blob:none"
        )
        self.source.rename(self.home / "disconnected.git")
        self.setup()
        self.invoke("doctor", "demo", "--json")
        missing = git(self.app, "rev-list", "--objects", "--missing=print", "HEAD")
        self.assertIn("?" + old, missing.splitlines())

    def test_findings_point_to_the_right_file(self):
        self.define()
        result = self.setup("--repo", "unknown", status=1)
        self.assertEqual(result["findings"][0]["path"], "shared/project.json")
        (self.shared / "AGENTS.md").write_text(" ")
        result = self.setup(status=1)
        self.assertEqual(result["findings"][0]["path"], "shared/AGENTS.md")

    def test_missing_branch_does_not_strand_an_empty_checkout(self):
        self.define({"app": {"repo": "example/sample", "branch": "absent"}})
        self.setup(status=1)
        self.assertFalse(self.app.exists())
        self.define({"app": {"repo": "example/sample", "branch": "dev"}})
        self.setup()
        self.assertEqual(git(self.app, "branch", "--show-current"), "dev")

    def test_setup_detects_shared_folder_replacement(self):
        self.define()
        original = Workspace.apply

        def replace(plan, action):
            if action["kind"] == "link" and action["path"] == "demo/shared":
                self.shared.rename(self.root / "preserved")
                self.shared.symlink_to(self.home)
            original(plan, action)

        with patch.object(Workspace, "apply", replace):
            result = self.setup(status=1)
        self.assertEqual(result["projects"][0]["status"], "partial")
        self.assertFalse((self.local / "shared").is_symlink())

    def test_changed_manifest_stops_clone(self):
        self.define({"app": "example/sample"})
        original = Workspace.apply

        def replace(plan, action):
            if action["kind"] == "clone":
                self.define({"app": "example/another"})
            original(plan, action)

        with patch.object(Workspace, "apply", replace):
            result = self.setup(status=1)
        self.assertEqual(result["findings"][0]["code"], "changed_definition")
        self.assertFalse(self.app.exists())

    def test_git_parent_above_home(self):
        self.define()
        fake_home = self.home / "outer" / "home"
        fake_home.mkdir(parents=True)
        git(fake_home.parent, "init", "-b", "main")
        with patch.dict(os.environ, HOME=str(fake_home)):
            result = self.setup(status=1)
        self.assertEqual(result["findings"][0]["code"], "git_parent")
        self.assertFalse((fake_home / "demo").exists())

    def test_preflight_never_contacts_remote_for_existing_checkout(self):
        self.define({"app": "example/sample"})
        self.setup()
        self.source.rename(self.home / "offline")
        self.define({"app": {"repo": "example/sample", "branch": "unavailable"}})
        self.assertEqual(self.setup("--dry-run")["actions"], [])
        self.assertEqual(self.setup()["actions"], [])
        self.assertEqual(git(self.app, "branch", "--show-current"), "main")

    def test_linked_worktree_is_preserved(self):
        self.define({"app": "example/sample"})
        self.setup()
        linked = self.local / "linked"
        git(self.app, "worktree", "add", "-b", "other", str(linked))
        self.define({"app": "example/sample", "linked": "example/sample"})
        (linked / "AGENTS.md").write_text("local edits")
        self.assertEqual(self.setup()["actions"], [])
        self.assertTrue((linked / ".git").is_file())
        self.assertEqual((linked / "AGENTS.md").read_text(), "local edits")
        data = self.invoke("doctor", "demo", "--json")
        self.assertEqual(
            [(f["code"], f["path"]) for f in data["findings"]],
            [("local_edits", "linked")],
        )

    def test_preflight_catches_existing_case_conflicts(self):
        self.define({"app": "example/sample"})
        self.local.mkdir()
        (self.local / "App").mkdir()
        for args in (("--dry-run",), ()):
            result = self.setup(*args, status=1)
            self.assertEqual(result["findings"][0]["code"], "name_collision")
        self.assertFalse((self.local / "output").exists())

    def test_remote_branch_suffix_is_not_a_match(self):
        git(self.source, "branch", "other/refs/heads/absent")
        self.define({"app": {"repo": "example/sample", "branch": "absent"}})
        self.assertEqual(
            self.setup(status=1)["findings"][0]["code"], "branch_unavailable"
        )
        self.assertFalse(self.app.exists())

    def test_provision_and_repeat(self):
        self.define(
            {
                "app": "example/sample",
                "server": {"repo": "example/sample", "branch": "dev"},
                "site": {"repo": "example/sample", "optional": True},
                "other": {"repo": "example/sample", "optional": True},
            }
        )
        with patch("subprocess.run", side_effect=AssertionError("unexpected Git call")):
            preview = self.setup("--dry-run")
        self.assertFalse(self.local.exists())
        self.assertEqual(preview["findings"][0]["code"], "unverified_remote")
        self.assertEqual(
            [a["branch"] for a in preview["actions"] if a["kind"] == "clone"],
            [None, "dev", None, None],
        )
        result = self.setup()
        self.assert_plan_applied(preview, result)
        self.assertEqual(git(self.local / "server", "branch", "--show-current"), "dev")
        self.assertEqual(git(self.app, "branch", "--show-current"), "main")
        self.assertFalse((self.local / "site").exists())
        self.assertEqual(
            len(
                self.setup("--repo", "site", "--repo", "site", "--repo", "other")[
                    "actions"
                ]
            ),
            2,
        )
        git(self.app, "switch", "-c", "feature")
        (self.app / "AGENTS.md").write_text("edits")
        (self.local / "private").mkdir()
        self.assertEqual(self.setup()["actions"], [])
        self.assertEqual(git(self.app, "branch", "--show-current"), "feature")
        self.assertEqual((self.app / "AGENTS.md").read_text(), "edits")
        self.define()
        self.assertEqual(self.setup()["actions"], [])
        self.assertTrue(self.app.is_dir())

    def test_partial_and_retry(self):
        self.define(
            {
                "app": "example/sample",
                "missing": "example/private",
                "other": "example/sample",
            }
        )
        result = self.setup(status=1)
        self.assertEqual(
            [a["status"] for a in result["actions"][-3:]], ["done", "failed", "blocked"]
        )
        self.assertEqual(result["projects"][0]["status"], "partial")
        self.assertNotIn(str(self.home / ".gitconfig"), json.dumps(result))
        self.assertNotIn("fatal:", json.dumps(result))
        self.assertTrue(self.app.is_dir())
        partial = self.local / "missing" / "unique"
        partial.write_text("save")
        self.setup(status=1)
        self.assertEqual(partial.read_text(), "save")

    def test_missing_branch_or_tag(self):
        self.define({"app": {"repo": "example/sample", "branch": "tag-only"}})
        self.assertEqual(
            self.setup(status=1)["findings"][0]["code"], "branch_unavailable"
        )
        self.assertFalse((self.app / ".git").exists())

    def test_refuse_unknown_or_conflict(self):
        self.define({"app": "example/sample"})
        self.setup("--repo", "unknown", status=1)
        self.assertFalse(self.local.exists())
        self.local.mkdir()
        self.app.symlink_to("nowhere")
        self.setup(status=1)
        self.assertFalse((self.local / "output").exists())
        self.assertTrue(self.app.is_symlink())

    def test_wrong_origin(self):
        self.define({"app": "example/sample"})
        self.setup()
        git(
            self.app, "remote", "set-url", "origin", "https://github.com/Example/Sample"
        )
        self.assertEqual(self.setup()["actions"], [])
        git(
            self.app,
            "remote",
            "set-url",
            "origin",
            "ssh://git@github.com/example/sample.git",
        )
        self.assertEqual(self.setup()["actions"], [])
        self.define({"new": "example/sample", "app": "example/wrong"})
        result = self.setup(status=1)
        self.assertEqual(result["findings"][0]["code"], "wrong_origin")
        self.assertFalse((self.local / "new").exists())

    def test_missing_guide_and_git_parent(self):
        self.define()
        (self.shared / "AGENTS.md").write_text(" ")
        self.setup(status=1)
        self.assertFalse(self.local.exists())
        self.define()
        self.local.mkdir()
        git(self.local, "init", "-b", "main")
        self.assertEqual(self.setup(status=1)["findings"][0]["code"], "git_parent")
        self.assertFalse((self.local / "output").exists())

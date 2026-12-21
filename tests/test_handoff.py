"""Rehearse two independent homes locally. This does not test cloud delivery."""

import os
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import definition


class HandoffTests(GitWorkspace):
    def test_adopt_existing_parent_after_preserving_its_guide(self):
        self.define({"app": "example/sample"})
        self.local.mkdir()
        git(self.local, "clone", "git@github.com:example/sample.git", "app")
        git(self.app, "switch", "-c", "ongoing")
        (self.app / "AGENTS.md").write_text("uncommitted")
        (self.local / "output").mkdir()
        evidence = self.local / "output" / "draft"
        evidence.write_text("unique")
        legacy = self.local / "AGENTS.md"
        legacy.write_text("original guide")
        entry = self.local / "shared"
        guide = self.shared / "AGENTS.md"

        for args in (("--dry-run",), ()):
            result = self.setup(*args, status=1)
            self.assertEqual(result["findings"][0]["code"], "link_conflict")
            self.assertFalse(entry.is_symlink())
            self.assertEqual(legacy.read_text(), "original guide")
            self.assertEqual(guide.read_text(), "Guide")

        # The operator owns the reviewed guide and its local rollback copy.
        backup = self.home / "saved-guide"
        guide.write_text("adapted guide")
        legacy.rename(backup)
        preview = self.setup("--dry-run")
        self.assertEqual([a["kind"] for a in preview["actions"]], ["link", "link"])
        self.assert_plan_applied(preview, self.setup())
        self.assertTrue(legacy.samefile(guide))
        self.assertEqual(legacy.readlink().as_posix(), "shared/AGENTS.md")
        self.assertEqual(self.setup("--dry-run")["actions"], [])
        result = self.invoke("doctor", "demo", "--json")
        self.assertEqual([f["code"] for f in result["findings"]], ["local_edits"])
        self.assertEqual(git(self.app, "branch", "--show-current"), "ongoing")
        self.assertEqual((self.app / "AGENTS.md").read_text(), "uncommitted")
        self.assertEqual(evidence.read_text(), "unique")

        # Rolling back local links preserves edits received from another Mac.
        guide.write_text("received later")
        self.assertTrue(entry.is_symlink() and entry.samefile(self.shared))
        self.assertTrue(legacy.is_symlink() and legacy.samefile(guide))
        legacy.unlink()
        entry.unlink()
        backup.rename(legacy)
        self.assertEqual(legacy.read_text(), "original guide")
        self.assertEqual(guide.read_text(), "received later")

    def test_two_homes(self):
        first = self.home / "first"
        second = self.home / "second"
        first.mkdir()
        second.mkdir()
        a, b = first / "demo", second / "demo"
        repos = {
            "app": {"repo": "example/sample", "branch": "dev"},
            "web": {"repo": "example/sample", "optional": True},
        }
        with patch.dict(os.environ, HOME=str(first)):
            self.invoke("init", "demo", "--json", "--dry-run")
            self.assertEqual(list(first.iterdir()), [])
            self.invoke("init", "demo", "--json")
            (self.shared / "project.json").write_text(definition(repos))
            self.setup()
            git(a / "app", "switch", "-c", "sample-edit")
            (a / "app/AGENTS.md").write_text("independent edit")
            (a / "output/first").touch()
        with patch.dict(os.environ, HOME=str(second)):
            self.assertEqual(
                self.invoke("list", "--json")["projects"][0]["status"], "available"
            )
            preview = self.setup("--dry-run")
            self.assertEqual(list(second.iterdir()), [])
            result = self.setup()
            self.assert_plan_applied(preview, result)
            self.assertEqual(git(b / "app", "branch", "--show-current"), "dev")
            self.assertEqual((b / "app/AGENTS.md").read_text(), "Sample guide")
            self.assertFalse((b / "output/first").exists())
            self.setup("--repo", "web")
            self.assertFalse((a / "web").exists())
            self.assertTrue((b / "web").is_dir())
            (self.shared / "AGENTS.md").write_text("guide revision")
            self.assertEqual(self.setup()["actions"], [])
            self.invoke("doctor", "demo", "--json")
        with patch.dict(os.environ, HOME=str(first)):
            self.assertEqual(git(a / "app", "branch", "--show-current"), "sample-edit")
            self.assertEqual((a / "app/AGENTS.md").read_text(), "independent edit")
            self.assertEqual((a / "AGENTS.md").read_text(), "guide revision")
            self.assertTrue((a / "AGENTS.md").is_symlink())
            self.assertTrue((b / "AGENTS.md").is_symlink())
            self.assertTrue((a / "shared").samefile(b / "shared"))
            self.assertEqual(
                [item["status"] for item in self.setup()["actions"]], ["skipped"]
            )
            self.assertEqual(
                self.invoke("doctor", "demo", "--json")["projects"][0]["status"],
                "ready",
            )

"""Rehearse two independent homes locally. This does not test cloud delivery."""

import os
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import definition


class HandoffTests(GitWorkspace):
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
            self.assertEqual(
                result["actions"],
                [
                    action | {"status": "done"}
                    if action["status"] == "planned"
                    else action
                    for action in preview["actions"]
                ],
            )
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

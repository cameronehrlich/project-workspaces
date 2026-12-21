import json
from unittest.mock import patch

from git_fixture import GitWorkspace, git


class SetupTests(GitWorkspace):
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
        self.assertEqual(
            result["actions"],
            [
                a | {"status": "done"} if a["status"] == "planned" else a
                for a in preview["actions"]
            ],
        )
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

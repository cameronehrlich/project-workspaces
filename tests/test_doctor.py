import json
from unittest.mock import patch

from git_fixture import GitWorkspace, git


class DoctorTests(GitWorkspace):
    def setUp(self):
        super().setUp()
        self.define(
            {
                "app": "example/sample",
                "site": {"repo": "example/sample", "optional": True},
            }
        )

    def doctor(self, status=0):
        result = self.invoke("doctor", "demo", "--json", status=status)
        self.assertEqual(result["actions"], [])
        self.assertEqual(
            result["projects"][0]["status"], "blocked" if status else "ready"
        )
        return result["findings"]

    def test_offline_no_index_update(self):
        self.setup()
        self.source.rename(self.home / "remote-unavailable")
        (self.shared / "archive").symlink_to("archive")
        git(self.app, "switch", "-c", "feature")
        self.assertEqual([f["code"] for f in self.doctor()], ["optional_missing"])
        (self.app / "output").mkdir()
        (self.app / "AGENTS.md").write_text("unpublished")
        index = self.app / ".git/index"
        before = (index.stat().st_mtime_ns, index.read_bytes())
        findings = self.doctor()
        self.assertIn(
            ("warning", "local_edits", "app"),
            [(f["severity"], f["code"], f["path"]) for f in findings],
        )
        self.assertNotIn("unpublished", json.dumps(findings))
        self.assertEqual(before, (index.stat().st_mtime_ns, index.read_bytes()))
        self.assertIn("local_edits", self.invoke("doctor", "demo"))

    def test_invalid_links_output_and_missing(self):
        self.local.mkdir()
        (self.local / "shared").symlink_to(self.home)
        (self.local / "output").symlink_to(self.home)
        findings = self.doctor(1)
        self.assertEqual(
            {f["path"] for f in findings if f["severity"] == "error"},
            {"shared", "AGENTS.md", "output", "app"},
        )
        self.assertFalse((self.local / "AGENTS.md").exists())
        self.assertFalse(self.app.exists())

    def test_incomplete_definition(self):
        (self.shared / "project.json").write_text("{")
        (self.shared / "AGENTS.md").write_text(" ")
        with patch(
            "subprocess.run", side_effect=AssertionError("unexpected Git operation")
        ):
            findings = self.doctor(1)
        self.assertTrue(
            {"empty_guide", "invalid_manifest", "wrong_directory"}
            <= {f["code"] for f in findings}
        )
        self.assertFalse(self.local.exists())

    def test_wrong_origin(self):
        self.setup()
        git(self.app, "remote", "set-url", "origin", "https://example.invalid/secret")
        findings = self.doctor(1)
        self.assertIn("wrong_origin", [f["code"] for f in findings])
        self.assertNotIn("secret", json.dumps(findings))

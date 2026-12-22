import io
import json
import os
from unittest.mock import patch

from git_fixture import GitWorkspace, git


class ReviewTests(GitWorkspace):
    def save(self, data):
        path = self.home / "capture.json"
        path.write_text(json.dumps(data))
        return str(path)

    def test_legacy_audit_preserves_output_and_skips_links(self):
        self.local.mkdir()
        self.root.rmdir()
        (self.local / "AGENTS.md").write_text("original")
        (self.local / "output").mkdir()
        (self.local / "output" / "note.md").write_text("private text")
        (self.local / "alias").symlink_to(self.source)
        (self.local / "nested").mkdir()
        path = self.local / "nested" / "app"
        git(self.local, "clone", "git@github.com:example/sample.git", str(path))
        (path / "new").touch()
        git(
            path,
            "-c",
            "user.name=Tester",
            "-c",
            "user.email=test@example.org",
            "stash",
            "push",
            "-u",
        )
        (path / "AGENTS.md").write_text("draft")
        before = (path / ".git/index").read_bytes()
        result = self.invoke("audit", "demo", "--json")
        self.assertEqual(result["actions"], [])
        item = result["projects"][0]
        self.assertEqual(item["entries"]["alias"], "link")
        self.assertEqual(item["output_candidates"], ["note.md"])
        self.assertEqual(
            item["repositories"],
            {
                "nested/app": {
                    "dirty": True,
                    "local_commits": 0,
                    "worktrees": 1,
                    "stashes": 1,
                }
            },
        )
        self.assertTrue(
            {
                "review_output",
                "existing_path",
                "root_unavailable",
                "review_git",
                "nonstandard_checkout",
            }
            <= {f["code"] for f in result["findings"]}
        )
        self.assertNotIn("private text", json.dumps(result))
        self.assertFalse(self.root.exists())
        self.assertEqual(before, (path / ".git/index").read_bytes())

    def test_parent_checkout_and_cached_history(self):
        self.source.rename(self.local)
        result = self.invoke("audit", "demo", "--json")
        repo = result["projects"][0]["repositories"]["."]
        self.assertEqual(repo["local_commits"], 1)
        self.assertFalse(repo["dirty"])

    def test_invalid_parent_and_overlap(self):
        self.local.symlink_to(self.source)
        for name in ("demo", "../demo", "cloud"):
            with self.subTest(name=name):
                item = self.invoke("audit", name, "--json", status=1)["projects"][0]
                self.assertEqual(item["status"], "blocked")
                self.assertFalse(item.get("repositories"))

    def install(self):
        self.define(
            {
                "app": "example/sample",
                "optional": {"repo": "example/sample", "optional": True},
            }
        )
        self.setup()
        (self.shared / "docs").mkdir()
        (self.shared / "docs/a.md").write_text("private note")
        return self.invoke("verify", "demo", "--file", "docs/a.md", "--json")

    def compare(self, peer, status=0):
        with patch("sys.stdin", io.StringIO(json.dumps(peer))):
            return self.invoke(
                "verify",
                "demo",
                "--file",
                "docs/a.md",
                "--against",
                "-",
                "--json",
                status=status,
            )

    def test_handoff_between_homes_with_optional_and_unpublished_edits(self):
        self.install()
        (self.app / "AGENTS.md").write_text("uncommitted")
        peer = self.invoke("verify", "demo", "--file", "docs/a.md", "--json")
        self.assertNotIn("private note", json.dumps(peer))
        second = self.home / "other"
        second.mkdir()
        with patch.dict(os.environ, HOME=str(second)):
            self.setup("--repo", "optional")
            result = self.compare(peer)
            self.assertEqual(result["projects"][0]["status"], "matched")
            self.assertEqual(
                {f["code"] for f in result["findings"]},
                {"optional_skipped", "reference_edits"},
            )
            git(
                second / "demo/app",
                "-c",
                "user.name=Tester",
                "-c",
                "user.email=test@example.org",
                "commit",
                "--allow-empty",
                "-m",
                "new",
            )
            (self.shared / "docs/a.md").write_text("private edit")
            result = self.compare(peer, 1)
            self.assertEqual(result["projects"][0]["status"], "blocked")
            self.assertTrue(
                {"file_mismatch", "revision_mismatch"}
                <= {f["code"] for f in result["findings"]}
            )

    def test_invalid_and_incomplete_receipts(self):
        original = self.install()
        item = original["projects"][0]
        for bad in [
            None,
            {},
            original | {"schema_version": True},
            original | {"command": "report"},
            original | {"projects": [item | {"slug": "wrong"}]},
            original | {"projects": [item | {"status": "blocked"}]},
            original
            | {"projects": [item | {"revisions": {"app": None, "optional": None}}]},
            original | {"projects": [item | {"files": {}}]},
        ]:
            with self.subTest(bad=bad):
                self.compare(bad, 1)
        result = self.invoke(
            "verify", "demo", "--against", self.save(original), "--json", status=1
        )
        self.assertIn("selection_mismatch", {f["code"] for f in result["findings"]})

    def test_verification_never_follows_links_or_opens_special_files(self):
        self.install()
        (self.shared / "docs/link").symlink_to(self.app / "AGENTS.md")
        (self.shared / "docs/dir").symlink_to(self.app)
        os.mkfifo(self.shared / "docs/pipe")
        for name in (
            "docs/link",
            "docs/dir/AGENTS.md",
            "docs/pipe",
            "docs/a.md/b",
            "docs",
            "docs/../AGENTS.md",
            "/docs/a.md",
            "archive/a",
            "docs/.private",
            "docs/missing",
        ):
            with self.subTest(name=name):
                result = self.invoke(
                    "verify", "demo", "--file", name, "--json", status=1
                )
                self.assertEqual(result["projects"][0]["status"], "blocked")
        with patch("project_workspaces.verify.dataless", return_value=True):
            self.invoke("verify", "demo", "--json", status=1)

    def test_report_observations_separate_from_notes(self):
        self.local.mkdir()
        (self.local / "AGENTS.md").write_text("old")
        before = self.save(self.invoke("audit", "demo", "--json"))
        (self.local / "AGENTS.md").rename(self.home / "saved")
        peer = self.install()
        with patch("sys.stdin", io.StringIO(json.dumps(peer))):
            result = self.invoke(
                "report",
                "demo",
                "--before",
                before,
                "--file",
                "docs/a.md",
                "--against",
                "-",
                "--moved",
                "AGENTS.md",
                "shared/AGENTS.md",
                "--retained",
                "output",
                "--exception",
                "deferred",
                "--rollback",
                "restore original",
                "--json",
            )
        item = result["projects"][0]
        self.assertEqual(item["changes"]["changed_kind"], ["AGENTS.md"])
        self.assertIn("shared", item["changes"]["added"])
        self.assertEqual(item["notes"]["rollback"], ["restore original"])
        self.assertEqual(item["status"], "matched")
        self.assertEqual(result["actions"], [])
        text = self.invoke("report", "demo", "--before", before)
        self.assertIn("delivery_unverified", text)
        self.assertIn("rollback (not recorded)", text)
        self.assertNotIn("private note", text)

    def test_pre_manifest_folder_with_legacy_name_and_unborn_head(self):
        legacy = self.home / "Legacy App"
        legacy.mkdir()
        git(legacy, "init", "-b", "main")
        (legacy / "output").touch()
        result = self.invoke("audit", "Legacy App", "--json")
        self.assertEqual(result["projects"][0]["repositories"]["."]["local_commits"], 0)
        self.assertIn("existing_path", {f["code"] for f in result["findings"]})

    def test_rejects_duplicate_selection_and_bad_json(self):
        self.install()
        self.invoke(
            "verify",
            "demo",
            "--file",
            "docs/a.md",
            "--file",
            "docs/A.md",
            "--json",
            status=1,
        )
        self.invoke(
            "report", "demo", "--against", "-", "--before", "-", "--json", status=2
        )
        for raw in (
            "",
            '{"schema_version":1,"schema_version":1}',
            "a" * (1024 * 1024 + 1),
        ):
            with patch("sys.stdin", io.StringIO(raw)):
                result = self.invoke(
                    "verify", "demo", "--against", "-", "--json", status=1
                )
                self.assertEqual(result["findings"][-1]["code"], "invalid_receipt")

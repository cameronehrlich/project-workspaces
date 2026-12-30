import json
import os
import time
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import Workspace, definition

from project_workspaces import storage_ops, storage_scan
from project_workspaces.portfolio_storage import summarize
from project_workspaces.report import Report


class PortfolioStorage(Workspace):
    def setUp(self):
        super().setUp()
        self.define()
        self.invoke("setup", "demo")
        self.report = Report("portfolio")
        self.apple = self.enterContext(
            patch.object(
                storage_ops, "apple", side_effect=lambda rows: ["ok"] * len(rows)
            )
        )

    def provider(self):
        for module in (storage_scan, storage_ops):
            self.enterContext(
                patch.object(module, "default_root", return_value=self.root)
            )

    def put(self, name):
        path = self.shared / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * 4096)
        return path

    def test_fresh_vetoes_and_one_provider_check(self):
        self.provider()
        hidden = "sensitive-sample"
        (self.shared / "project.json").write_text(
            definition(
                storage={
                    "keep": ["assets/kept"],
                    "on_demand": ["assets/active", "assets/" + hidden],
                }
            )
        )
        active = self.put("assets/active/file")
        candidate = self.put("assets/possible/file")
        for name in (
            "kept/file",
            "unknown/file",
            "blocked/key.pem",
            "linked/file",
            "pinned/file",
            "bad*name",
            "box.pages/file",
        ):
            self.put("assets/" + name)
        (self.local / "compat").symlink_to(self.shared / "assets/linked/file")
        self.enterContext(
            patch.object(
                storage_ops, "pinned", side_effect=lambda p: p.name == "pinned"
            )
        )
        self.apple.side_effect = lambda rows: [
            "unverified iCloud state" if "unknown" in path.parts else "ok"
            for path, _ in rows
        ]
        summary = summarize(self.root, "demo", self.report)
        self.assertEqual(summary["eligible_bytes"], active.stat().st_blocks * 512)
        self.assertEqual(summary["extra_asset_bytes"], candidate.stat().st_blocks * 512)
        self.assertEqual(summary["cloud_unknown_groups"], 1)
        self.assertFalse(summary["partial"])
        self.assertEqual(self.apple.call_count, 1)
        self.assertEqual(len(self.apple.call_args.args[0]), 3)
        self.assertNotIn(hidden, json.dumps(self.report.findings))
        self.assertNotIn("possible", json.dumps(summary))
        self.assertFalse(self.report.projects or self.report.actions)
        self.assertFalse((self.home / ".project-storage").exists())

    def test_non_icloud_and_failed_native_scan(self):
        self.put("assets/example")
        self.put("archive/example")
        stats = summarize(self.root, "demo", self.report)
        self.assertEqual(stats["extra_asset_bytes"] + stats["eligible_bytes"], 0)
        self.apple.assert_not_called()
        self.provider()
        self.apple.side_effect = None
        self.apple.return_value = []
        stats = summarize(self.root, "demo", self.report)
        self.assertEqual(stats["extra_asset_bytes"] + stats["eligible_bytes"], 0)
        self.assertEqual(stats["cloud_unknown_groups"], 2)

    def test_metadata_hints_and_seven_day_hold(self):
        old = time.time() - 10 * 86400
        group = self.local / "output/old"
        group.mkdir()
        for name in (
            "script.py",
            "also.sh",
            "file.patch",
            "mapping.txt",
            "photo.JPG",
            "save.zip",
        ):
            p = group / name
            p.write_bytes(b"\0" * 4096)
            os.utime(p, (old, old))
        os.utime(group, (old, old))
        (self.local / "output/recent.jpg").write_text("new")
        stats = summarize(self.root, "demo", self.report)
        self.assertEqual(stats["output_groups"], 2)
        self.assertEqual(stats["eligible_output_groups"], 1)
        self.assertEqual(stats["flagged_output_groups"], 1)
        self.assertEqual(stats["flagged_output_bytes"], stats["eligible_output_bytes"])
        self.assertTrue(stats["reference_scan_incomplete"])
        self.assertEqual(
            stats["output_hints"],
            {"script": 1, "patch": 1, "symbols": 1, "media": 2, "recovery": 1},
        )


class OutputReferences(GitWorkspace):
    def test_index_references_no_untracked_or_private_content(self):
        self.define({"app": "example/sample"})
        self.setup()
        old = time.time() - 10 * 86400
        for name in ("batch 1", "second", "third"):
            p = self.local / "output" / name
            p.write_text("fixture")
            os.utime(p, (old, old))
        (self.app / "AGENTS.md").write_text(
            "Run with ../output/batch 1/art, also ../output/batch 1"
        )
        (self.app / "private").mkdir()
        (self.app / "private/example.md").write_text("output/second")
        git(self.app, "add", "AGENTS.md", "private/example.md")
        (self.app / "untracked.py").write_text("# output/third")
        report = Report("portfolio")
        summary = summarize(self.root, "demo", report)
        self.assertFalse(summary["reference_scan_incomplete"])
        self.assertEqual(summary["referenced_output_groups"], 1)
        self.assertEqual(summary["flagged_output_groups"], 1)
        self.assertNotIn("batch", json.dumps(summary))
        (self.app / ".git").rename(self.app / "offline")
        limited = summarize(self.root, "demo", report)
        self.assertTrue(limited["reference_scan_incomplete"])

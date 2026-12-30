"""Exercise both sides using isolated homes and local-only Git."""

import io
import json
import sys
from subprocess import CompletedProcess
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import Workspace

from project_workspaces.portfolio import time_machine


class Portfolio(Workspace):
    def setUp(self):
        super().setUp()
        self.define()
        self.invoke("setup", "demo")
        self.enterContext(
            patch(
                "project_workspaces.portfolio.time_machine", return_value="unconfigured"
            )
        )

    def audit(self, *args, status=0):
        return self.invoke("portfolio", "--offline", "--json", *args, status=status)

    def compare(self, ref, status=0):
        with patch.object(sys, "stdin", io.StringIO(json.dumps(ref))):
            return self.audit("--against", "-", status=status)

    def test_capture_and_compare(self):
        first = self.audit()
        self.assertEqual(first["actions"], [])
        self.assertEqual(first["projects"][0]["layout"], "ready")
        self.assertFalse((self.home / ".project-storage").exists())
        self.assertIn(
            "time_machine_unconfigured", {f["code"] for f in first["findings"]}
        )
        self.assertEqual(self.compare(first)["projects"][0]["comparison"], "matched")
        self.assertIn("Measured eligible", self.invoke("portfolio", "--offline"))
        (self.shared / "AGENTS.md").write_text("Other")
        project = self.compare(first, 1)["projects"][0]
        self.assertEqual(project["differences"], ["definition"])
        (self.shared / "file.dat").write_bytes(b"1234")
        self.assertIn(
            "name_size_digest", self.compare(first, 1)["projects"][0]["differences"]
        )

    def test_peer_missing_or_malformed(self):
        first = self.audit()
        self.assertIn(
            "invalid_receipt", {f["code"] for f in self.compare({}, 1)["findings"]}
        )
        item = first["projects"][0]
        self.compare(
            dict(first, projects=[dict(item, capture="2026-13-00T00:00:00+00:00")]), 1
        )
        self.compare(dict(first, projects=[dict(item, required_heads=None)]), 1)
        self.compare(dict(first, projects=[item, item]), 1)
        item["slug"] = "other"
        check = self.compare(first, 1)
        self.assertEqual(check["projects"][0]["comparison"], "missing_peer")
        self.assertTrue(
            {"missing_peer", "missing_local"} <= {f["code"] for f in check["findings"]}
        )
        item["slug"] = "../bad"
        self.assertNotIn("../bad", str(self.compare(first, 1)))
        self.audit("--runtime", "demo=../bad", status=1)

    def test_runtime_and_unverified_layout(self):
        (self.local / "service").mkdir()
        first = self.audit("--runtime", "demo=demo/service")
        self.assertEqual(first["projects"][0]["runtimes"], {"demo/service": True})
        self.assertIn("unexpected", {f["code"] for f in first["findings"]})
        self.assertTrue((self.local / "service").is_dir())
        (self.local / "shared").unlink()
        self.assertEqual(
            self.compare(first, 1)["projects"][0]["comparison"], "incomplete"
        )

    def test_cloud_issue_paths_and_packages(self):
        for rel in (
            "private/do-not-print.txt",
            "docs/how.md",
            "docs/nested/secrets/no.txt",
        ):
            path = self.shared / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text("do not read")
        package = self.shared / "demo.playground"
        package.mkdir()
        (package / "opaque.swift").write_text("opaque")
        with (
            patch("project_workspaces.recovery.default_root", return_value=self.root),
            patch(
                "project_workspaces.recovery.storage_ops.apple",
                side_effect=lambda batch, uploads: [
                    "conflict" if p.suffix in {".txt", ".md"} else "ok"
                    for p, _ in batch
                ],
            ),
        ):
            data = self.audit(status=1)
        self.assertEqual(data["projects"][0]["files_checked"], 5)
        self.assertEqual(data["projects"][0]["package_states"], {"ok": 1})
        self.assertIn("docs/how.md", str(data))
        self.assertNotIn("do-not-print", str(data))
        self.assertNotIn("no.txt", str(data))
        self.assertNotIn("opaque.swift", str(data))

    def test_tmutil(self):
        with (
            patch.object(sys, "platform", "darwin"),
            patch("project_workspaces.portfolio.subprocess.run") as run,
        ):
            for output, expected in [
                (b"tmutil: No destinations configured.\n", "unconfigured"),
                (b"Name : private\nID : 123", "configured"),
                (b"", "unknown"),
            ]:
                run.return_value = CompletedProcess([], 0, stdout=output)
                self.assertEqual(time_machine(), expected)
            run.side_effect = OSError
            self.assertEqual(time_machine(), "unknown")

    def test_changes_during_scan_cannot_be_reported_as_matches(self):
        first = self.audit()

        def concurrent_edit(batch, *, uploads):
            (self.shared / "AGENTS.md").write_text("New guidance")
            return ["ok"] * len(batch)

        with (
            patch("project_workspaces.recovery.default_root", return_value=self.root),
            patch(
                "project_workspaces.recovery.storage_ops.apple",
                side_effect=concurrent_edit,
            ),
        ):
            result = self.compare(first, 1)
        self.assertIn("definition_changed", {f["code"] for f in result["findings"]})
        self.assertEqual(result["projects"][0]["comparison"], "incomplete")


class PortfolioGit(GitWorkspace):
    def test_starting_branch_and_offline(self):
        self.define({"app": "example/sample"})
        self.setup()
        initial = git(self.app, "rev-parse", "HEAD")
        with (
            patch("project_workspaces.recovery.remote_refs") as remote,
            patch("project_workspaces.portfolio.time_machine", return_value="unknown"),
        ):

            def status(*flags):
                return self.invoke("portfolio", "--json", *flags)["projects"][0]["git"][
                    "app"
                ]

            self.assertEqual(status("--offline")["relation"], "unknown")
            remote.assert_not_called()
            remote.return_value = {b"HEAD": initial.encode()}
            self.assertEqual(status()["relation"], "current")
            git(
                self.app,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=example@example.org",
                "commit",
                "--allow-empty",
                "-m",
                "two",
            )
            second = git(self.app, "rev-parse", "HEAD")
            self.assertEqual(status()["relation"], "ahead")
            self.assertTrue(status()["same_tree"])
            git(self.app, "checkout", "-q", "--detach", initial)
            remote.return_value = {b"HEAD": second.encode()}
            self.assertEqual(status()["relation"], "behind")
            remote.return_value = {b"HEAD": b"1" * 40}
            self.assertEqual(status()["relation"], "unknown")
            self.assertEqual(git(self.app, "rev-parse", "HEAD"), initial)

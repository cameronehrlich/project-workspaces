import json
import os
from unittest.mock import patch

from support import Workspace

from project_workspaces import workspace


class InitTests(Workspace):
    def test_json(self):
        preview = self.invoke("init", "demo", "--dry-run", "--json")
        self.assertFalse(self.local.exists())
        self.assertFalse(self.shared.exists())
        self.assertEqual(len(preview["actions"]), 7)
        self.assertEqual(preview["projects"][0]["status"], "planned")
        self.assertTrue(all(a["status"] == "planned" for a in preview["actions"]))
        result = self.invoke("init", "demo", "--json")
        self.assertEqual(
            result["actions"], [a | {"status": "done"} for a in preview["actions"]]
        )
        self.assertEqual(result["projects"][0]["status"], "ready")
        self.assertTrue((self.local / "output").is_dir())
        self.assertEqual(os.readlink(self.local / "AGENTS.md"), "shared/AGENTS.md")
        self.assertEqual((self.local / "shared").resolve(), self.shared)
        self.assertIn("regenerate", (self.local / "AGENTS.md").read_text())
        self.assertEqual(
            json.loads((self.shared / "project.json").read_text())["repositories"], {}
        )
        self.invoke("init", "demo", status=1)

    def test_human(self):
        self.assertIn("planned", self.invoke("init", "demo", "--dry-run"))
        self.assertFalse(self.local.exists())
        self.assertIn("project setup demo", self.invoke("init", "demo"))
        self.assertTrue(self.shared.is_dir())

    def test_refuse_existing(self):
        self.local.mkdir()
        (self.local / ".git").mkdir()
        result = self.invoke("init", "demo", "--json", status=1)
        self.assertFalse(self.shared.exists())
        self.assertTrue(all(a["status"] == "blocked" for a in result["actions"]))

    def test_symlink_and_invalid(self):
        self.shared.symlink_to("missing")
        self.invoke("init", "demo", status=1)
        self.assertTrue(self.shared.is_symlink())
        self.assertFalse(self.local.exists())
        self.invoke("init", "../demo", status=1)
        self.invoke("init", "cloud", "--dry-run", status=1)

    def test_race(self):
        original = workspace.Workspace.apply

        def race(plan, action):
            if action["path"] == "demo/project.json":
                (self.shared / "project.json").write_text("other")
            original(plan, action)

        with patch.object(workspace.Workspace, "apply", race):
            result = self.invoke("init", "demo", "--json", status=1)
        self.assertEqual(result["projects"][0]["status"], "partial")
        self.assertEqual(result["actions"][1]["status"], "failed")
        self.assertEqual((self.shared / "project.json").read_text(), "other")
        self.assertFalse(self.local.exists())
        self.assertIn("recovery", [f["code"] for f in result["findings"]])

    def test_parent_replaced(self):
        original = workspace.Workspace.apply

        def swap(plan, action):
            if action["kind"] == "link":
                self.local.rename(self.home / "preserved")
                self.local.symlink_to(self.root)
            original(plan, action)

        with patch.object(workspace.Workspace, "apply", swap):
            self.invoke("init", "demo", "--json", status=1)
        self.assertFalse((self.root / "shared").is_symlink())

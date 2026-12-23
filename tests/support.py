import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from project_workspaces.cli import main


def definition(repositories=None, **updates):
    data = {
        "version": 1,
        "slug": "demo",
        "name": "Demo",
        "repositories": repositories or {},
    }
    return json.dumps(data | updates)


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "cloud"
        self.root.mkdir()
        self.shared = self.root / "demo"
        self.local = self.home / "demo"
        self.enterContext(
            patch.dict(
                os.environ, HOME=str(self.home), PROJECT_SHARED_ROOT=str(self.root)
            )
        )

    def define(self, repos=None):
        self.shared.mkdir(exist_ok=True)
        (self.shared / "project.json").write_text(definition(repos))
        (self.shared / "AGENTS.md").write_text("Guide")

    def assert_plan_applied(self, preview, result):
        self.assertTrue(preview["dry_run"])
        self.assertFalse(result["dry_run"])
        self.assertEqual(
            result["actions"],
            [
                action | {"status": "done"} if action["status"] == "planned" else action
                for action in preview["actions"]
            ],
        )

    def invoke(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream):
            rc = main(list(args))
        output = stream.getvalue()
        self.assertEqual(rc, status, output)
        if "--json" not in args:
            return output
        data = json.loads(output)
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["command"], args[0])
        self.assertIs(
            data["dry_run"],
            "--dry-run" in args
            or (args[0] == "clean" and "--apply" not in args and status != 2),
        )
        for key in ("projects", "actions", "findings"):
            self.assertIsInstance(data[key], list)
        return data

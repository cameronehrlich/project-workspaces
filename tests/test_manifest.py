import json
import os
import unittest
from pathlib import Path

from support import Workspace, definition

from project_workspaces.manifest import Problem, parse_manifest, read_file


class ManifestTests(unittest.TestCase):
    def test_example(self):
        spec = (Path(__file__).resolve().parents[1] / "SPEC.md").read_text()
        project = parse_manifest(
            spec.split("```json\n")[1].split("```")[0], "paper-plane"
        )
        self.assertEqual(project.repositories["api"].branch, "development")
        self.assertTrue(project.repositories["website"].optional)
        self.assertIsNone(project.repositories["app"].branch)
        self.assertFalse(project.repositories["app"].optional)
        self.assertFalse(parse_manifest(definition(), "demo").repositories)

    def test_invalid(self):
        for bad in [
            "",
            "[]",
            "null",
            definition().replace("{", '{"name":"duplicate",', 1),
            definition(version=True),
            definition(version=1.0),
            definition(version=2),
            definition(name=" "),
            definition(slug="other"),
            definition(extra=True),
            definition({"app": {"repo": "org/test", "optional": 1}}),
            definition({"app": {"repo": "org/test", "script": "bad"}}),
            definition({"App": "a/b", "app": "a/c"}),
            definition({"é": "a/b", "e\u0301": "a/c"}),
        ]:
            with self.subTest(bad=bad), self.assertRaises(Problem):
                parse_manifest(bad, "demo")

    def test_names_and_origins(self):
        for key in [
            "shared",
            "OUTPUT",
            "Agents.md",
            "..",
            "/",
            "a/b",
            ".git",
            "a\\b",
            "-v",
            "foo:bar",
            "\x00",
            " foo",
            "x" * 256,
        ]:
            with self.subTest(key=key), self.assertRaises(Problem):
                parse_manifest(definition({key: "org/test"}), "demo")
        for value in [
            "user:token@host/org",
            "https://github.com/a/b",
            "a/../b",
            "-a/b",
            "x/.",
            "owner/name.git",
            {},
            None,
            [],
            True,
        ]:
            with self.subTest(value=value), self.assertRaises(Problem):
                parse_manifest(definition({"app": value}), "demo")
        for branch in [
            "-option",
            "a..b",
            "bad name",
            "x/.git",
            "x.lock",
            "a//b",
            "bad~",
            "bad@{",
            "",
            None,
        ]:
            with self.subTest(branch=branch), self.assertRaises(Problem):
                parse_manifest(
                    definition({"app": {"repo": "a/b", "branch": branch}}), "demo"
                )


class DiscoveryTests(Workspace):
    def test_definition_must_be_a_regular_file(self):
        self.define()
        manifest = self.shared / "project.json"
        manifest.rename(self.shared / "saved")
        manifest.symlink_to("saved")
        self.invoke("list", "--json", status=1)
        manifest.unlink()
        os.mkfifo(manifest)
        self.invoke("list", "--json", status=1)
        before = len(os.listdir("/dev/fd"))
        for _ in range(4):
            with self.assertRaises(Problem):
                read_file(self.shared)
        self.assertEqual(len(os.listdir("/dev/fd")), before)

    def test_local_file_or_dangling_link_blocks_setup(self):
        self.define()
        self.local.write_text("unique")
        result = self.invoke("list", "--json", status=1)
        self.assertEqual(result["projects"], [{"slug": "demo", "status": "blocked"}])
        self.assertEqual(self.local.read_text(), "unique")
        self.local.rename(self.home / "kept")
        self.local.symlink_to("missing")
        self.invoke("list", "--json", status=1)
        self.assertTrue(self.local.is_symlink())

    def test_root_error_keeps_the_requested_project(self):
        os.environ["PROJECT_SHARED_ROOT"] = "relative"
        for command in ("init", "setup", "doctor"):
            with self.subTest(command=command):
                data = self.invoke(command, "demo", "--json", status=1)
                self.assertEqual(
                    data["projects"], [{"slug": "demo", "status": "blocked"}]
                )
                self.assertEqual(data["findings"][0]["slug"], "demo")

    def test_mixed_and_archive(self):
        self.define({"app": "a/b"})
        (self.shared / "archive").symlink_to("archive")
        (self.root / "ignored.txt").touch()
        bad = self.root / "broken"
        bad.mkdir()
        (bad / "project.json").write_text("private-content")
        (self.root / "other").symlink_to(self.shared)
        data = self.invoke("list", "--json", status=1)
        self.assertNotIn("private-content", json.dumps(data))
        self.assertEqual(data["actions"], [])
        self.assertEqual(
            [p["status"] for p in data["projects"]], ["blocked", "available", "blocked"]
        )
        self.local.mkdir()
        self.assertIn("demo present", self.invoke("list", status=1))

    def test_roots(self):
        for root in ["", "relative", str(self.home / "absent")]:
            os.environ["PROJECT_SHARED_ROOT"] = root
            data = self.invoke("list", "--json", status=1)
            self.assertEqual(data["findings"][0]["code"], "root_unavailable")
        del os.environ["PROJECT_SHARED_ROOT"]
        self.invoke("list", "--json", status=1)
        default = self.home / "Library/Mobile Documents/com~apple~CloudDocs/Projects"
        self.assertFalse(default.exists())
        default.mkdir(parents=True)
        self.assertEqual(self.invoke("list", "--json")["projects"], [])

    def test_usage(self):
        data = self.invoke("list", "--json", "--private-content", status=2)
        self.assertNotIn("private-content", json.dumps(data))
        self.assertEqual(data["findings"][0]["code"], "usage")

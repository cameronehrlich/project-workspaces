"""Public recovery contract. No live network, credential store or cloud operations."""

import os
import subprocess
from unittest.mock import patch

from git_fixture import GitWorkspace, git
from support import Workspace

from project_workspaces.recovery import remote_refs


def codes(result):
    return {f["code"] for f in result["findings"]}


class Recovery(Workspace):
    def setUp(self):
        super().setUp()
        self.define()
        self.provider = self.enterContext(
            patch("project_workspaces.recovery.default_root", return_value=self.root)
        )
        self.apple = self.enterContext(
            patch(
                "project_workspaces.recovery.storage_ops.apple",
                side_effect=lambda items, *, uploads: (
                    ["ok"] * len(items) if uploads else []
                ),
            )
        )

    def check(self, status=0):
        result = self.invoke("recovery", "--all", "--json", status=status)
        self.assertEqual(result["actions"], [])
        return result

    def test_scope(self):
        self.invoke("recovery", "--json", status=2)
        self.invoke("recovery", "demo", "--all", "--json", status=2)
        self.assertEqual(self.check()["projects"][0]["status"], "available")
        self.assertFalse(self.local.exists())
        self.invoke("setup", "demo", "--json")
        self.assertIn("1 checked", self.invoke("recovery", "demo"))
        self.assertEqual(self.check()["projects"][0]["uploaded"], 2)

    def test_provider_states(self):
        for state, code, status, rc in (
            ("pending", "cloud_pending", "review", 0),
            ("conflict", "cloud_conflict", "blocked", 1),
            ("error", "cloud_error", "blocked", 1),
            ("unexpected", "upload_unknown", "unknown", 0),
        ):
            with self.subTest(state=state):
                self.apple.side_effect = None
                self.apple.return_value = ["ok", state]
                data = self.check(rc)
                self.assertEqual(codes(data), {code})
                self.assertEqual(data["projects"][0]["status"], status)
                self.assertEqual(data["projects"][0]["uploaded"], 1)
        self.apple.return_value = ["ok"]
        self.assertEqual(self.check()["projects"][0]["uploaded"], 0)

    def test_other_provider_and_bad_neighbor(self):
        self.provider.return_value = self.home / "different"
        (self.root / "broken").mkdir()
        (self.root / ".ignored").mkdir()
        (self.root / "file").touch()
        data = self.check(1)
        self.assertEqual(
            [p["status"] for p in data["projects"]], ["blocked", "unknown"]
        )
        self.assertIn("upload_unknown", codes(data))
        self.apple.assert_not_called()

    def test_private_is_metadata_only_and_output_is_disposable(self):
        self.invoke("setup", "demo", "--json")
        private = self.shared / "private"
        private.mkdir()
        name = "fictional-service-account.json"
        (private / name).write_bytes(b"\xffstand-in")
        (self.local / "output/dummy.p8").touch()
        data = self.check()
        self.assertEqual(codes(data), set())
        self.assertEqual(data["projects"][0]["files_checked"], 3)
        self.assertNotIn(name, str(data))
        (self.shared / name).write_text("unprinted text")
        (self.local / "secondary.jks").touch()
        data = self.check()
        self.assertEqual(codes(data), {"credential_hint"})
        for banned in (name, "unprinted text", "secondary.jks"):
            self.assertNotIn(banned, str(data))
            self.assertNotIn(banned, self.invoke("recovery", "demo"))
        self.assertFalse(self.invoke("clean", "demo", "--json")["actions"])

    def test_guide_links_and_packages(self):
        (self.shared / "AGENTS.md").write_text("See /Users/example/legacy")
        (self.shared / "loop").symlink_to("loop")
        (self.shared / "outside").symlink_to(self.home)
        (self.shared / "internal").symlink_to("AGENTS.md")
        (self.shared / "opaque.pages").mkdir()
        (self.shared / "opaque.pages/internal.key").touch()
        result = self.check()
        self.assertEqual(codes(result), {"machine_path", "unsafe_links", "unmeasured"})
        self.assertEqual(result["projects"][0]["files_checked"], 2)
        self.assertNotIn("/Users/example", str(result))

    def test_missing_guide_blocks(self):
        (self.shared / "AGENTS.md").unlink()
        self.assertEqual(self.check(1)["projects"][0]["status"], "blocked")

    def test_cloud_only_definition_never_read(self):
        for filename in ("AGENTS.md", "project.json"):
            path = self.shared / filename
            original = path.read_bytes()
            inode = path.stat().st_ino
            path.write_bytes(b"\xff")
            with patch(
                "project_workspaces.recovery.dataless",
                side_effect=lambda s, inode=inode: s.st_ino == inode,
            ):
                result = self.check()
                self.assertEqual(codes(result), {"offline_definition"})
                self.assertEqual(result["projects"][0]["uploaded"], 2)
            path.write_bytes(original)


class GitRecovery(GitWorkspace):
    def setUp(self):
        super().setUp()
        self.define(
            {
                "app": "example/sample",
                "other": {"repo": "example/absent", "optional": True},
            }
        )
        self.setup()
        self.sha = git(self.app, "rev-parse", "HEAD").encode()
        self.remote = self.enterContext(
            patch(
                "project_workspaces.recovery.remote_refs",
                return_value={b"HEAD": self.sha},
            )
        )
        self.enterContext(
            patch("project_workspaces.recovery.default_root", return_value=self.root)
        )
        self.enterContext(
            patch(
                "project_workspaces.recovery.storage_ops.apple",
                return_value=["ok", "ok"],
            )
        )

    def test_live_default_and_offline(self):
        data = self.invoke("recovery", "--all", "--json")
        self.assertEqual(codes(data), {"optional_missing"})
        self.assertEqual(data["projects"][0]["status"], "checked")
        self.invoke("recovery", "demo", "--offline", "--json")
        self.remote.assert_called_once_with("example/sample")
        self.remote.return_value = None
        result = self.invoke("recovery", "demo", "--json")
        self.assertIn("remote_unknown", codes(result))
        self.assertEqual(result["projects"][0]["status"], "unknown")

    def test_offline_guide_still_checks_checkout_and_remote(self):
        guide = self.shared / "AGENTS.md"
        guide.write_bytes(b"\xff")
        with patch(
            "project_workspaces.recovery.dataless",
            side_effect=lambda s: s.st_ino == guide.stat().st_ino,
        ):
            result = self.invoke("recovery", "demo", "--json")
        self.remote.assert_called_once_with("example/sample")
        self.assertEqual(codes(result), {"offline_definition", "optional_missing"})
        self.assertTrue(result["projects"][0]["local"])
        self.assertEqual(result["projects"][0]["uploaded"], 2)

    def test_branch_matching(self):
        self.define({"app": {"repo": "example/sample", "branch": "dev"}})
        self.assertIn(
            "missing_branch", codes(self.invoke("recovery", "demo", "--json", status=1))
        )
        self.remote.return_value[b"refs/heads/dev"] = b"0" * 40
        self.assertIn(
            "different_branch", codes(self.invoke("recovery", "demo", "--json"))
        )
        self.remote.return_value.pop(b"HEAD")
        self.assertIn(
            "revision_differs", codes(self.invoke("recovery", "demo", "--json"))
        )

    def test_local_only_work_and_hints(self):
        git(self.app, "config", "user.name", "Example")
        git(self.app, "config", "user.email", "example@example.org")
        (self.app / "AGENTS.md").write_text("draft")
        git(self.app, "stash", "push")
        (self.app / ".gitignore").write_text("*.jks\n.env\n")
        git(self.app, "add", ".gitignore")
        git(self.app, "commit", "-m", "Local change")
        (self.app / ".env").write_text("fake")
        (self.app / "ignored.jks").touch()
        (self.app / ".env.example").touch()
        (self.local / "notes").mkdir()
        index = self.app / ".git/index"
        before = index.stat().st_mtime_ns
        data = self.invoke("recovery", "demo", "--json")
        self.assertTrue(
            {
                "local_edits",
                "stashes",
                "local_history",
                "credential_hint",
                "revision_differs",
                "unexpected",
            }
            <= codes(data)
        )
        self.assertIn("2 possible credential", str(data))
        self.assertNotIn("ignored.jks", str(data))
        self.assertEqual(before, index.stat().st_mtime_ns)
        self.assertFalse((self.app / ".git/FETCH_HEAD").exists())

    def test_git_probe(self):
        with patch("subprocess.run") as call:
            self.assertIsNone(remote_refs("example/sample"))
            call.assert_not_called()
            with patch.dict(os.environ, GIT_ALLOW_PROTOCOL="ssh"):
                call.return_value.stdout = (
                    b"ref: refs/heads/main\tHEAD\n" + self.sha + b"\tHEAD\n"
                )
                self.assertEqual(remote_refs("example/sample"), {b"HEAD": self.sha})
                args, kw = call.call_args
                self.assertIn("ls-remote", args[0])
                self.assertIn("git@github.com:example/sample.git", args[0])
                self.assertIn("StrictHostKeyChecking=yes", kw["env"]["GIT_SSH_COMMAND"])
                remote_refs("gitlab.com/example/team/sample")
                args, kw = call.call_args
                self.assertIn("git@gitlab.com:example/team/sample.git", args[0])
                self.assertIn("StrictHostKeyChecking=yes", kw["env"]["GIT_SSH_COMMAND"])
                self.assertEqual(kw["env"]["GIT_CONFIG_GLOBAL"], os.devnull)
                call.side_effect = subprocess.TimeoutExpired("git", 20)
                self.assertIsNone(remote_refs("example/sample"))

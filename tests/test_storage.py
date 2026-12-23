import io
import json
import os
import time
from contextlib import redirect_stderr
from unittest.mock import patch

from support import Workspace, definition

from project_workspaces import storage_ops as ops
from project_workspaces.manifest import Problem, parse_manifest
from project_workspaces.storage_scan import Group, stamp


class Storage(Workspace):
    def setUp(self):
        super().setUp()
        self.define()
        self.invoke("setup", "demo")
        self.out = self.local / "output"
        self.trash = self.enterContext(
            patch.object(ops, "trash", side_effect=self.fake_trash)
        )
        self.evict = self.enterContext(
            patch.object(ops, "evict", return_value="pending")
        )
        self.session = self.enterContext(patch.object(ops, "eviction_session"))
        self.busy = self.enterContext(patch.object(ops, "check_busy"))
        self.apple = self.enterContext(
            patch.object(ops, "apple", side_effect=lambda rows: ["ok"] * len(rows))
        )

    def fake_trash(self, ws, g):
        self.assertEqual(g.path.parent, self.out)
        g.path.rename(self.home / ("saved-" + g.name))
        return "done"

    def provider(self):
        self.enterContext(patch.object(ops, "default_root", return_value=self.root))
        self.enterContext(
            patch(
                "project_workspaces.storage_scan.default_root", return_value=self.root
            )
        )

    def make(self, key, size=4096):
        p = self.shared / key
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)
        old = time.time() - 86400 * 30
        os.utime(p, (old, old))
        return p

    def age_output(self):
        old = time.time() - 86400 * 10
        for path in self.out.rglob("*"):
            if not path.is_symlink():
                os.utime(path, (old, old))

    def policy(self, **values):
        (self.shared / "project.json").write_text(definition(storage=values))

    def clean(self, *args, status=0):
        return self.invoke("clean", "demo", *args, "--json", status=status)

    def key(self, *args):
        return self.clean(*args)["projects"][0]["plan_id"]

    def test_add_preserves_v1_storage(self):
        self.policy(keep=["archive/stay"], on_demand=["assets/old"])
        before = json.loads((self.shared / "project.json").read_text())
        self.invoke("add", "demo", "org/app", "--optional")
        after = json.loads((self.shared / "project.json").read_text())
        self.assertEqual(before["storage"], after["storage"])
        self.assertEqual(after["version"], 1)
        self.invoke("doctor", "demo")

    def test_bad_policy(self):
        for data in [
            None,
            [],
            {"run": "x"},
            {"keep": "docs"},
            {"on_demand": ["assets/restricted/key"]},
            {"keep": ["assets/a", "assets/A"]},
            {"keep": ["archive/test"], "on_demand": ["archive/test"]},
            *[
                {"keep": [key]}
                for key in [
                    "output",
                    "/assets/new",
                    "../a",
                    "archive/../file",
                    "docs/dir",
                    "assets/.git",
                    "assets/a*",
                    "assets/a\\b",
                    "assets/a//b",
                    "archive/",
                    1,
                ]
            ],
        ]:
            with self.subTest(data=data), self.assertRaises(Problem):
                parse_manifest(definition(storage=data), "demo")
        with self.assertRaises(Problem):
            parse_manifest(definition(version=2, storage={}), "demo")

    def test_inventory_is_read_only_and_custom_cloud_never_acts(self):
        self.make("archive/export")
        self.make("docs/current")
        data = self.invoke("storage", "--all", "--json")
        stats = data["projects"][0]["storage"]
        self.assertGreater(stats["local_bytes"], 0)
        self.assertEqual(stats.get("eligible_bytes", 0), 0)
        self.assertIn("unsupported provider", self.invoke("storage", "demo"))
        self.assertFalse(self.clean()["actions"])
        self.assertFalse((self.home / ".project-storage").exists())
        self.apple.assert_not_called()

    def test_usage(self):
        for args in [
            ("--output", "--target", "10MB"),
            ("--apply", "../foo"),
            ("--apply", "f" * 24, "--output"),
            ("--target", "0GB"),
            ("--target", "-1"),
            ("--reviewed",),
        ]:
            self.clean(*args, status=2)
        self.invoke("storage", "--json", status=2)
        self.invoke("storage", "demo", "--all", "--json", status=2)

    def test_priorities_shortfall_and_scope(self):
        self.provider()
        self.policy(
            keep=["archive/work", "assets/video/current"],
            on_demand=["assets/video", "assets/old"],
        )
        for key in [
            "archive/work/file",
            "assets/video/current/movie",
            "assets/other/file",
            "assets/restricted/old",
            "docs/help",
            "skills/test",
            "archive/small",
        ]:
            self.make(key)
        self.make("assets/old/file", 98304)
        self.make("archive/big/file", 16384)
        data = self.clean("--target", "1B")
        self.assertEqual([a["path"] for a in data["actions"]], ["archive/big"])
        self.assertGreater(data["projects"][0]["overshoot_bytes"], 0)
        data = self.clean("--target", "1GB")
        self.assertEqual(
            [a["path"] for a in data["actions"]],
            ["archive/big", "archive/small", "assets/old"],
        )
        self.assertGreater(data["projects"][0]["shortfall_bytes"], 0)
        self.clean("--group", "docs", status=1)
        self.clean("--group", "assets/video", status=1)
        self.evict.assert_not_called()

    def test_provider_refusal_pin_and_recent_edit(self):
        self.provider()
        p = self.make("archive/old/file")
        self.apple.side_effect = lambda rows: ["unverified"] * len(rows)
        self.assertFalse(self.clean()["actions"])
        self.apple.side_effect = lambda rows: []
        self.assertFalse(self.clean()["actions"])
        self.apple.side_effect = lambda rows: ["ok"] * len(rows)
        with patch.object(
            ops, "pinned", side_effect=lambda path: path == p.parent.parent
        ):
            self.assertFalse(self.clean()["actions"])
        p.write_text("new")
        self.assertTrue(self.clean()["actions"])
        self.apple.side_effect = lambda rows: ["unverified iCloud state"] * len(rows)
        self.assertFalse(self.clean()["actions"])

    def test_linked_folder_and_unmatched_override(self):
        self.provider()
        p = self.make("archive/old/file")
        self.policy(keep=["assets/missing"])
        (self.local / "compat").symlink_to(p.parent)
        res = self.clean()
        self.assertFalse(res["actions"])
        self.assertEqual(res["findings"][0]["code"], "unmatched_rule")

    def test_cloud_and_trash_cannot_cross(self):
        self.provider()
        p = self.make("archive/old/file")
        (self.out / "file").write_text("local")
        key = self.key()
        data = self.clean("--apply", key)
        self.assertEqual(data["actions"][0]["status"], "pending")
        self.evict.assert_called_once()
        self.trash.assert_not_called()
        self.assertTrue(p.exists())

    def test_output_review_and_restore_boundary(self):
        p = self.out / "temp"
        p.write_text("local")
        self.assertFalse(self.clean("--output")["actions"])
        self.age_output()
        key = self.key("--output", "--reviewed")
        self.assertTrue(p.exists())
        data = self.clean("--apply", key)
        self.assertEqual(data["actions"][0]["status"], "done")
        self.assertTrue(self.out.is_dir())
        self.assertFalse(p.exists())
        self.evict.assert_not_called()
        p.write_text("another")
        self.age_output()
        self.assertTrue(self.clean("--output")["actions"])
        self.out.rename(self.local / "old")
        self.out.mkdir()
        (self.out / "new").touch()
        self.assertFalse(self.clean("--output")["actions"])

    def test_unsafe_output(self):
        shared = self.make("assets/live")
        (self.out / "linked").symlink_to(shared)
        (self.out / "repo/.git").mkdir(parents=True)
        (self.out / "hard").hardlink_to(shared)
        (self.out / "secret.pem").touch()
        os.mkfifo(self.out / "pipe")
        self.assertFalse(self.clean("--output", "--reviewed")["actions"])
        self.clean("--output", "--group", "linked", status=1)
        self.out.rename(self.local / "old")
        self.out.symlink_to(self.shared)
        self.clean("--output", status=1)
        self.trash.assert_not_called()

    def test_stale_and_swapped(self):
        folder = self.out / "run"
        folder.mkdir()
        p = folder / "data"
        p.write_text("first")
        args = ("--output", "--group", "run")
        self.age_output()
        key = self.key(*args)
        p.write_text("changed")
        self.clean("--apply", key, status=1)
        self.age_output()
        key = self.key(*args)
        p.unlink()
        p.symlink_to(self.shared / "AGENTS.md")
        self.clean("--apply", key, status=1)
        self.trash.assert_not_called()

    def test_expiry_and_policy_drift(self):
        self.provider()
        self.make("archive/old/data")
        key = self.key()
        with patch("time.time", return_value=time.time() + 901):
            self.clean("--apply", key, status=1)
        self.policy(keep=["archive/old"])
        self.clean("--apply", key, status=1)
        self.evict.assert_not_called()

    def test_last_minute_change(self):
        p = self.out / "change"
        p.write_text("before")
        self.age_output()
        key = self.key("--output", "--reviewed")
        self.busy.side_effect = lambda _: p.write_text("after")
        self.clean("--apply", key, status=1)
        self.trash.assert_not_called()

    def test_partial_no_fallback(self):
        for name in "abc":
            (self.out / name).touch()
        self.trash.side_effect = ["done", PermissionError()]
        self.age_output()
        key = self.key("--output", "--reviewed")
        result = self.clean("--apply", key, status=1)
        self.assertEqual(
            [a["status"] for a in result["actions"]], ["done", "interrupted", "skipped"]
        )
        self.evict.assert_not_called()
        self.assertFalse(self.clean("--output")["actions"])

    def test_native_evict_refuses_misrouted_path(self):
        p = self.out / "scratch"
        p.touch()
        g = Group(p, p.name, "archive", {p: stamp(p.stat())})
        with self.assertRaises(Problem):
            self.real_evict(g, self.fail)

    real_evict = staticmethod(ops.evict)

    def test_nested_policy_splits_only_safe_siblings(self):
        self.provider()
        self.policy(
            keep=["assets/video/current"],
            on_demand=["assets/video", "assets/private/legacy"],
        )
        for key in (
            "assets/video/current/a",
            "assets/video/old/a",
            "assets/private/legacy/b",
            "archive/artifacts/one/a",
            "archive/artifacts/two/package.pages/a",
        ):
            self.make(key)
        self.assertEqual(
            [a["path"] for a in self.clean()["actions"]],
            ["archive/artifacts/one", "assets/video/old"],
        )
        self.clean("--group", "assets/private/legacy", status=1)

    def test_no_cloud_inspection_or_review_marker_for_mixed_output(self):
        self.provider()
        self.make("archive/older")
        (self.out / "build.patch").touch()
        (self.out / "unsafe").symlink_to(self.shared)
        result = self.clean("--output", "--reviewed")
        self.assertNotIn("plan_id", result["projects"][0])
        self.age_output()
        data = self.clean("--output", "--group", "build.patch")
        self.assertEqual(data["projects"][0]["groups"][0]["review_hints"], [".patch"])
        self.apple.assert_not_called()

    def test_git_output_root_blocks_both_modes(self):
        (self.out / ".git").touch()
        (self.out / "source").touch()
        self.clean("--output", "--group", "source", status=1)
        self.clean(status=1)

    def test_output_link_protects_cloud_target(self):
        self.provider()
        p = self.make("archive/saved/a")
        (self.out / "compat").symlink_to(p)
        self.assertFalse(self.clean()["actions"])

    def test_cloud_placeholder_no_open(self):
        self.provider()
        p = self.make("archive/offline/a")
        doc = self.make("docs/required")
        from pathlib import Path
        from types import SimpleNamespace

        from project_workspaces.storage_scan import DATALESS

        real = Path.lstat

        def offline(path):
            info = real(path)
            if path not in (p, doc):
                return info
            fields = {k: getattr(info, k) for k in dir(info) if k.startswith("st_")}
            fields["st_flags"] = DATALESS
            return SimpleNamespace(**fields)

        with patch.object(Path, "lstat", offline):
            data = self.clean()
        self.assertEqual(data["projects"][0]["storage"]["cloud_only_bytes"], 8192)
        self.assertEqual(data["findings"][0]["code"], "offline_essential")
        self.assertFalse(data["actions"])
        self.apple.assert_not_called()

    def test_changed_review_selection_and_old_id(self):
        (self.out / "one").touch()
        self.age_output()
        key = self.key("--output", "--reviewed")
        new = self.key("--output", "--reviewed")
        self.clean("--apply", key, status=1)
        (self.out / "two").touch()
        self.clean("--apply", new, status=1)
        self.trash.assert_not_called()

    def test_unhealthy_workspace_refused_at_apply(self):
        self.define({"missing": "org/absent"})
        (self.out / "one").touch()
        self.age_output()
        key = self.key("--output", "--reviewed")
        self.clean("--apply", key, status=1)
        self.trash.assert_not_called()

    def test_metadata_veto_and_partial_native_operation(self):
        self.provider()
        p = self.make("archive/demo/a")
        g = Group(p, "archive/demo", "archive", {p: stamp(p.stat())})

        def refuse(items):
            self.assertEqual(items, [(p, stamp(p.stat()))])
            raise ops.interrupted()

        with self.assertRaisesRegex(Problem, "interrupted"):
            self.real_evict(g, refuse)
        self.trash.assert_not_called()
        self.assertTrue(p.exists())

    real_trash = staticmethod(ops.trash)

    def test_native_trash_failures_never_fall_back(self):
        from types import SimpleNamespace

        from project_workspaces.report import Report
        from project_workspaces.storage_scan import layout

        p = self.out / "-s"
        p.touch()
        ws, _ = layout(self.root, "demo", Report("clean"))
        g = Group(p, p.name, "output", {p: stamp(p.stat())})
        with (
            patch.object(
                ops.pwd, "getpwuid", return_value=SimpleNamespace(pw_dir=self.home)
            ),
            patch.object(ops.sys, "platform", "darwin"),
            patch.object(ops.subprocess, "run") as run,
        ):
            with (
                patch.object(
                    ops, "attributes", return_value=["com.apple.fileprovider.item"]
                ),
                self.assertRaisesRegex(Problem, "unmanaged"),
            ):
                self.real_trash(ws, g)
            run.assert_not_called()
            run.return_value.returncode = 1
            with self.assertRaisesRegex(Problem, "Trash failed"):
                self.real_trash(ws, g)
            self.assertEqual(run.call_args.args[0], ["/usr/bin/trash", "-s", "./-s"])
            self.assertEqual(run.call_args.kwargs["cwd"], self.out)
            self.assertTrue(p.exists())

    def test_unreadable_provider_metadata_stops_apply(self):
        self.provider()
        self.make("archive/old/a")
        key = self.key()
        with patch.object(ops, "attributes", side_effect=PermissionError()):
            result = self.clean("--apply", key, status=1)
            self.assertEqual(result["findings"][-1]["code"], "filesystem_error")
        self.evict.assert_not_called()
        self.trash.assert_not_called()

    def test_busy_group_interrupts_without_review(self):
        (self.out / "active").touch()
        self.age_output()
        key = self.key("--output", "--reviewed")
        self.busy.side_effect = Problem("busy", "Open file")
        result = self.clean("--apply", key, status=1)
        self.assertEqual(result["actions"][0]["status"], "interrupted")
        self.assertFalse(self.clean("--output")["actions"])
        self.trash.assert_not_called()

    def test_empty_review_is_local_and_replacement_requires_review(self):
        self.age_output()
        key = self.key("--output", "--reviewed")
        self.clean("--apply", key)
        (self.out / "active").touch()
        self.age_output()
        self.assertTrue(self.clean("--output")["actions"])
        self.out.rename(self.local / "saved")
        self.out.mkdir()
        (self.out / "active").touch()
        self.assertFalse(self.clean("--output")["actions"])
        self.trash.assert_not_called()

    def test_plan_directory_symlink_is_refused(self):
        (self.home / ".project-storage").symlink_to(self.shared)
        (self.out / "draft").touch()
        self.age_output()
        before = set(self.shared.iterdir())
        self.clean("--output", "--group", "draft", status=1)
        self.assertEqual(before, set(self.shared.iterdir()))

    def test_protected_bytes_measured_once_without_following_links(self):
        self.provider()
        package = self.make("archive/old/project.pages/inside", 8192)
        hidden = self.make("archive/old/.hidden/file", 16384)
        repo = self.make("archive/old/nested/.git/HEAD", 4096)
        linked = self.make("archive/old/one", 2048)
        (linked.parent / "two").hardlink_to(linked)
        outside = self.home / "elsewhere"
        outside.mkdir()
        (outside / "large").write_bytes(b"Z" * 65536)
        link = hidden.parent / "link"
        link.symlink_to(outside)
        d = self.invoke("storage", "demo", "--json")["projects"][0]
        g = next(g for g in d["groups"] if g["path"] == "archive/old")
        files = (package, hidden, repo, linked, link)
        self.assertEqual(g["logical_bytes"], sum(f.lstat().st_size for f in files))
        self.assertEqual(
            g["local_bytes"], sum(f.lstat().st_blocks * 512 for f in files)
        )
        self.assertEqual((g["files"], g["packages"], g["links"]), (4, 1, 1))
        self.assertFalse(d["partial"])
        self.assertFalse(self.clean()["actions"])
        self.apple.assert_not_called()

    def test_output_grace_period_applies_to_explicit_and_reviewed_plans(self):
        target = self.out / "recent"
        target.write_bytes(b"scratch")
        self.clean("--output", "--group", target.name, status=1)
        self.assertNotIn("plan_id", self.clean("--output", "--reviewed")["projects"][0])
        self.age_output()
        key = self.key("--output", "--group", target.name)
        target.touch()
        self.clean("--apply", key, status=1)
        self.trash.assert_not_called()

    def test_recent_download_needs_positive_upload_check_again_on_apply(self):
        self.provider()
        p = self.make("archive/new/file")
        p.touch()
        key = self.key()
        self.apple.side_effect = lambda items: ["unverified iCloud state"] * len(items)
        self.clean("--apply", key, status=1)
        self.evict.assert_not_called()
        self.assertFalse(self.clean()["actions"])

    def test_link_alone_blocks_group_and_does_not_double_count(self):
        self.provider()
        p = self.make("archive/with-link/final")
        link = p.parent / "pointer"
        link.symlink_to(p)
        d = self.clean()
        g = next(
            g for g in d["projects"][0]["groups"] if g["path"] == "archive/with-link"
        )
        self.assertEqual(g["logical_bytes"], p.stat().st_size + link.lstat().st_size)
        self.assertEqual(g["reason"], "symbolic link")
        self.assertFalse(d["actions"])

    def test_offline_directory_is_reported_as_a_measurement_gap(self):
        from pathlib import Path
        from types import SimpleNamespace

        from project_workspaces.storage_scan import DATALESS

        folder = self.make("archive/offline/data").parent
        real = Path.lstat

        def fake_stat(path):
            st = real(path)
            if path != folder:
                return st
            fields = {k: getattr(st, k) for k in dir(st) if k.startswith("st_")}
            fields["st_flags"] = DATALESS
            return SimpleNamespace(**fields)

        with patch.object(Path, "lstat", fake_stat):
            d = self.invoke("storage", "demo", "--json")["projects"][0]
        self.assertTrue(d["partial"])
        self.assertEqual(d["measurement_gaps"], ["offline directory"])
        self.assertEqual(d["offline_directories"], 1)

    def test_offline_guide_keeps_totals_but_disables_actions(self):
        from pathlib import Path
        from types import SimpleNamespace

        from project_workspaces.storage_scan import DATALESS

        self.provider()
        self.make("archive/measured")
        guide = self.shared / "AGENTS.md"
        real = Path.lstat

        def offline(p):
            st = real(p)
            if p != guide:
                return st
            fields = {k: getattr(st, k) for k in dir(st) if k.startswith("st_")}
            fields["st_flags"] = DATALESS
            return SimpleNamespace(**fields)

        with patch.object(Path, "lstat", offline):
            result = self.invoke("storage", "demo", "--json")
            self.clean(status=1)
        self.assertGreater(result["projects"][0]["storage"]["local_bytes"], 0)
        self.assertEqual(result["projects"][0]["storage"]["eligible_bytes"], 0)
        self.apple.assert_not_called()

    def test_stream_rechecks_busy_and_new_links_between_groups(self):
        self.provider()
        for key in "abc":
            self.make(f"archive/{key}/data")
        key = self.key()
        nested = self.out / "nested"
        nested.mkdir()

        def introduce_link(*_):
            (nested / ".consumer").symlink_to(self.shared / "archive/b/data")
            return "done"

        self.evict.side_effect = introduce_link
        data = self.clean("--apply", key, status=1)
        self.assertEqual(
            [a["status"] for a in data["actions"]], ["done", "interrupted", "skipped"]
        )
        self.assertEqual(
            [c.args[0].name for c in self.busy.call_args_list],
            ["archive/a", "archive/b"],
        )
        self.evict.assert_called_once()
        self.session.assert_called_once()
        self.trash.assert_not_called()

    def test_per_group_drift_vetoes(self):
        self.provider()
        self.make("archive/a/first")
        path = self.make("archive/b/second")
        for change in [
            lambda: path.write_bytes(os.urandom(4096)),
            lambda: self.policy(keep=["archive/b"]),
        ]:
            key = self.key()
            self.evict.reset_mock()

            def edit(*_, change=change):
                change()
                return "done"

            self.evict.side_effect = edit
            data = self.clean("--apply", key, status=1)
            self.assertEqual(
                [a["status"] for a in data["actions"]], ["done", "interrupted"]
            )
            self.evict.assert_called_once()
        self.trash.assert_not_called()

    def test_new_pin_stops_session_before_request(self):
        self.provider()
        self.make("archive/a/one")
        last = self.make("archive/b/two")
        self.make("archive/c/three")
        key = self.key()
        self.evict.side_effect = self.real_evict
        send = self.session.return_value.__enter__.return_value
        with patch.object(
            ops, "pinned", side_effect=lambda p: send.called and p == last.parent
        ):
            d = self.clean("--apply", key, status=1)
        self.assertEqual(
            [a["status"] for a in d["actions"]], ["pending", "interrupted", "skipped"]
        )
        send.assert_called_once()
        self.trash.assert_not_called()

    def test_apply_progress_and_session_scope(self):
        self.provider()
        for letter in "abc":
            self.make(f"archive/{letter}/one")
        self.clean("--progress", status=2)
        for progress in [(), ("--progress",)]:
            self.session.reset_mock()
            self.busy.reset_mock()
            self.evict.reset_mock()
            self.evict.side_effect = ["done", "done", "pending"]
            stream = io.StringIO()
            with redirect_stderr(stream):
                data = self.clean("--apply", self.key(), *progress)
            self.assertEqual(bool(stream.getvalue()), bool(progress))
            if progress:
                self.assertIn("Processed 3/3", stream.getvalue())
                self.assertNotIn("archive", stream.getvalue())
            self.assertEqual(data["actions"][-1]["status"], "pending")
            self.session.assert_called_once()
            self.assertEqual(self.busy.call_count, 3)
            self.assertEqual(self.evict.call_count, 3)
            send = self.session.return_value.__enter__.return_value
            for call in self.evict.call_args_list:
                self.assertIs(call.args[1], send)
        self.session.reset_mock()
        (self.out / "demo").touch()
        self.age_output()
        self.clean("--apply", self.key("--output", "--group", "demo"))
        self.session.assert_not_called()

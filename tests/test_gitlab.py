"""Exercise both hosts through local Git only. No network transports are enabled."""

import json
import os
from unittest.mock import patch

from git_fixture import GitWorkspace, git

from project_workspaces.manifest import Problem, parse_repository

NAME = "gitlab.com/example/team_2/sub.group/sample"
SSH = "git@gitlab.com:example/team_2/sub.group/sample.git"


class GitLabTests(GitWorkspace):
    def setUp(self):
        super().setUp()
        os.environ.update(
            GIT_CONFIG_COUNT="3",
            GIT_CONFIG_KEY_1=os.environ["GIT_CONFIG_KEY_0"],
            GIT_CONFIG_VALUE_1="git@gitlab.com:example/team_2/sub.group/",
            GIT_CONFIG_KEY_2=os.environ["GIT_CONFIG_KEY_0"],
            GIT_CONFIG_VALUE_2="https://gitlab.com/example/team_2/sub.group/",
        )

    def test_mixed_providers_and_offline_checks(self):
        self.invoke("init", "demo", "--repo", NAME, "--json")
        sample = self.local / "sample"
        self.assertEqual(git(sample, "config", "remote.origin.url"), SSH)
        self.invoke("add", "demo", "example/sample", "--as", "app", "--json")
        definition = json.loads((self.shared / "project.json").read_text())
        self.assertEqual(definition["version"], 1)
        self.assertEqual(
            definition["repositories"], {"sample": NAME, "app": "example/sample"}
        )
        self.source.rename(self.home / "disconnected.git")
        self.assertEqual(self.setup()["actions"], [])
        self.invoke("doctor", "demo", "--json")
        self.invoke("verify", "demo", "--json")
        with patch("project_workspaces.recovery.remote_refs") as probe:
            self.invoke("recovery", "demo", "--offline", "--json")
            probe.assert_not_called()
            probe.return_value = {b"HEAD": git(sample, "rev-parse", "HEAD").encode()}
            result = self.invoke("recovery", "demo", "--json")
            self.assertEqual(
                {c.args[0] for c in probe.call_args_list}, {NAME, "example/sample"}
            )
            self.assertEqual(
                {f["code"] for f in result["findings"]}, {"upload_unknown"}
            )

    def test_optional_https_nested_branch_and_preservation(self):
        self.invoke("init", "demo", "--no-input")
        self.invoke("add", "demo", NAME, "--optional", "--as", "app", "--branch", "dev")
        self.setup()
        self.assertFalse(self.app.exists())
        with patch("project_workspaces.git.require_branch") as check:
            preview = self.setup("--https", "--repo", "app", "--dry-run")
            check.assert_not_called()
        self.assert_plan_applied(preview, self.setup("--https", "--repo", "app"))
        self.assertEqual(
            git(self.app, "config", "remote.origin.url"), "https://" + NAME + ".git"
        )
        self.assertEqual(git(self.app, "branch", "--show-current"), "dev")
        git(self.app, "switch", "-c", "ongoing")
        (self.app / "notes").write_text("local")
        self.setup()
        self.assertEqual(git(self.app, "branch", "--show-current"), "ongoing")
        self.assertEqual((self.app / "notes").read_text(), "local")

    def test_missing_branch_or_tag_blocks_clone(self):
        self.define({"app": {"repo": NAME, "branch": "tag-only"}})
        result = self.setup(status=1)
        self.assertIn("branch_unavailable", {f["code"] for f in result["findings"]})
        self.assertFalse(self.app.exists())

    def test_origin_requires_host_and_full_namespace(self):
        self.define({"app": NAME})
        self.setup()
        for url in (
            "ssh://git@gitlab.com:22/example/team_2/sub.group/sample.git",
            "https://" + NAME + "/",
        ):
            git(self.app, "remote", "set-url", "origin", url)
            self.assertEqual(self.setup()["actions"], [])
        for url in (
            "git@github.com:example/sample.git",
            SSH.replace("team_2/", ""),
            SSH.replace("sub.group", "subXgroup"),
            SSH.replace("gitlab.com", "gitlab.com.invalid"),
            "https://user:secret@" + NAME,
        ):
            git(self.app, "remote", "set-url", "origin", url)
            result = self.setup(status=1)
            self.assertIn("wrong_origin", {f["code"] for f in result["findings"]})
            self.assertNotIn("secret", str(result))
        self.define({"app": "gitlab.com/example/sample"})
        git(
            self.app, "remote", "set-url", "origin", "git@github.com:example/sample.git"
        )
        self.invoke("doctor", "demo", "--json", status=1)
        self.define({"app": "example/sample"})
        git(
            self.app, "remote", "set-url", "origin", "git@gitlab.com:example/sample.git"
        )
        self.invoke("doctor", "demo", "--json", status=1)

    def test_only_explicit_safe_names(self):
        for name in (
            "gitlab.com/sample",
            "gitlab.com/example/",
            "gitlab.com/a//b",
            "gitlab.com/a/../b",
            "gitlab.com/-a/b",
            "gitlab.com/a/.hidden",
            "gitlab.com/a.git/b",
            "gitlab.com/a/b.GIT",
            "gitlab.com/a/b.atom",
            "gitlab.com/a/b%2fc",
            "gitlab.com/a/b?secret",
            "gitlab.com/a/b#ref",
            "gitlab.com/a/b\n",
            "gitlab.com/a/--option/b",
            "gitlab.com/a/b..c",
            "gitlab.com:22/a/b",
            "gitlab.com.invalid/a/b",
            "gitlab.com@bad.invalid/a/b",
            "https://secret@gitlab.com/a/b",
            "https://" + NAME,
            SSH,
            "group/subgroup/repo",
        ):
            with self.subTest(name=name), self.assertRaises(Problem):
                parse_repository(name)
        with patch("subprocess.run") as run:
            result = self.invoke(
                "init",
                "demo",
                "--repo",
                NAME,
                "--repo",
                "example/Sample",
                "--json",
                status=1,
            )
            self.assertIn("name_collision", str(result))
            run.assert_not_called()
        self.assertFalse(self.shared.exists())

"""A real local Git transport with no network protocols permitted."""

import os
import subprocess
from unittest.mock import patch

from support import Workspace


def git(path, *args):
    return subprocess.check_output(
        ["git", *args], cwd=path, stderr=subprocess.PIPE, text=True
    ).strip()


class GitWorkspace(Workspace):
    def setUp(self):
        super().setUp()
        self.enterContext(
            patch.dict(
                os.environ,
                GIT_ALLOW_PROTOCOL="file",
                GIT_CONFIG_NOSYSTEM="1",
                GIT_CONFIG_GLOBAL=str(self.home / ".gitconfig"),
                GIT_CONFIG_COUNT="0",
            )
        )
        self.source = self.home / "sample.git"
        self.source.mkdir()
        git(self.source, "init", "-b", "main")
        (self.source / "AGENTS.md").write_text("Sample guide")
        git(self.source, "add", "AGENTS.md")
        git(
            self.source,
            "-c",
            "user.name=Example",
            "-c",
            "user.email=example@example.org",
            "commit",
            "-m",
            "Initial",
        )
        git(self.source, "branch", "dev")
        git(self.source, "tag", "tag-only")
        git(
            self.home,
            "config",
            "--global",
            f"url.{self.home.as_uri()}/.insteadOf",
            "git@github.com:example/",
        )
        self.app = self.local / "app"

    def setup(self, *args, status=0):
        return self.invoke("setup", "demo", "--json", *args, status=status)

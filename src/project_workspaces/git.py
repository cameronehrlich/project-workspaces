"""Git operations with fixed argument boundaries and no raw output in reports."""

import os
import re
import subprocess

from .manifest import Problem


def git(*args, cwd, code, message):
    env = os.environ.copy()
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(key, None)
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    try:
        result = subprocess.run(
            [
                "git",
                "--no-pager",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "core.fsmonitor=false",
                *args,
            ],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        raise Problem(code, message) from None
    return result.stdout


def checkout(path, repo):
    marker = path / ".git"
    message = "Review this directory and any partial checkout before retrying."
    if marker.is_symlink() or not (marker.is_dir() or marker.is_file()):
        raise Problem("not_checkout", message)
    options = {"cwd": path, "code": "not_checkout", "message": message}
    if git("rev-parse", "--show-prefix", **options) != b"\n":
        raise Problem("not_checkout", message)
    url = git(
        "config",
        "--local",
        "--get-all",
        "remote.origin.url",
        cwd=path,
        code="wrong_origin",
        message="Check the origin URL.",
    )
    pattern = (
        r"(?:git@github\.com:|ssh://git@github\.com(?::22)?/|https://github\.com/)"
        + re.escape(repo)
        + r"(?:\.git)?/?\n"
    )
    if not re.fullmatch(pattern.encode(), url, re.IGNORECASE):
        raise Problem(
            "wrong_origin", "Check the GitHub owner and repository for this checkout."
        )
    git("rev-parse", "--verify", "HEAD^{commit}", **options)


def dirty(path):
    return bool(
        git(
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=normal",
            "--ignore-submodules=all",
            cwd=path,
            code="status_unavailable",
            message="Review the checkout locally. Git status could not be read.",
        )
    )


def clone(path, repo, branch):
    url = f"git@github.com:{repo}.git"
    options = []
    if branch:
        git(
            "ls-remote",
            "--exit-code",
            "--heads",
            "--",
            url,
            "refs/heads/" + branch,
            cwd=path,
            code="branch_unavailable",
            message="Check the remote branch and Git access. Review the reserved directory.",
        )
        options = ["--branch", branch]
    git(
        "clone",
        "--no-recurse-submodules",
        *options,
        "--",
        url,
        ".",
        cwd=path,
        code="clone_failed",
        message="Check Git access and inspect the reserved directory before retrying.",
    )
    checkout(path, repo)
    if branch:
        ref = git(
            "symbolic-ref",
            "HEAD",
            cwd=path,
            code="branch_unavailable",
            message="Review the clone. Its starting branch is unavailable.",
        )
        if ref.rstrip(b"\n") != ("refs/heads/" + branch).encode():
            raise Problem(
                "branch_unavailable", "Check the starting branch in the new clone."
            )

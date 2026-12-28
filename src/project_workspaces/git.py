"""Git operations with fixed argument boundaries and no raw output in reports."""

import os
import re
import subprocess

from .manifest import Problem, repository_location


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
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    if args[0] == "clone":
        # A filtered clone needs the selected revision's blobs for checkout.
        env.pop("GIT_NO_LAZY_FETCH", None)
    else:
        env["GIT_NO_LAZY_FETCH"] = "1"
    if args[0] not in ("ls-remote", "clone"):
        env["GIT_ALLOW_PROTOCOL"] = ""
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
    host, path_name = repository_location(repo)
    host = re.escape(host)
    pattern = (
        rf"(?:git@{host}:|ssh://git@{host}(?::22)?/|https://{host}/)"
        + re.escape(path_name)
        + r"(?:\.git)?/?\n"
    )
    if not re.fullmatch(pattern.encode(), url, re.IGNORECASE):
        raise Problem(
            "wrong_origin", "Check the host and full repository path for this checkout."
        )
    return (
        git("rev-parse", "--verify", "HEAD^{commit}", **options).strip().decode("ascii")
    )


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


def remote(repo, https):
    host, path = repository_location(repo)
    return (f"https://{host}/" if https else f"git@{host}:") + path + ".git"


def require_branch(parent, repo, branch, https=False):
    # ls-remote patterns can match suffixes. Require the exact branch, never a tag.
    ref = "refs/heads/" + branch
    message = "Check the requested branch and Git access before retrying."
    refs = git(
        "ls-remote",
        "--exit-code",
        "--heads",
        "--",
        remote(repo, https),
        ref,
        cwd=parent,
        code="branch_unavailable",
        message=message,
    )
    if not any(line.endswith(b"\t" + ref.encode()) for line in refs.splitlines()):
        raise Problem("branch_unavailable", message)


def clone(path, repo, branch, https=False):
    options = ["--branch", branch] if branch else []
    git(
        "clone",
        "--filter=blob:none",
        "--no-recurse-submodules",
        *options,
        "--",
        remote(repo, https),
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

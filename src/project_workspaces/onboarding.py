"""Terminal-only prompts. Scripts, JSON and previews never read stdin."""

import os
import sys
from pathlib import Path

from .manifest import (
    Problem,
    check_slug,
    default_root,
    normalized,
    parse_repository,
    shared_root,
    valid_key,
)


def repository_entry(repo, key=None, branch=None, optional=False):
    try:
        parse_repository(repo)
    except Problem:
        raise Problem(
            "invalid_repo",
            "Enter owner/repository or gitlab.com/group/repository without a URL or .git suffix.",
        ) from None
    name = key if key is not None else repo.rsplit("/", 1)[-1]
    if not valid_key(name):
        raise Problem(
            "invalid_key", "Choose a visible, non-reserved checkout name with --as."
        )
    if not optional and branch is None:
        return name, repo
    value = {"repo": repo}
    if branch is not None:
        value["branch"] = branch
    if optional:
        value["optional"] = True
    parse_repository(value)
    return name, value


def initial_repositories(repos):
    result = {}
    seen = set()
    for repo in repos:
        name, value = repository_entry(repo)
        if normalized(name) in seen:
            raise Problem(
                "name_collision",
                "Use distinct repository names or add one later with --as.",
            )
        seen.add(normalized(name))
        result[name] = value
    return result


def current_slug():
    try:
        slug = Path.cwd().relative_to(Path.home().resolve()).parts[0]
        check_slug(slug)
        return slug
    except (ValueError, IndexError, Problem):
        raise Problem(
            "no_workspace", "Run inside a workspace or use project add SLUG REPOSITORY."
        ) from None


def prompt(message):
    try:
        return input(message).strip()
    except (EOFError, KeyboardInterrupt):
        raise Problem("cancelled", "Cancelled before creating the workspace.") from None


def can_prompt(args):
    return (
        not (args.json or args.dry_run or args.no_input or args.repo)
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    )


def initialize(args):
    interactive = can_prompt(args)
    if interactive and not args.slug:
        while True:
            args.slug = prompt("Project name (e.g. paper-plane): ")
            try:
                check_slug(args.slug)
                break
            except Problem as error:
                print(error)
    else:
        check_slug(args.slug)
    try:
        root = shared_root()
    except Problem:
        root = default_root()
        if not (
            interactive
            and "PROJECT_SHARED_ROOT" not in os.environ
            and root.parent.is_dir()
            and not root.parent.is_symlink()
            and not os.path.lexists(root)
        ):
            raise
        if prompt("Create Projects in iCloud Drive? [y/N] ").lower() not in (
            "y",
            "yes",
        ):
            raise Problem("cancelled", "No workspace created.") from None
        # Create only the requested child, after the remaining prompts.
        root = None
    if interactive:
        if any(
            os.path.lexists(folder / args.slug)
            for folder in (Path.home(), root or default_root())
        ):
            raise Problem(
                "exists", "Choose a new name or use project setup for a shared project."
            )
        protocol = "HTTPS" if args.https else "SSH"
        print(
            f"Cloning via {protocol}. Enter one GitHub or GitLab repository at a time, or press Return to finish."
        )
        while repo := prompt(
            "owner/repository or gitlab.com/group/repository (optional): "
        ):
            try:
                initial_repositories([*args.repo, repo])
            except Problem as error:
                print(error)
                continue
            args.repo.append(repo)
    args.repositories = initial_repositories(args.repo)
    if root is None:
        default_root().mkdir(mode=0o700)
        root = shared_root()
    return root

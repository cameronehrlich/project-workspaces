"""Read-only diagnostics. Never follow workspace links to inspect their targets."""

import os

from . import git
from .manifest import Problem
from .workspace import Workspace, ensure_name, identity, inspect


def doctor(root, args, report):
    slug = args.slug
    item = {"slug": slug, "status": "blocked"}
    report.projects.append(item)

    def check(path, function, *values):
        try:
            return function(*values)
        except Problem as error:
            report.find(error.code, str(error), slug, path)
        except OSError:
            report.find("unavailable", "Check access to this path.", slug, path)
        return None

    ws = check(None, Workspace, root, slug, report)
    if not ws:
        return
    project = check("shared/project.json", ws.manifest)
    check("shared/AGENTS.md", ws.guide)
    if not check(".", identity, ws.local):
        return
    check(".", ws.check_parent)
    check("output", identity, ws.local / "output")

    def check_link(name, target):
        link = ws.local / name
        if not link.is_symlink() or os.readlink(link) != target:
            raise Problem(
                "link_conflict", "Review the workspace link and its destination."
            )

    def check_repo(key, repo):
        path = ws.local / key
        ensure_name(ws.local, key)
        if inspect(path) is None:
            if repo.optional:
                report.find(
                    "optional_missing",
                    "Optional checkout is absent.",
                    slug,
                    key,
                    "info",
                )
                return
            raise Problem(
                "missing_checkout", "Preview setup to add this required checkout."
            )
        identity(path)
        git.checkout(path, repo.repo)
        if git.dirty(path):
            report.find(
                "local_edits",
                "Preserve local changes before moving files.",
                slug,
                key,
                "warning",
            )

    for name, target in ws.links():
        check(name, check_link, name, target)
    if project:
        for key, repo in project.repositories.items():
            check(key, check_repo, key, repo)
    if not report.failed:
        item["status"] = "ready"

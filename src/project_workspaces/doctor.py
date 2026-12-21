"""Read-only diagnostics. Check the actual directories independently of their links."""

from . import git
from .manifest import Problem
from .workspace import Workspace, check_link, ensure_name, has_checkout, identity


def check_repo(workspace, key, repo):
    path = workspace.local / key
    ensure_name(workspace.local, key)
    if not has_checkout(path, repo):
        if not repo.optional:
            raise Problem(
                "missing_checkout", "Preview setup to add this required checkout."
            )
        workspace.report.find(
            "optional_missing",
            "Optional checkout is absent.",
            workspace.slug,
            key,
            "info",
        )
    elif git.dirty(path):
        workspace.report.find(
            "local_edits",
            "Preserve local changes before moving files.",
            workspace.slug,
            key,
            "warning",
        )


def doctor(root, args, report):
    slug = args.slug
    item = {"slug": slug, "status": "blocked"}
    report.projects.append(item)

    def check(path, function, *values):
        try:
            return function(*values)
        except (Problem, OSError) as error:
            report.error(error, slug, path)
        return None

    workspace = check(None, Workspace, root, slug, report)
    if not workspace:
        return
    project = check("shared/project.json", workspace.manifest)
    check("shared/AGENTS.md", workspace.guide)
    if not check(".", identity, workspace.local):
        return
    check(".", workspace.check_parent)
    check("output", identity, workspace.local / "output")
    for name, target in workspace.links():
        check(name, check_link, workspace.local / name, target)
    if project:
        for key, repo in project.repositories.items():
            check(key, check_repo, workspace, key, repo)
    if not report.failed:
        item["status"] = "ready"

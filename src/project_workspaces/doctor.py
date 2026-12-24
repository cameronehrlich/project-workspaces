"""Read-only diagnostics. Check the actual directories independently of their links."""

from . import git
from .manifest import Problem
from .workspace import Workspace, check_link, checkout_revision, ensure_name, identity


def check_repo(workspace, key, repo):
    path = workspace.local / key
    ensure_name(workspace.local, key)
    head = checkout_revision(path, repo)
    if head is None:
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

    return head


def doctor(root, args, report, *, skip_guide=False):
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
    if args.command in ("verify", "report"):
        # Bind verification to the same definition and repository checks as doctor.
        workspace.parents[workspace.shared] = identity(workspace.shared)
        workspace.definition = workspace.definition_state()
    project = check("shared/project.json", workspace.manifest)
    if not skip_guide:
        check("shared/AGENTS.md", workspace.guide)
    if not check(".", identity, workspace.local):
        return
    check(".", workspace.check_parent)
    check("output", identity, workspace.local / "output")
    for name, target in workspace.links():
        check(name, check_link, workspace.local / name, target)
    revisions = {}
    if project:
        for key, repo in project.repositories.items():
            revisions[key] = check(key, check_repo, workspace, key, repo)
    if not report.failed:
        item["status"] = "ready"
        return workspace, project, revisions

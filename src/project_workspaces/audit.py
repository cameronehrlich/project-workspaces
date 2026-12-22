"""Bounded inventory of a local parent, including pre-manifest layouts."""

import stat
from pathlib import Path

from . import git
from .doctor import doctor
from .manifest import Problem, check_slug, normalized, shared_root
from .workspace import ensure_name, identity, inspect

# Look for one extra level of nested source without walking arbitrary trees.
SKIP = {
    "archive",
    "artifacts",
    "assets",
    "build",
    "caches",
    "deriveddata",
    "dist",
    "library",
    "node_modules",
    "output",
    "pods",
    "private",
    "shared",
    "secrets",
    "vendor",
}


def repository(path):
    def query(*args):
        return git.git(
            *args,
            cwd=path,
            code="inventory_unavailable",
            message="Review Git state in this checkout.",
        )

    marker = inspect(path / ".git")
    if not marker:
        return None
    if not (stat.S_ISDIR(marker.st_mode) or stat.S_ISREG(marker.st_mode)):
        raise Problem("not_checkout", "Review the unexpected Git marker.")
    if query("rev-parse", "--show-prefix") != b"\n":
        raise Problem("not_checkout", "Review the Git root.")
    # Include a detached HEAD. An unborn repository has no commit to add.
    head = ["HEAD"] if query("rev-parse", "--revs-only", "HEAD") else []
    return {
        "dirty": git.dirty(path),
        "local_commits": int(
            query("rev-list", "--count", *head, "--branches", "--not", "--remotes")
        ),
        "worktrees": query("worktree", "list", "--porcelain", "-z").count(b"\0\0"),
        "stashes": len(query("stash", "list", "--format=%H").splitlines()),
    }


def inventory(local, item, report):
    slug = item["slug"]
    entries = item["entries"] = {}
    repos = item["repositories"] = {}
    identity(local)
    if dataless(local.lstat()):
        raise Problem("offline_directory", "Make this project available locally first.")

    def warn(code, path, message):
        report.find(code, message, slug, path, "warning")

    def entry(child, info):
        name = child.name
        directory = stat.S_ISDIR(info.st_mode)
        kind = "directory" if directory else "file"
        if stat.S_ISLNK(info.st_mode):
            kind = "link"
        entries[name] = kind
        if directory and dataless(info):
            warn("offline_directory", name, "Review this offline folder separately.")
            return
        if name == "output" and directory:
            # Count immediate names only. An export can still be the only copy.
            children = list(child.iterdir())
            candidates = sorted(
                p.name
                for p in children
                if p.suffix.casefold()
                in {".md", ".py", ".sh", ".zsh", ".swift", ".js", ".ts"}
                and p.name.isprintable()
                and not p.name.startswith(".")
            )
            item["output_candidates"] = candidates
            count = item["output_entries"] = len(children)
            if count:
                warn(
                    "review_output",
                    name,
                    f"Review {count} entries for unique work before cleanup.",
                )
        reserved = {"shared": "link", "AGENTS.md": "link", "output": "directory"}
        if name in reserved and reserved[name] != kind:
            warn("existing_path", name, "Preserve the conflicting path before setup.")
        elif name not in reserved and normalized(name) in {
            "shared",
            "agents.md",
            "output",
        }:
            warn("name_collision", name, "Review the spelling of this reserved path.")

    def scan(path, depth):
        rel = str(path.relative_to(local))
        try:
            stats = repository(path)
            if stats is not None:
                repos[rel] = stats
                if depth != 1:
                    warn(
                        "nonstandard_checkout",
                        rel,
                        "Plan a direct child checkout. Preserve Git history.",
                    )
                if (
                    stats["dirty"]
                    or stats["local_commits"]
                    or stats["stashes"]
                    or stats["worktrees"] > 1
                ):
                    warn(
                        "review_git",
                        rel,
                        "Review edits, local history, stashes and worktrees. Remote refs are cached.",
                    )
                if depth:
                    return
            if depth == 2:
                return
            for child in sorted(path.iterdir()):
                name = child.name
                if name.startswith(".") or not name.isprintable():
                    continue
                info = child.lstat()
                directory = stat.S_ISDIR(info.st_mode)
                if depth == 0:
                    entry(child, info)
                if directory and name.casefold() not in SKIP and not dataless(info):
                    scan(child, depth + 1)
        except (Problem, OSError) as error:
            report.error(error, slug, rel)

    scan(local, 0)


def dataless(info):
    # macOS SF_DATALESS. Some supported Python builds omit the constant.
    return getattr(info, "st_flags", 0) & getattr(stat, "SF_DATALESS", 0x40000000)


def audit(args, report):
    slug = args.slug
    if (
        not slug
        or not slug.isprintable()
        or slug.startswith((".", "-"))
        or any(c in slug for c in "/:\\")
        or slug.casefold() == "library"
    ):
        raise Problem(
            "invalid_name", "Choose one visible local project folder under home."
        )
    local = Path.home().resolve(strict=True) / slug
    ensure_name(local.parent, slug)
    item = {"slug": slug, "status": "blocked"}
    try:
        root = shared_root()
    except Problem as error:
        report.find(error.code, str(error), slug, severity="warning")
        root = None
    if root and (local.is_relative_to(root) or root.is_relative_to(local)):
        raise Problem("overlap", "Keep the workspace separate from the shared root.")
    try:
        check_slug(slug)
    except Problem:
        root = None  # A legacy name may not be a valid manifest slug.
    if root and inspect(root / slug):
        doctor(root, args, report)
        item = report.projects[0]
    else:
        report.projects.append(item)
        report.find(
            "no_definition",
            "Confirm the shared definition before adoption.",
            slug,
            severity="warning",
        )
    inventory(local, item, report)
    item["status"] = "blocked" if report.failed else "inventoried"

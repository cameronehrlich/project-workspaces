"""Plan the complete layout before making any changes."""

import json
import os
import stat
from pathlib import Path

from . import git
from .manifest import Problem, check_slug, load_project, normalized, read_file


def inspect(path):
    """Like lstat, including dangling links, without treating denied access as missing."""
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def identity(path):
    info = inspect(path)
    if info is None or not stat.S_ISDIR(info.st_mode):
        raise Problem(
            "wrong_directory", "Check the directory and any unexpected links."
        )
    return info.st_dev, info.st_ino


def ensure_name(parent, name):
    for existing in os.listdir(parent):
        if existing != name and normalized(existing) == normalized(name):
            raise Problem("name_collision", "Review a case or Unicode naming conflict.")


class Workspace:
    def __init__(self, root, slug, report):
        check_slug(slug)
        self.slug = slug
        self.report = report
        self.local = Path.home().resolve(strict=True) / slug
        self.shared = root / slug
        self.path = None
        self.parents = {}
        self.contents = {}
        self.changed = False
        if self.local.is_relative_to(root) or root.is_relative_to(self.local):
            raise Problem(
                "overlap", "Keep the workspace separate from the shared root."
            )
        if inspect(self.local.parent / ".git") is not None:
            raise Problem("git_parent", "Keep workspaces outside a Git checkout.")
        for folder in (self.shared, self.local):
            self.parents[folder.parent] = identity(folder.parent)
            ensure_name(folder.parent, slug)

    def action(self, kind, path, status="planned", **fields):
        shared = path.is_relative_to(self.shared)
        root = self.shared.parent if shared else self.local.parent
        self.report.actions.append(
            {
                "kind": kind,
                "root": "shared" if shared else "local",
                "path": str(path.relative_to(root)),
                "status": status,
                **fields,
            }
        )

    def directory(self, path, *, new=False):
        self.path = path
        if inspect(path) is None:
            self.action("mkdir", path)
        elif new:
            raise Problem(
                "exists", "Review the existing folder. Use setup for a defined project."
            )
        else:
            self.parents[path] = identity(path)

    def check_parent(self):
        if inspect(self.local / ".git") is not None:
            raise Problem("git_parent", "Use a plain workspace parent outside Git.")
        for name in ("output", "shared", "AGENTS.md"):
            ensure_name(self.local, name)

    def links(self):
        return (("shared", str(self.shared)), ("AGENTS.md", "shared/AGENTS.md"))

    def layout(self, *, new=False):
        self.directory(self.local, new=new)
        if self.local in self.parents:
            self.check_parent()
        self.directory(self.local / "output")
        for name, target in self.links():
            self.path = self.local / name
            if inspect(self.path) is None:
                self.action("link", self.path, target=target)
            elif not self.path.is_symlink() or os.readlink(self.path) != target:
                raise Problem(
                    "link_conflict", "Review the existing path before creating a link."
                )

    def init(self):
        self.directory(self.shared, new=True)
        name = self.slug.replace("-", " ").title()
        manifest = {"version": 1, "slug": self.slug, "name": name, "repositories": {}}
        guide = f"""# {name}

Read paths relative to the local workspace root. Edit the real shared/AGENTS.md
file to preserve the link. Keep durable project material in shared/ and code
and revision-specific instructions in each checkout. Use output/ only for
disposable files you can regenerate. Keep credentials and live data elsewhere.
"""
        for filename, text in (
            ("project.json", json.dumps(manifest, indent=2) + "\n"),
            ("AGENTS.md", guide),
        ):
            path = self.shared / filename
            self.contents[path] = text
            self.action("write", path)
        self.layout(new=True)

    def manifest(self):
        self.path = self.shared / "project.json"
        return load_project(self.shared)

    def guide(self):
        self.path = self.shared / "AGENTS.md"
        identity(self.shared)
        if not read_file(self.path).strip():
            raise Problem(
                "empty_guide", "Add workspace instructions to the shared guide."
            )

    def setup(self, keys):
        project = self.manifest()
        self.guide()
        selected = set(keys)
        if selected.difference(project.repositories):
            raise Problem(
                "unknown_repo", "Choose a local repository key from project.json."
            )
        self.layout()
        for key, repo in project.repositories.items():
            self.path = self.local / key
            if self.local in self.parents:
                ensure_name(self.local, key)
            if inspect(self.path) is not None:
                identity(self.path)
                git.checkout(self.path, repo.repo)
                continue
            status = "skipped" if repo.optional and key not in selected else "planned"
            self.action("clone", self.path, status, repo=repo.repo, branch=repo.branch)
        if self.report.dry_run and any(
            a["kind"] == "clone" and a["status"] == "planned"
            for a in self.report.actions
        ):
            self.report.find(
                "unverified_remote",
                "Remote access and branches have not been checked.",
                self.slug,
                severity="info",
            )

    def apply(self, action):
        root = self.local.parent if action["root"] == "local" else self.shared.parent
        self.path = path = root / action["path"]
        # Anchor exclusive operations to the directory checked during preflight.
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            if (info.st_dev, info.st_ino) != self.parents[path.parent]:
                raise Problem(
                    "changed_parent", "A directory changed. Inspect it before retrying."
                )
            ensure_name(fd, path.name)
            if action["kind"] in ("mkdir", "clone"):
                os.mkdir(path.name, dir_fd=fd)
                self.changed = True
                self.parents[path] = identity(path)
                if action["kind"] == "clone":
                    git.clone(path, action["repo"], action["branch"])
            elif action["kind"] == "link":
                os.symlink(action["target"], path.name, dir_fd=fd)
                self.changed = True
            elif action["kind"] == "write":
                file_fd = os.open(
                    path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd
                )
                self.changed = True
                with os.fdopen(file_fd, "w", encoding="utf-8") as stream:
                    stream.write(self.contents[path])
            else:
                raise ValueError("Unknown action")
        finally:
            os.close(fd)

    def run(self, args):
        if args.command == "init":
            self.init()
        else:
            self.setup(args.repo)
        if not self.report.dry_run:
            for action in self.report.actions:
                if action["status"] != "planned":
                    continue
                try:
                    self.apply(action)
                except (OSError, Problem):
                    action["status"] = "failed"
                    raise
                action["status"] = "done"
        if args.command == "init":
            self.report.find(
                "next_step",
                "After initialization, edit shared/project.json and run project setup "
                + self.slug
                + ".",
                self.slug,
                severity="info",
            )


def provision(root, args, report):
    workspace = None
    item = {"slug": args.slug, "status": "blocked"}
    report.projects.append(item)
    try:
        workspace = Workspace(root, args.slug, report)
        workspace.run(args)
        item["status"] = "planned" if report.dry_run else "ready"
    except (Problem, OSError) as error:
        path = workspace.path if workspace else None
        if isinstance(error, Problem):
            report.find(error.code, str(error), args.slug, path.name if path else None)
        else:
            report.find(
                "filesystem_error",
                "Check permissions and any newly created paths before retrying.",
                args.slug,
                path.name if path else None,
            )
        if workspace and workspace.changed:
            item["status"] = "partial"
        for action in report.actions:
            if action["status"] == "planned":
                action["status"] = "blocked"
        if item["status"] == "partial":
            report.find(
                "recovery",
                "Review partial files. Once the shared definition is complete, "
                "use setup to finish the layout.",
                args.slug,
                severity="info",
            )

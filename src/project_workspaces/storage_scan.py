"""Metadata only. Directory groups are indivisible for selection, never for cloud removal."""

import stat
import time
from dataclasses import dataclass, field
from pathlib import Path

from .manifest import Problem, default_root, normalized
from .workspace import Workspace, check_link, identity, inspect

DATALESS = getattr(stat, "SF_DATALESS", 0x40000000)
WEEK = 7 * 86400
PACKAGES = {
    ".app",
    ".bundle",
    ".band",
    ".logicx",
    ".pages",
    ".numbers",
    ".keynote",
    ".stitchit",
    ".xcassets",
    ".xcodeproj",
    ".photoslibrary",
    ".dsym",
    ".rtfd",
    ".xcarchive",
}
RESTRICTED = {
    ".key",
    ".pem",
    ".p8",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    ".mobileprovision",
    ".provisionprofile",
    ".sqlite",
    ".db",
}


def stamp(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
        getattr(info, "st_flags", 0),
    )


def check(condition):
    if not condition:
        raise Problem(
            "storage_changed",
            "Workspace, policy or files changed. Review a fresh plan.",
        )


def layout(root, slug, report):
    ws = Workspace(root, slug, report)
    for p in (ws.shared, ws.local, ws.local / "output"):
        ws.parents[p] = identity(p)
        check(p.resolve(strict=True) == p and not p.is_mount())
        if inspect(p / ".git") is not None:
            raise Problem(
                "checkout", "Keep checkouts separate from shared storage and output."
            )
    state = ws.local.parent / ".project-storage"
    check(not root.is_relative_to(state) and not state.is_relative_to(root))
    ws.check_parent()
    for name, target in ws.links():
        check_link(ws.local / name, target)
    for name in ("project.json", "AGENTS.md"):
        info = (ws.shared / name).lstat()
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_flags", 0) & DATALESS:
            raise Problem(
                "offline_essential",
                "Download project.json and AGENTS.md before cleanup.",
            )
    project = ws.existing_project()
    ws.guide()
    return ws, project


def descendants(path, base):
    return path == base or path.startswith(base + "/")


def inbound(ws, project):
    """Look for compatibility links, without reading checkouts or following linked trees."""
    targets = set()
    skip = set(project.repositories) | {
        "shared",
        "AGENTS.md",
        "node_modules",
        "build",
        "dist",
    }

    def visit(folder):
        for p in folder.iterdir():
            if (
                (folder == ws.local and p.name in skip)
                or p.name.startswith(".")
                and not p.is_symlink()
            ):
                continue
            if p.is_symlink():
                try:
                    targets.add(p.resolve())
                except RuntimeError:
                    raise Problem(
                        "link_cycle", "Review cyclic workspace links."
                    ) from None
            elif (
                p.is_dir()
                and not getattr(p.lstat(), "st_flags", 0) & DATALESS
                and p.suffix.lower() not in PACKAGES
                and inspect(p / ".git") is None
                and p.name not in {"node_modules", "build", "dist"}
                and not p.is_mount()
            ):
                visit(p)

    visit(ws.local)
    return targets


@dataclass
class Group:
    path: Path
    name: str
    kind: str
    members: dict = field(default_factory=dict)
    local: int = 0
    logical: int = 0
    offline: int = 0
    files: int = 0
    latest: float = 0
    reason: str = ""
    partial: bool = False
    hints: set = field(default_factory=set)

    def block(self, why):
        self.reason = self.reason or why

    def summary(self):
        return {
            "path": self.name,
            "kind": self.kind,
            "files": self.files,
            "partial": self.partial,
            "review_hints": sorted(self.hints),
            "latest_mtime": self.latest or None,
            "local_bytes": self.local,
            "logical_bytes": self.logical,
            "cloud_only_bytes": self.offline,
            "reason": self.reason or "eligible",
        }


def protected_path(p):
    return p.suffix.lower() in RESTRICTED or normalized(p.name) in {
        "restricted",
        "credentials",
        "secrets",
        "private",
    }


def scan_group(g, seen, targets, protected, device):
    if any(p.is_relative_to(g.path) or g.path.is_relative_to(p) for p in targets):
        g.block("linked dependency")
    if any(
        descendants(normalized(k), normalized(g.name))
        or descendants(normalized(g.name), normalized(k))
        for k in protected
    ):
        g.block("keep rule")

    def visit(p):
        info = p.lstat()
        g.members[p] = stamp(info)
        if g.kind == "output" and (
            p.suffix.lower() in {".patch", ".diff", ".py", ".sh", ".js", ".dsym"}
            or p.name == "mapping.txt"
        ):
            g.hints.add(p.suffix.lower() or p.name)
        if info.st_dev != device or stat.S_ISLNK(info.st_mode) or p.is_mount():
            g.partial = True
            g.block("link or mount")
            return
        if not p.name.isprintable() or p.name.startswith(".") and p.name != ".DS_Store":
            g.partial = True
            g.block("hidden or unsafe entry")
            return
        suffix = p.suffix.lower()
        if protected_path(p):
            g.block("protected material")
        if stat.S_ISDIR(info.st_mode):
            if getattr(info, "st_flags", 0) & DATALESS:
                g.partial = True
                g.block("offline directory")
                return
            if suffix in PACKAGES or inspect(p / ".git") is not None:
                g.partial = True
                g.block("package or checkout")
                return
            for child in sorted(p.iterdir()):
                visit(child)
            return
        if not stat.S_ISREG(info.st_mode):
            g.block("special file")
            return
        if p.name == ".DS_Store" and g.kind != "output":
            return
        if info.st_nlink != 1:
            g.block("hard link")
        file_id = (info.st_dev, info.st_ino)
        if file_id in seen:
            return
        seen.add(file_id)
        g.files += 1
        g.logical += info.st_size
        g.latest = max(g.latest, info.st_mtime)
        if getattr(info, "st_flags", 0) & DATALESS:
            g.offline += info.st_size
            if g.kind == "output":
                g.block("cloud-backed output")
        else:
            g.local += info.st_blocks * 512

    visit(g.path)


def groups(ws, project, report, mode=None):
    shared = ws.shared
    policy = project.storage
    targets = inbound(ws, project)
    seen = set()
    native = shared.parent == default_root()
    output = ws.local / "output"
    all_groups = []

    def add(p, kind, reason="", name=None):
        g = Group(p, name or str(p.relative_to(shared)), kind, reason=reason)
        scan_group(
            g,
            seen,
            targets,
            policy.keep if kind != "output" else (),
            (output if kind == "output" else shared).stat().st_dev,
        )
        if kind in ("assets", "archive"):
            if not native:
                g.block("unsupported provider")
            if not g.local:
                g.block("no resident data")
            if g.latest > time.time() - WEEK:
                g.block("changed in last seven days")
        if kind == "keep" and g.offline:
            report.find(
                "offline_essential",
                "Use Download Now for offline access.",
                ws.slug,
                g.name,
                "warning",
            )
        all_groups.append(g)

    if mode != "cloud":
        for p in sorted(output.iterdir()):
            add(p, "output", name=p.name)
        if mode == "output":
            return all_groups
    found = set()

    def walk(p, approved=False):
        name = p.relative_to(shared).as_posix()
        found.add(name)
        approved = approved or name in policy.on_demand
        # Only split groups at explicit policy boundaries and at common batch boundaries.
        if (
            (
                name in ("archive", "assets", "assets/marketing", "archive/artifacts")
                or any(
                    descendants(rule, name) and rule != name
                    for rule in policy.on_demand + policy.keep
                )
            )
            and name not in policy.keep
            and stat.S_ISDIR(p.lstat().st_mode)
            and p.suffix.lower() not in PACKAGES
            and not p.is_mount()
            and not getattr(p.lstat(), "st_flags", 0) & DATALESS
            and inspect(p / ".git") is None
            and not protected_path(p)
            and not p.name.startswith(".")
            and p.name.isprintable()
        ):
            for child in sorted(p.iterdir()):
                walk(child, approved)
        elif name in policy.keep or protected_path(p):
            add(p, "keep", "keep rule")
        elif name.startswith("archive/"):
            add(p, "archive")
        elif approved:
            add(p, "assets")
        else:
            add(p, "review", "unclassified assets")

    for p in sorted(shared.iterdir()):
        if p.name in ("assets", "archive"):
            walk(p)
        elif p.name in ("AGENTS.md", "project.json", "docs", "skills"):
            add(p, "keep", "essential")
        else:
            add(p, "review", "unclassified")
    for key in policy.keep + policy.on_demand:
        if key not in found and not any(shared / key in g.members for g in all_groups):
            report.find(
                "unmatched_rule",
                "No matching visible group. Check the storage rule.",
                ws.slug,
                key,
                "warning",
            )
    return all_groups

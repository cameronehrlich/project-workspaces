"""Read-only restore checks. Keep private names, file contents and raw errors out of reports."""

import os
import re
import stat
import subprocess
from argparse import Namespace
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
from pathlib import Path

from . import git, storage_ops
from .audit import dataless, repository
from .doctor import doctor
from .manifest import Problem, check_slug, default_root, load_project, read_file
from .report import Report
from .storage_scan import PACKAGES, RESTRICTED, stamp
from .workspace import identity, inspect

# Strong filename hints only. A generic JSON file might be almost anything.
PATTERNS = [
    ".env",
    ".env.*",
    "*service*account*.json",
    "*credentials*.json",
    "client_secret*.json",
    "*-firebase-adminsdk-*.json",
    "AuthKey_*.p8",
    "id_ed25519",
    "id_rsa",
] + ["*" + s for s in sorted(RESTRICTED - {".sqlite", ".db"})]


def sensitive(name):
    name = name.lower()
    return not name.endswith((".example", ".sample", ".template")) and any(
        fnmatchcase(name, p.lower()) for p in PATTERNS
    )


def remote_refs(repo):
    """Only query a validated repository name. Never use the checkout's URL or helpers."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="ssh",
        GIT_SSH_COMMAND="/usr/bin/ssh -o BatchMode=yes -o StrictHostKeyChecking=yes "
        "-o UpdateHostKeys=no -o AddKeysToAgent=no -o ForwardAgent=no -o ConnectTimeout=8",
    )
    if "ssh" not in os.getenv("GIT_ALLOW_PROTOCOL", "ssh").split(":"):
        return None
    try:
        result = subprocess.run(
            [
                "git",
                "ls-remote",
                "--symref",
                "--",
                git.remote(repo, False),
                "HEAD",
                "refs/heads/*",
            ],
            env=env,
            cwd="/",
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=20,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    refs = {}
    for line in result.stdout.splitlines():
        sha, _, name = line.partition(b"\t")
        if re.fullmatch(b"[0-9a-f]{40,64}", sha):
            refs[name] = sha
    return refs


def check_repository(path, spec, head, refs, report, slug):
    def warn(code, message):
        report.find(code, message, slug, path.name, "warning")

    start = b"refs/heads/" + spec.branch.encode() if spec.branch else b"HEAD"
    if refs is None:
        warn("remote_unknown", "Git SSH access or branch state unverified.")
    elif start not in refs:
        report.find(
            "missing_branch",
            "Check the starting branch on the remote.",
            slug,
            path.name,
        )
    if not head:
        return
    stats = repository(path)
    if not stats:
        raise Problem("checkout_changed", "Recheck the checkout.")
    if stats["stashes"]:
        warn(
            "stashes",
            f"{stats['stashes']} local stashes. Review before losing this Mac.",
        )
    if stats["worktrees"] > 1:
        warn(
            "worktrees",
            f"{stats['worktrees'] - 1} additional worktrees. Check their edits separately.",
        )
    if stats["local_commits"]:
        warn(
            "local_history",
            f"{stats['local_commits']} commits outside cached remote refs across local branches. Check for squash merges.",
        )
    if refs and start in refs and head.encode() != refs[start]:
        if head.encode() in refs.values():
            warn(
                "different_branch",
                "This commit is published on another branch. Setup selects a different revision.",
            )
        else:
            warn(
                "revision_differs",
                "The remote starting revision differs. Check for incoming or unpublished changes.",
            )
    names = git.git(
        "ls-files",
        "--cached",
        "--others",
        "-z",
        "--",
        *(":(icase)" + pat for pat in PATTERNS),
        cwd=path,
        code="inventory_unavailable",
        message="Check local credential placement.",
    )
    count = sum(
        sensitive(os.fsdecode(p).rsplit("/", 1)[-1]) for p in names.split(b"\0") if p
    )
    if count:
        warn(
            "credential_hint",
            f"{count} possible credential or signing files in checkout. Review locally.",
        )


def link_ok(p, roots):
    try:
        target = p.resolve(strict=True)
    except (RuntimeError, OSError):
        return False
    return any(target.is_relative_to(root) for root in roots)


def shared_files(base, counts, packages=None):
    """Inventory names and metadata. Never follow links or enter opaque packages."""
    files = []

    def visit(folder):
        for p in folder.iterdir():
            if p.name in (".DS_Store", ".localized", "Icon\r"):
                continue
            info = p.lstat()
            private = p.is_relative_to(base / "private")
            if stat.S_ISLNK(info.st_mode):
                if private or os.path.isabs(os.readlink(p)) or not link_ok(p, [base]):
                    counts["unsafe_links"] += 1
            elif stat.S_ISDIR(info.st_mode):
                if p.name.casefold() == ".git":
                    counts["synced_git"] += 1
                elif dataless(info) or p.suffix.lower() in PACKAGES or p.is_mount():
                    counts["unmeasured"] += 1
                    if (
                        packages is not None
                        and p.suffix.lower() in PACKAGES
                        and not p.is_mount()
                    ):
                        packages.append((p, stamp(info)))
                else:
                    visit(p)
            elif stat.S_ISREG(info.st_mode):
                if p.name.casefold() == ".git":
                    counts["synced_git"] += 1
                files.append((p, stamp(info)))
                if not private and sensitive(p.name):
                    counts["credential_hint"] += 1
                if dataless(info) and (
                    private or p.relative_to(base).parts[0] in ("docs", "skills")
                ):
                    counts["offline_essential"] += 1
            else:
                counts["unmeasured"] += 1

    visit(base)
    return files


def local_entries(local, shared, project, counts):
    allowed = {"AGENTS.md", "shared", "output", ".DS_Store", *project.repositories}
    for p in local.iterdir():
        if p.name in allowed:
            continue
        if p.is_symlink():
            if not link_ok(p, [local, shared]):
                counts["unsafe_links"] += 1
        elif sensitive(p.name):
            counts["credential_hint"] += 1
        else:
            counts["unexpected"] += 1


HINTS = {
    "credential_hint": "possible credential or signing files outside shared/private. Review locally.",
    "unsafe_links": "broken, external or nonportable links. Verify their targets.",
    "unexpected": "extra local entries. Check for durable work or compatibility paths.",
    "synced_git": "Git markers inside shared storage. Review placement.",
    "unmeasured": "opaque packages, offline directories or special items. Verify separately.",
    "offline_essential": "guide, skill or private files available only online. Review offline needs.",
}


def examine(root, slug, report, files, local_present, packages=None):
    shared = root / slug
    local = Path.home().resolve() / slug
    identity(shared)
    if dataless(shared.lstat()):
        raise Problem("offline_directory", "Make the shared folder available first.")
    counts = Counter()
    files.extend(shared_files(shared, counts, packages))
    for code, n in counts.items():
        report.find(code, f"{n} {HINTS[code]}", slug, "shared", "warning")
    offline = set()
    for name in ("project.json", "AGENTS.md"):
        entry = inspect(shared / name)
        if entry and dataless(entry):
            offline.add(name)
            report.find(
                "offline_definition",
                "Cloud-only file. Check its contents on a Mac with a local copy.",
                slug,
                name,
                "warning",
            )
    if "project.json" in offline:
        return
    skip_guide = "AGENTS.md" in offline
    if local_present:
        result = doctor(
            root,
            Namespace(command="recovery", slug=slug),
            report,
            skip_guide=skip_guide,
        )
        if not result:
            return
        _, project, heads = result
        counts.clear()
        local_entries(local, shared, project, counts)
        for code, n in counts.items():
            report.find(code, f"{n} {HINTS[code]}", slug, ".", "warning")
    else:
        project = load_project(shared)
        heads = {}
    guide = "" if skip_guide else read_file(shared / "AGENTS.md")
    if not skip_guide and not guide.strip():
        raise Problem("empty_guide", "Restore the shared guide.")
    if re.search(r"/Users/[^/\s]+/", guide):
        report.find(
            "machine_path",
            "Review absolute home paths in the shared guide.",
            slug,
            severity="warning",
        )
    return project, heads


def recovery(root, args, report, *, observe=None):
    if args.all:
        slugs = [
            p.name
            for p in sorted(root.iterdir())
            if not p.name.startswith(".") and not stat.S_ISREG(p.lstat().st_mode)
        ]
    else:
        slugs = [args.slug]
    required = {}
    groups = []
    packages = {}
    for slug in slugs:
        sub = Report("recovery")
        files = []
        local_present = False
        inspected = None
        try:
            check_slug(slug)
            local_present = inspect(Path.home() / slug) is not None
            packages[slug] = [] if observe is not None else None
            inspected = examine(root, slug, sub, files, local_present, packages[slug])
            if inspected:
                project, heads = inspected
                for key, spec in project.repositories.items():
                    if not spec.optional or heads.get(key):
                        required[spec.repo] = None
        except (Problem, OSError) as exc:
            sub.error(exc, slug)
        groups.append((slug, sub, files, local_present, inspected))
    # Only validated repository names reach this bounded, read-only batch.
    remotes = required
    if required and not args.offline:
        with ThreadPoolExecutor(max_workers=3) as pool:
            remotes = dict(zip(required, pool.map(remote_refs, required), strict=True))
    # One native run for the whole portfolio. Do not use cleanup previews.
    batch = [
        item for s, _, files, _, _ in groups for item in files + (packages.get(s) or [])
    ]
    states = (
        storage_ops.apple(batch, uploads=True)
        if batch and root == default_root()
        else []
    )
    if len(states) != len(batch):
        states = ["unknown"] * len(batch)
    pos = 0
    for slug, sub, files, local_present, inspected in groups:
        if inspected:
            project, heads = inspected
            for key, spec in project.repositories.items():
                if spec.optional and not heads.get(key):
                    continue
                try:
                    check_repository(
                        Path.home().resolve() / slug / key,
                        spec,
                        heads.get(key),
                        remotes[spec.repo],
                        sub,
                        slug,
                    )
                except (Problem, OSError) as exc:
                    sub.error(exc, slug, key)
        size = len(files)
        results = states[pos : pos + size]
        cloud = Counter(results)
        pos += size
        package_rows = packages.get(slug) or []
        package_states = states[pos : pos + len(package_rows)]
        pos += len(package_rows)
        for code, description in (
            ("conflict", "iCloud conflicts"),
            ("error", "iCloud errors"),
            ("pending", "uploads pending"),
        ):
            if cloud[code]:
                sub.find(
                    "cloud_" + code,
                    f"{cloud[code]} {description}. Verify in Finder.",
                    slug,
                    severity="warning" if code == "pending" else "error",
                )
        unknown = size - sum(cloud[k] for k in ("ok", "conflict", "error", "pending"))
        if unknown:
            sub.find(
                "upload_unknown",
                f"{unknown} files without confirmed iCloud state. Verify the provider.",
                slug,
                severity="warning",
            )
        warnings = {f["code"] for f in sub.findings if f["severity"] == "warning"}
        if sub.failed:
            status = "blocked"
        elif warnings & {
            "upload_unknown",
            "remote_unknown",
            "offline_definition",
            "unmeasured",
        }:
            status = "unknown"
        elif warnings:
            status = "review"
        elif local_present:
            status = "checked"
        else:
            status = "available"
        report.projects.append(
            {
                "slug": slug,
                "status": status,
                "local": local_present,
                "files_checked": size,
                "uploaded": cloud["ok"],
            }
        )
        report.findings.extend(sub.findings)
        if observe is not None:
            observe(
                report.projects[-1],
                inspected,
                remotes,
                files,
                results,
                package_rows,
                package_states,
            )


def show_recovery(report):
    counts = Counter(p["status"] for p in report.projects)
    for p in report.projects:
        issues = [
            f
            for f in report.findings
            if f.get("slug") == p["slug"] and f["severity"] != "info"
        ]
        if issues:
            print(
                p["slug"] if p["slug"].isprintable() else "<invalid name>", p["status"]
            )
            for f in issues:
                print(
                    "  " + (f["path"] + " — " if f.get("path") else "") + f["message"]
                )
    print(
        f"{len(report.projects)} projects · "
        + ", ".join(f"{n} {s}" for s, n in sorted(counts.items()))
    )
    print(
        "Keychain access, ignored data and independent backups require separate verification."
    )

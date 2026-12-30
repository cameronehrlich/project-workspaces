"""Compare independently captured local evidence. Peer data never selects paths."""

import hashlib
import json
import os
import re
import stat
import sys
from contextlib import ExitStack
from datetime import UTC, datetime

from .audit import dataless, inventory
from .doctor import doctor
from .manifest import Problem, normalized, unique_object

MAX_RECEIPT = 1024 * 1024


def file_hash(folder, name):
    # Each component is opened relative to a verified directory, even during a swap.
    with ExitStack() as stack:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        parent = os.open(folder, flags | os.O_DIRECTORY)
        stack.callback(os.close, parent)
        *directories, leaf = name.split("/")
        for directory in directories:
            parent = os.open(directory, flags | os.O_DIRECTORY, dir_fd=parent)
            stack.callback(os.close, parent)
        before = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or dataless(before):
            raise Problem("file_unavailable", "Choose a downloaded regular file.")
        with os.fdopen(os.open(leaf, flags, dir_fd=parent), "rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            after = os.fstat(stream.fileno())
        latest = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        if (
            not os.path.samestat(before, after)
            or not os.path.samestat(after, latest)
            or before.st_mtime_ns != latest.st_mtime_ns
            or before.st_size != latest.st_size
        ):
            raise Problem(
                "changed_file", "Retry after the selected file stops changing."
            )
        return digest


def selections(files):
    names = ["project.json", "AGENTS.md"]
    seen = set()
    for name in files:
        parts = name.split("/")
        if (
            len(parts) < 2
            or parts[0] != "docs"
            or not name.isprintable()
            or any(not p or p.startswith(".") or ":" in p or "\\" in p for p in parts)
            or normalized(name) in seen
        ):
            raise Problem(
                "invalid_selection", "Select distinct regular files below docs/."
            )
        seen.add(normalized(name))
        names.append(name)
    return names


def receipt(source, command, slug=None):
    """Read bounded JSON from an explicit local file or a trusted transport."""
    try:
        if source == "-":
            raw = sys.stdin.read(MAX_RECEIPT + 1)
        else:
            fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise ValueError
                raw = stream.read(MAX_RECEIPT + 1)
        if len(raw) <= MAX_RECEIPT:
            data = json.loads(raw, object_pairs_hook=unique_object)
            if (
                isinstance(data, dict)
                and type(data.get("schema_version")) is int
                and data["schema_version"] == 1
                and data.get("command") == command
                and isinstance(data.get("projects"), list)
            ):
                if command == "portfolio" and slug is None:
                    return data["projects"]
                if len(data["projects"]) != 1:
                    raise ValueError
                item = data["projects"][0]
                if isinstance(item, dict) and item.get("slug") == slug:
                    return item
    except (Problem, OSError, ValueError, RecursionError):
        pass
    raise Problem(
        "invalid_receipt",
        f"Supply a successful project {command} JSON result for this project.",
    )


def compare(item, source, project, report):
    slug = item["slug"]
    peer = receipt(source, "verify", slug)
    if (
        peer.get("status") != "captured"
        or not isinstance(peer.get("captured_at"), str)
        or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00", peer["captured_at"]
        )
        or type(peer.get("dirty")) is not bool
        or not isinstance(peer.get("files"), dict)
        or not isinstance(peer.get("revisions"), dict)
    ):
        raise Problem("invalid_receipt", "Capture a fresh reference without --against.")
    for name, head in peer["revisions"].items():
        if (
            head is None
            and name in project.repositories
            and project.repositories[name].optional
        ):
            continue
        if not isinstance(head, str) or not re.fullmatch(
            r"[a-f0-9]{40}(?:[a-f0-9]{24})?", head
        ):
            raise Problem(
                "invalid_receipt",
                "Check the required checkout revisions in the reference.",
            )
    item["reference_at"] = peer["captured_at"]
    for key, code in (("files", "file_mismatch"), ("revisions", "revision_mismatch")):
        if peer[key].keys() != item[key].keys():
            report.find(
                "selection_mismatch", f"Compare the same {key} on both Macs.", slug
            )
        for name, value in item[key].items():
            if name not in peer[key]:
                continue
            other = peer[key][name]
            if key == "revisions" and (other is None or value is None):
                if other != value:
                    report.find(
                        "optional_skipped",
                        "Optional checkout present on one Mac only.",
                        slug,
                        name,
                        "info",
                    )
            elif other != value:
                message = "The local file differs from the reference."
                if key == "revisions":
                    message = f"Local commit {value[:12]} differs from reference {other[:12]}."
                report.find(code, message, slug, name)
    if peer.get("dirty"):
        report.find(
            "reference_edits",
            "The reference has edits outside the commit comparison.",
            slug,
            severity="warning",
        )


def record_migration(item, args, report):
    item["notes"] = {
        "moved": args.moved,
        "retained": args.retained,
        "exceptions": args.exception,
        "rollback": args.rollback,
    }
    if args.before:
        prior = receipt(args.before, "audit", args.slug)
        old = prior.get("entries")
        if (
            prior.get("status") != "inventoried"
            or not isinstance(old, dict)
            or any(
                not key.isprintable()
                or "/" in key
                or value not in ("file", "directory", "link")
                for key, value in old.items()
            )
        ):
            raise Problem("invalid_receipt", "Use a successful pre-migration audit.")
        new = item["entries"]
        item["changes"] = {
            "added": sorted(new.keys() - old.keys()),
            "removed": sorted(old.keys() - new.keys()),
            "changed_kind": sorted(
                k for k in new.keys() & old.keys() if old[k] != new[k]
            ),
        }
    if not args.against:
        report.find(
            "delivery_unverified",
            "No reference supplied. Delivery remains unverified.",
            args.slug,
            severity="warning",
        )


def verify(root, args, report):
    names = selections(args.file)
    checked = doctor(root, args, report)
    if not checked:
        return
    workspace, project, revisions = checked
    item = report.projects[0]
    item["status"] = "blocked"
    item["captured_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    item["dirty"] = any(f["code"] == "local_edits" for f in report.findings)
    item["files"] = {}
    for name in names:
        try:
            item["files"][name] = file_hash(workspace.shared, name)
        except (OSError, Problem) as error:
            report.error(error, args.slug, name)
    item["revisions"] = revisions
    workspace.check_definition()
    if args.command == "report":
        inventory(workspace.local, item, report)
        record_migration(item, args, report)
    if args.against:
        compare(item, args.against, project, report)
    if not report.failed:
        item["status"] = "matched" if args.against else "captured"

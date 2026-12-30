"""A read-only portfolio capture. Peer evidence never chooses paths or commands."""

import hashlib
import os
import re
import subprocess
import sys
from argparse import Namespace
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from . import git
from .manifest import Problem, check_slug, valid_key
from .recovery import recovery, sensitive
from .storage_scan import stamp
from .verify import file_hash, receipt
from .workspace import identity


def time_machine():
    """A configured destination alone does not establish any file's recoverability."""
    if sys.platform != "darwin":
        return "unknown"
    try:
        result = subprocess.run(
            ["/usr/bin/tmutil", "destinationinfo"],
            check=False,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=8,
            env={"LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if result.returncode == 0:
        if b"no destinations configured" in result.stdout.lower():
            return "unconfigured"
        if re.search(rb"(?m)^ID\s*:", result.stdout):
            return "configured"
    return "unknown"


def history(path, head, spec, refs):
    """Compare with the declared starting tip using only the local object database."""
    result = {"head": head, "relation": "unknown"}
    if not head:
        return dict(result, relation="absent")
    start = b"refs/heads/" + spec.branch.encode() if spec.branch else b"HEAD"
    if not refs or start not in refs:
        return result
    tip = refs[start].decode("ascii")
    result.update(start=tip, published_tip=head.encode() in refs.values())
    if head == tip:
        return dict(result, relation="current", ahead=0, behind=0)

    def query(*args):
        return git.git(
            *args, cwd=path, code="history_unknown", message="Check local history."
        ).strip()

    try:
        if query("rev-parse", "--is-shallow-repository") != b"false":
            return result
        ahead, behind = map(
            int,
            query("rev-list", "--left-right", "--count", head + "..." + tip).split(),
        )
        relation = "diverged" if ahead and behind else "ahead" if ahead else "behind"
        result.update(relation=relation, ahead=ahead, behind=behind)
        result["same_tree"] = query("rev-parse", head + "^{tree}") == query(
            "rev-parse", tip + "^{tree}"
        )
    except Problem:
        # ls-remote does not install missing commits. Never fetch to improve a label.
        pass
    return result


def declarations(entries):
    labels = {}
    for entry in entries:
        slug, _, name = entry.partition("=")
        check_slug(slug)
        parts = name.split("/")
        if not (len(parts) == 1 or (len(parts) == 2 and parts[0] == slug)) or not all(
            valid_key(p) for p in parts
        ):
            raise Problem(
                "usage", "Use SLUG=folder or SLUG=slug/checkout for a local runtime."
            )
        labels.setdefault(slug, set()).add(name)
    return labels


def runtime_present(name):
    folder = Path.home()
    try:
        for part in name.split("/"):
            folder /= part
            identity(folder)
        return True
    except (Problem, OSError):
        return False


def inventory(base, files, states):
    # Aggregate names and sizes for comparison. Never digest private contents.
    paths = []
    issues = []
    for (path, info), state in zip(files, states, strict=True):
        rel = path.relative_to(base)
        paths.append((os.fsencode(rel), info[3]))
        if state in ("conflict", "pending", "error"):
            safe = rel.parts[0] == "docs" and all(
                p.isprintable()
                and not p.startswith(".")
                and not sensitive(p)
                and p.casefold() not in {"private", "secrets", "credentials"}
                for p in rel.parts
            )
            issues.append({"state": state, "path": str(rel) if safe else "<redacted>"})
    digest = hashlib.sha256()
    for path, size in sorted(paths):
        digest.update(path + b"\0" + str(size).encode() + b"\0")
    return digest.hexdigest(), issues


def stable_definition(shared, files):
    before = {p.name: info for p, info in files if p.parent == shared}
    result = {}
    for name in ("AGENTS.md", "project.json"):
        result[name] = file_hash(shared, name)
        if stamp((shared / name).lstat()) != before.get(name):
            raise Problem(
                "definition_changed",
                "Definition changed during the scan. Capture again.",
            )
    return result


def peer_projects(source):
    result = {}
    for item in receipt(source, "portfolio"):
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str):
            raise Problem("invalid_receipt", "Expected a portfolio receipt.")
        slug = item["slug"]
        check_slug(slug)
        if (
            slug in result
            or not isinstance(item.get("capture"), str)
            or not re.fullmatch(
                r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", item["capture"]
            )
            or not isinstance(item.get("local"), bool)
            or item.get("status")
            not in ("checked", "available", "unknown", "review", "blocked")
        ):
            raise Problem(
                "invalid_receipt",
                "Check capture dates, statuses and duplicate projects.",
            )
        try:
            datetime.fromisoformat(item["capture"])
        except ValueError:
            raise Problem(
                "invalid_receipt", "Invalid portfolio capture time."
            ) from None
        if item.get("definition") and (
            not isinstance(item.get("optional_heads"), dict)
            or not isinstance(item.get("required_heads"), dict)
            or not isinstance(item.get("definition"), dict)
            or not isinstance(item.get("name_size_digest"), str)
        ):
            raise Problem("invalid_receipt", "Incomplete portfolio receipt.")
        result[slug] = item
    return result


def compare(item, peer, report):
    slug = item["slug"]
    if peer is None:
        item["comparison"] = "missing_peer"
        report.find("missing_peer", "Project absent from peer receipt.", slug)
        return
    item["peer_capture"] = peer["capture"]
    if (
        not item.get("definition")
        or not peer.get("definition")
        or not item["local"]
        or peer.get("local") is not True
    ):
        item["comparison"] = "incomplete"
        report.find("incomplete_peer", "Cannot compare both local layouts.", slug)
        return
    differences = []
    for field in ("definition", "name_size_digest", "required_heads"):
        if item[field] != peer.get(field):
            differences.append(field)
    item["comparison"] = "different" if differences else "matched"
    item["differences"] = differences
    item["peer_status"] = peer["status"]
    if differences:
        report.find("peer_differs", "Compare " + ", ".join(differences) + ".", slug)
    if peer["status"] == "blocked":
        report.find(
            "blocked_peer", "Peer reported errors. Review its own receipt.", slug
        )
    # Optional checkouts matter when present on both hosts.
    optional = peer["optional_heads"]
    for key, head in item["optional_heads"].items():
        if head and optional.get(key) and head != optional[key]:
            report.find(
                "optional_differs",
                "Optional checkout revisions differ.",
                slug,
                key,
                "warning",
            )
            differences.append("optional_heads")
            item["comparison"] = "different"
            break


def portfolio(root, args, report):
    from .portfolio_storage import summarize

    peer = peer_projects(args.against) if args.against else None
    labels = declarations(args.runtime)
    capture = datetime.now(UTC).isoformat(timespec="seconds")
    tm = time_machine()
    report.find(
        "time_machine_" + tm,
        f"Time Machine {tm}. Independent restore coverage unverified.",
        severity="info" if tm == "configured" else "warning",
    )

    def observe(item, inspected, remotes, files, states, packages, package_states):
        slug = item["slug"]
        item["capture"] = capture
        item["layout"] = (
            "absent" if not item["local"] else "ready" if inspected else "unverified"
        )
        item["runtimes"] = {
            name: runtime_present(name) for name in sorted(labels.pop(slug, ()))
        }
        if False in item["runtimes"].values():
            report.find(
                "runtime_missing",
                "Check declared local runtime folders.",
                slug,
                severity="warning",
            )
        shared = root / slug
        item["name_size_digest"], item["cloud_issues"] = inventory(
            shared, files, states
        )
        item["package_states"] = dict(Counter(package_states))
        if packages:
            _, issues = inventory(shared, packages, package_states)
            item["cloud_issues"].extend(issues)
            if issues:
                report.find(
                    "package_issue",
                    "Check iCloud package transfers.",
                    slug,
                    severity="error"
                    if any(s in ("conflict", "error") for s in package_states)
                    else "warning",
                )
        if inspected and item["local"]:
            project, heads = inspected
            try:
                item["git"] = {
                    key: history(
                        Path.home() / slug / key,
                        heads.get(key),
                        spec,
                        remotes.get(spec.repo),
                    )
                    for key, spec in project.repositories.items()
                }
                for kind, optional in (
                    ("required_heads", False),
                    ("optional_heads", True),
                ):
                    item[kind] = {
                        k: heads[k]
                        for k, spec in project.repositories.items()
                        if spec.optional == optional
                    }
                item["definition"] = stable_definition(shared, files)
                item["space"] = summarize(root, slug, report)
                if item["space"]["partial"] or item["space"]["cloud_unknown_groups"]:
                    report.find(
                        "incomplete_storage",
                        "Verify storage and provider gaps.",
                        slug,
                        severity="warning",
                    )
                if item["space"]["output_groups"]:
                    report.find(
                        "output_review",
                        "Identify writers and a regeneration path before cleanup.",
                        slug,
                        severity="warning",
                    )
            except (OSError, Problem) as exc:
                report.error(exc, slug)
        if peer is not None:
            compare(item, peer.pop(slug, None), report)
        findings = [f for f in report.findings if f.get("slug") == slug]
        if any(f["severity"] == "error" for f in findings):
            item["status"] = "blocked"
        elif item["status"] == "checked" and any(
            f["severity"] == "warning" for f in findings
        ):
            item["status"] = "review"

    recovery(root, Namespace(all=True, offline=args.offline), report, observe=observe)
    for slug in sorted(labels):
        report.find(
            "runtime_unknown_project", "No such local project definition.", slug
        )
    for slug in sorted(peer or {}):
        report.find("missing_local", "Project present only in peer receipt.", slug)


def show_portfolio(report):
    totals = Counter()
    for item in report.projects:
        space = item.get("space", {})
        counts = Counter(r["relation"] for r in item.get("git", {}).values())
        notices = sorted(
            {
                f["code"]
                for f in report.findings
                if f.get("slug") == item["slug"] and f["severity"] != "info"
            }
        )
        print(
            item["slug"] if item["slug"].isprintable() else "<invalid name>",
            item["status"],
            item.get("comparison", ""),
            ", ".join(f"{n} {k}" for k, n in counts.items()),
            " ".join(notices),
        )
        for k in (
            "eligible_bytes",
            "output_bytes",
            "extra_asset_bytes",
            "flagged_output_bytes",
        ):
            totals[k] += space.get(k, 0)
        for key, record in item.get("git", {}).items():
            if record["relation"] not in ("current", "absent"):
                print(
                    " ",
                    key,
                    record["relation"],
                    "at",
                    record["head"][:10],
                    "published tip" if record.get("published_tip") else "",
                    "same tree" if record.get("same_tree") else "",
                )
        for issue in item.get("cloud_issues", []):
            print(" ", issue["state"], issue["path"])
    for f in report.findings:
        if not f.get("slug") or f["code"] in (
            "missing_local",
            "runtime_unknown_project",
        ):
            print(f.get("slug", ""), f["message"])
    print(
        f"Measured eligible downloads {totals['eligible_bytes']:,} bytes · output {totals['output_bytes']:,} bytes"
    )
    print(
        f"Additional assets to review {totals['extra_asset_bytes']:,} bytes · technically eligible output with risk hints {totals['flagged_output_bytes']:,} bytes"
    )
    print(
        "Matches cover guide, manifest, regular-file names/sizes and common Git tips. Review gaps and output before cleanup."
    )

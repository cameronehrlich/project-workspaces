"""Project storage inventory and manual, plan-bound cleanup."""

import re
import shutil
import sys
import time
from collections import Counter
from contextlib import nullcontext

from . import storage_ops as ops
from . import storage_plan as plans
from .doctor import doctor
from .manifest import Problem, check_slug
from .report import Report
from .storage_scan import Group, check, groups, inbound, layout, scan_group
from .workspace import identity


def validate_args(args):
    if args.progress and not args.apply:
        raise Problem("usage", "Use --progress with --apply.")
    if args.apply is not None and (
        not re.fullmatch("[0-9a-f]{24}", args.apply)
        or args.group
        or args.output
        or args.reviewed
        or args.target is not None
    ):
        raise Problem("usage", "Use --apply PLAN_ID without selection flags.")
    if args.reviewed and (not args.output or args.group):
        raise Problem("usage", "Use --reviewed only with --output and no groups.")
    if args.target is not None:
        match = re.fullmatch(r"([1-9][0-9]{0,11})(B|KB|MB|GB|TB)", args.target.upper())
        if not match or args.output:
            raise Problem("usage", "Use --target 2GB with cloud mode only.")
        args.target = int(match[1]) * 1000 ** ("B", "KB", "MB", "GB", "TB").index(
            match[2]
        )
    if len(set(args.group)) != len(args.group):
        raise Problem("usage", "Select each group only once.")


def describe(ws, inventory):
    totals = Counter(
        dict.fromkeys(
            (
                "local_bytes",
                "logical_bytes",
                "cloud_only_bytes",
                "eligible_bytes",
                "protected_bytes",
                "review_bytes",
                "output_bytes",
            ),
            0,
        )
    )
    for g in inventory:
        totals["local_bytes"] += g.local
        totals["logical_bytes"] += g.logical
        totals["cloud_only_bytes"] += g.offline
        if g.kind == "output":
            bucket = "output_bytes"
        elif not g.reason:
            bucket = "eligible_bytes"
        elif g.kind == "keep":
            bucket = "protected_bytes"
        else:
            bucket = "review_bytes"
        totals[bucket] += g.local
    return {
        "slug": ws.slug,
        "status": "inspected",
        "storage": dict(totals),
        "partial": any(g.partial for g in inventory),
        "offline_directories": sum(g.offline_directories for g in inventory),
        "measurement_gaps": sorted({gap for g in inventory for gap in g.gaps}),
        "groups": [g.summary() for g in inventory],
    }


def choose(inventory, options):
    mode = options["mode"]
    names = set(options["groups"])
    pool = [g for g in inventory if (g.kind == "output") == (mode == "output")]
    if names:
        pool = [g for g in pool if g.name in names]
        if len(pool) != len(names) or any(g.reason for g in pool):
            raise Problem(
                "ineligible",
                "Unknown or protected group. Check project storage for exact names.",
            )
    eligible = [g for g in pool if not g.reason]
    eligible.sort(key=lambda g: (g.kind != "archive", -g.local, g.name))
    selected = []
    total = 0
    for g in eligible:
        selected.append(g)
        total += g.local
        if options["target"] and total >= options["target"]:
            break
    return selected


def preview(ws, inventory, args, item, report):
    options = {
        "mode": "output" if args.output else "cloud",
        "groups": args.group,
        "target": args.target,
        "reviewed": args.reviewed,
    }
    if args.reviewed and any(g.reason for g in inventory):
        report.find(
            "review_output",
            "Resolve unsafe groups before marking output reviewed. Select individual safe groups with --group.",
            ws.slug,
            severity="warning",
        )
        return
    if (
        inventory
        and args.output
        and not args.group
        and not args.reviewed
        and not plans.reviewed(ws)
    ):
        report.find(
            "review_output",
            "Review local output. Choose --group NAME or preview all disposable groups with --output --reviewed.",
            ws.slug,
            severity="warning",
        )
        return
    selected = choose(inventory, options)
    actions(item, selected, options, report)
    if selected or args.reviewed:
        item["plan_id"] = plans.save(ws, selected, options)
    else:
        report.find("nothing_selected", "No eligible groups.", ws.slug, severity="info")


def actions(item, selected, options, report):
    total = sum(g.local for g in selected)
    output = options["mode"] == "output"
    item.update(mode=options["mode"], selected_bytes=total)
    if options["target"]:
        item["shortfall_bytes"] = max(0, options["target"] - total)
        item["overshoot_bytes"] = max(0, total - options["target"])
    if options["reviewed"]:
        item["mark_output_reviewed"] = True
    for g in selected:
        report.actions.append(
            {
                "kind": "trash" if output else "evict",
                "root": "output" if output else "shared",
                "path": g.name,
                "status": "planned",
                "bytes": g.local,
            }
        )


def recheck(ws, group, report):
    """Rebuild the group from disk immediately before its native operation."""
    ops.check_busy(group)
    current, project = layout(ws.shared.parent, ws.slug, report)
    check(
        current.parents == ws.parents
        and current.original == ws.original
        and current.definition == ws.definition
    )
    output = group.kind == "output"
    base = ws.local / "output" if output else ws.shared
    check(identity(group.path.parent)[0] == ws.parents[base][0])
    fresh = Group(group.path, group.name, group.kind)
    scan_group(
        fresh,
        set(),
        inbound(current, project),
        () if output else project.storage.keep,
        ws.parents[base][0],
    )
    check(not fresh.reason and fresh.members == group.members)


def execute(ws, args, selected, options, report, item):
    preflight = Report("doctor")
    doctor(ws.shared.parent, args, preflight)
    if preflight.failed:
        for action in report.actions:
            action["status"] = "blocked"
        report.findings.extend(preflight.findings)
        raise Problem("blocked", "Resolve workspace errors before cleanup.")
    before = shutil.disk_usage(ws.local).free
    item["completed_bytes"] = 0
    item["released_allocation_bytes"] = 0
    for action in report.actions:
        action["status"] = "skipped"
    try:
        progress = args.progress or not args.json
        next_update = 0
        cloud = options["mode"] == "cloud"
        if progress:
            print(
                f"Applying {len(selected)} groups ({size(item['selected_bytes'])})",
                file=sys.stderr,
                flush=True,
            )
        with ops.eviction_session() if cloud and selected else nullcontext() as send:
            for index, (group, action) in enumerate(
                zip(selected, report.actions, strict=True), 1
            ):
                action["status"] = "interrupted"
                recheck(ws, group, report)
                if group.kind == "output":
                    action["status"] = ops.trash(ws, group)
                else:
                    action["status"] = ops.evict(group, send)
                    after = sum(
                        p.lstat().st_blocks * 512 for p, _ in ops.resident(group)
                    )
                    item["released_allocation_bytes"] += max(0, group.local - after)
                if action["status"] == "done":
                    item["completed_bytes"] += group.local
                if progress and (
                    index == len(selected) or time.monotonic() >= next_update
                ):
                    print(
                        f"Processed {index}/{len(selected)} groups, "
                        f"{size(item['completed_bytes'])} completed of {size(item['selected_bytes'])}",
                        file=sys.stderr,
                        flush=True,
                    )
                    next_update = time.monotonic() + 2
        if options["reviewed"]:
            folder = ws.local / "output"
            check(identity(folder) == ws.parents[folder] and not any(folder.iterdir()))
            plans.record_review(ws)
    finally:
        item["volume_free_change_bytes"] = shutil.disk_usage(ws.local).free - before
        checkup = Report("doctor")
        doctor(ws.shared.parent, args, checkup)
        report.findings.extend(checkup.findings)


def storage(root, args, report):
    clean = args.command == "clean"
    portfolio = not clean and args.all
    names = [args.slug]
    if portfolio:
        names = [
            p.name
            for p in sorted(root.iterdir())
            if not p.name.startswith(".") and not p.is_file()
        ]
    for slug in names:
        try:
            check_slug(slug)
            if portfolio and not (root / slug / "project.json").exists():
                raise Problem("missing_manifest", "Review the shared project folder.")
            ws, project = layout(root, slug, report, measure=not clean)
            if clean and args.apply:
                with plans.load(slug, args.apply) as plan:
                    options = plan["options"]
                    item, inventory = inventory_for(
                        ws, project, report, options["mode"]
                    )
                    check(
                        not options["reviewed"] or not any(g.reason for g in inventory)
                    )
                    selected = choose(inventory, options)
                    check(plans.snapshot(ws, selected) == plan["stamp"])
                    actions(item, selected, options, report)
                    execute(ws, args, selected, options, report, item)
                continue
            mode = ("output" if args.output else "cloud") if clean else None
            item, inventory = inventory_for(ws, project, report, mode)
            if clean:
                preview(ws, inventory, args, item, report)
            if portfolio:
                item["summary_only"] = True
        except (Problem, OSError) as exc:
            if not portfolio:
                raise
            report.projects.append({"slug": slug, "status": "blocked"})
            report.error(exc, slug)


def inventory_for(ws, project, report, mode):
    inventory = groups(ws, project, report, mode)
    if mode != "output":
        ops.check_cloud(inventory)
    item = describe(ws, inventory)
    report.projects.append(item)
    return item, inventory


def size(n):
    return f"{n:,} B" if abs(n) < 1000000 else f"{n / 1e6:,.2f} MB"


def show_storage(item):
    t = item["storage"]
    for key in ("local", "cloud_only", "eligible", "protected", "review", "output"):
        print(key, size(t.get(key + "_bytes", 0)), end="  ")
    print(
        "Unmeasured " + ", ".join(item["measurement_gaps"]) if item["partial"] else ""
    )
    if item.get("summary_only"):
        return
    if item.get("mode") == "cloud":
        excluded = Counter(
            g["reason"] for g in item["groups"] if g["reason"] != "eligible"
        )
        for reason, count in excluded.items():
            print("Excluded", count, reason)
    else:
        for g in sorted(item["groups"], key=lambda g: -g["local_bytes"]):
            print(
                g["kind"],
                g["path"],
                g["files"],
                "files",
                size(g["local_bytes"]),
                g["reason"],
                *g["review_hints"],
                *g["measurement_gaps"],
            )
    if "selected_bytes" in item:
        print("Selected", size(item["selected_bytes"]))
        if item["mode"] == "output":
            print("Trash retains disk space until emptied.")
        if item.get("mark_output_reviewed"):
            print(
                "Apply also marks this output directory reviewed for future previews."
            )
        for key in (
            "shortfall_bytes",
            "overshoot_bytes",
            "completed_bytes",
            "released_allocation_bytes",
            "volume_free_change_bytes",
        ):
            if key in item:
                print(key, size(item[key]))
    if "plan_id" in item:
        print(
            "Apply within 15 minutes with project clean",
            item["slug"],
            "--apply",
            item["plan_id"],
        )

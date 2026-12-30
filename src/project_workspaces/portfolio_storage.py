"""Read-only portfolio storage estimates. No path, plan or cleanup authorization."""

import os
import stat
import subprocess
from collections import Counter

from . import storage_ops
from . import storage_scan as scan
from .manifest import Problem, parse_storage
from .report import Report
from .storage import describe
from .workspace import checkout_revision

_HINTS = {
    "script": ".py .js .mjs .cjs .ts .sh .bash .zsh .rb .swift .command .ps1",
    "patch": ".patch .diff .rej",
    "symbols": ".dsym .xcarchive .bcsymbolmap .pdb .dwarf",
    "media": ".png .jpg .jpeg .heic .svg .webp .gif .mov .mp4 .m4v .wav .mp3 .m4a .aif .flac .psd .ai .blend",
    "recovery": ".zip .tar .gz .tgz .zst .7z .bak .sql .bundle .backup .dump .sqlite .db",
}
_BY_SUFFIX = {ext: key for key, values in _HINTS.items() for ext in values.split()}


def _hints(group):
    hints = set()
    for path, info in group.members.items():
        if path.name.lower() == "mapping.txt":
            hints.add("symbols")
        if category := _BY_SUFFIX.get(path.suffix.lower()):
            hints.add(category)
        if stat.S_ISREG(info[2]) and info[2] & 0o111:
            hints.add("executable")
    return hints


def _references(ws, project, output):
    """Look for literal group prefixes in indexed code and guides, never raw lines."""
    if not output:
        return set(), False
    patterns = {
        os.fsencode("output/" + g.name): g.name for g in output if g.name.isprintable()
    }
    if not patterns or not project or not project.repositories:
        return set(), True
    found = set()
    incomplete = len(patterns) != len(output)
    extensions = ["md", "sh", "py", "js", "ts", "rb", "swift", "yml", "yaml"]
    excluded = [
        "private/**",
        "credentials*",
        "credentials/**",
        "secrets*",
        "secrets/**",
        "restricted/**",
        "output/**",
        ".env*",
    ]
    for key, spec in project.repositories.items():
        path = ws.local / key
        try:
            if not checkout_revision(path, spec):
                incomplete = True
                continue
            result = subprocess.run(
                [
                    "git",
                    "--no-pager",
                    "-c",
                    "core.fsmonitor=false",
                    "-c",
                    "core.hooksPath=/dev/null",
                    "grep",
                    "--cached",
                    "--no-textconv",
                    "--no-recurse-submodules",
                    "--no-color",
                    "-IhoF",
                    "-f",
                    "-",
                    "--",
                    *(f"*.{ext}" for ext in extensions),
                    *(f":(exclude,glob,icase)**/{name}" for name in excluded),
                ],
                cwd=path,
                check=False,
                input=b"\n".join(patterns) + b"\n",
                env={
                    "PATH": os.environ.get("PATH", os.defpath),
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_OPTIONAL_LOCKS": "0",
                    "GIT_NO_LAZY_FETCH": "1",
                    "GIT_ALLOW_PROTOCOL": "",
                    "GIT_TERMINAL_PROMPT": "0",
                },
                capture_output=True,
                timeout=8,
            )
            incomplete |= result.returncode not in (0, 1) or bool(result.stderr)
            found.update(
                patterns[line]
                for line in result.stdout.splitlines()
                if line in patterns
            )
        except (Problem, OSError, subprocess.TimeoutExpired):
            incomplete = True
    return found, incomplete


def _potential(ws, project, groups):
    """An unclassified group's first reason masks other vetoes. Rebuild it."""
    if not project or ws.shared.parent != scan.default_root():
        return []
    candidates = [
        g
        for g in groups
        if g.kind == "review" and g.name.startswith("assets/") and g.local
    ]
    if not candidates:
        return []
    targets = scan.inbound(ws, project)
    extra = []
    for old in candidates:
        try:
            parse_storage({"on_demand": [old.name]})
        except Problem:
            continue
        fresh = scan.Group(old.path, old.name, "assets")
        scan.scan_group(
            fresh, set(), targets, project.storage.keep, ws.parents[ws.shared][0]
        )
        if fresh.members != old.members or fresh.local != old.local:
            fresh.block("changed")
        extra.append(fresh)
    return extra


def summarize(root, slug, report):
    """Include technically eligible bytes even when broader use still needs review."""
    local = Report("storage")
    ws, project = scan.layout(root, slug, local, measure=True)
    groups = scan.groups(ws, project, local)
    for finding in local.findings:
        report.find(
            finding["code"], finding["message"], slug, severity=finding["severity"]
        )
    extra = _potential(ws, project, groups)
    storage_ops.check_cloud(groups + extra)
    summary = describe(ws, groups)
    output = [g for g in groups if g.kind == "output"]
    referenced, incomplete = _references(ws, project, output)
    eligible = [g for g in output if not g.reason]
    hints = {g.name: _hints(g) for g in output}
    flagged = [g for g in eligible if hints[g.name] or g.name in referenced]
    unknown = {
        "native check unavailable",
        "provider error",
        "unverified iCloud state",
        "changed",
        "offline workspace definition",
        "package or unknown container",
        "unsupported provider",
    }
    return {
        **summary["storage"],
        "partial": summary["partial"],
        "measurement_gaps": summary["measurement_gaps"],
        "offline_directories": summary["offline_directories"],
        "extra_asset_bytes": sum(g.local for g in extra if not g.reason),
        "cloud_unknown_groups": sum(
            g.reason in unknown for g in groups + extra if g.kind != "output"
        ),
        "output_groups": len(output),
        "eligible_output_groups": len(eligible),
        "eligible_output_bytes": sum(g.local for g in eligible),
        "flagged_output_groups": len(flagged),
        "flagged_output_bytes": sum(g.local for g in flagged),
        "output_hints": dict(Counter(h for hs in hints.values() for h in sorted(hs))),
        "referenced_output_groups": len(referenced),
        "reference_scan_incomplete": incomplete,
    }

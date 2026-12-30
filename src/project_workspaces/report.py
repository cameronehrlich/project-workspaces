"""One result for both the terminal and automation."""

import json
from dataclasses import asdict, dataclass, field


@dataclass
class Report:
    command: str
    dry_run: bool = False
    schema_version: int = 1
    projects: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    findings: list[dict] = field(default_factory=list)

    def error(self, error, slug=None, path=None):
        if isinstance(error, OSError):
            self.find(
                "filesystem_error",
                "Check filesystem access and any changed paths.",
                slug,
                path,
            )
        else:
            self.find(error.code, str(error), slug, path)

    def find(self, code, message, slug=None, path=None, severity="error"):
        finding = {"code": code, "severity": severity, "message": message}
        if slug:
            finding["slug"] = slug
        if path:
            finding["path"] = str(path)
        self.findings.append(finding)

    @property
    def failed(self):
        return any(f["severity"] == "error" for f in self.findings)

    def show(self, machine):
        if machine:
            print(json.dumps(asdict(self)))
            return
        if self.command == "portfolio" and self.projects:
            from .portfolio import show_portfolio

            show_portfolio(self)
            return
        if self.command == "recovery" and self.projects:
            from .recovery import show_recovery

            show_recovery(self)
            return
        for project in self.projects:
            print(project["slug"], project["status"])
            if "storage" in project:
                from .storage import show_storage

                show_storage(project)
            if "captured_at" in project:
                print("Local capture", project["captured_at"])
                if "reference_at" in project:
                    print("Reference capture", project["reference_at"])
                for name, digest in project["files"].items():
                    print("SHA-256", digest, name)
                for name, head in project["revisions"].items():
                    print("Commit", head or "(optional, absent)", name)
            for name, kind in project.get("entries", {}).items():
                print(kind, name)
            for name in project.get("output_candidates", []):
                print("Review", "output/" + name)
            for name, repo in project.get("repositories", {}).items():
                print("Git", name, " ".join(f"{k}={v}" for k, v in repo.items()))
            for kind, paths in project.get("changes", {}).items():
                print(kind, ", ".join(paths) or "(none)")
            if "notes" in project:
                print("Operator notes")
                for key, values in project["notes"].items():
                    for value in values or ["(not recorded)"]:
                        print(
                            key,
                            " -> ".join(value) if isinstance(value, list) else value,
                        )
        for action in self.actions:
            if self.command == "clean":
                print(
                    action["status"],
                    action["kind"],
                    action["path"],
                    action["bytes"],
                    "B",
                )
                continue
            if not self.failed and action["status"] == "done":
                if action["kind"] == "clone":
                    print(f"Cloned {action['repo']} into ~/{action['path']}")
                elif action["kind"] == "update":
                    print(f"Registered {action['repo']} as {action['key']}")
                continue
            source = action.get("target") or action.get("repo", "")
            if action["kind"] == "clone":
                source += (
                    f" ({action['branch'] or 'remote default'}, {action['transport']})"
                )
            print(
                action["status"], action["kind"], action["root"], action["path"], source
            )
        for f in self.findings:
            if f["code"] == "next_step":
                print(f["message"])
                continue
            location = "/".join(f[k] for k in ("slug", "path") if k in f)
            print(f["severity"], f["code"], location, f["message"])
        if not self.projects and not self.findings:
            print("No shared projects found.")

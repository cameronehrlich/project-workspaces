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
        for project in self.projects:
            print(project["slug"], project["status"])
        for action in self.actions:
            source = action.get("target") or action.get("repo", "")
            if action["kind"] == "clone":
                source += " (" + (action["branch"] or "remote default") + ")"
            print(
                action["status"], action["kind"], action["root"], action["path"], source
            )
        for f in self.findings:
            location = "/".join(f[k] for k in ("slug", "path") if k in f)
            print(f["severity"], f["code"], location, f["message"])
        if not self.projects and not self.findings:
            print("No shared projects found.")

"""Command-line interface for project workspaces."""

import argparse
import stat
import sys
import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .audit import audit
from .doctor import doctor
from .manifest import Problem, load_project, shared_root
from .onboarding import can_prompt, current_slug, initialize
from .report import Report
from .verify import verify
from .workspace import inspect, provision


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Argument errors may include arbitrary user input.
        raise Problem("usage", "Check the arguments with project --help.")


def project_version():
    try:
        return version("project-workspaces")
    except PackageNotFoundError:
        with (Path(__file__).resolve().parents[2] / "pyproject.toml").open(
            "rb"
        ) as stream:
            return tomllib.load(stream)["project"]["version"]


def parser():
    cli = Parser(prog="project", allow_abbrev=False)
    cli.add_argument(
        "--version", action="version", version="%(prog)s " + project_version()
    )
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("spec", help="Print the bundled specification offline.")
    for name, help_text in (
        ("list", "Show shared projects and local presence."),
        ("init", "Create a new project."),
        ("add", "Register and clone a GitHub repository in a workspace."),
        ("setup", "Create missing links and checkouts."),
        ("audit", "Inventory a local project before or after adoption."),
        ("verify", "Capture files and commits or compare with another Mac."),
        ("report", "Summarize migration evidence and recovery notes."),
        ("doctor", "Check the local workspace without requesting remote state."),
    ):
        command = commands.add_parser(name, help=help_text, allow_abbrev=False)
        if name in ("init", "add"):
            command.add_argument(
                "slug", nargs="?", help="Workspace name under your home folder."
            )
        elif name != "list":
            command.add_argument("slug")
        json_help = "Print one JSON object."
        if name in ("init", "add", "setup"):
            command.add_argument(
                "--https", action="store_true", help="Clone via HTTPS instead of SSH."
            )
            command.add_argument(
                "--dry-run", action="store_true", help="Preview without writes."
            )
            json_help += " Use --dry-run for a preview."
        command.add_argument("--json", action="store_true", help=json_help)
        if name in ("verify", "report"):
            command.add_argument(
                "--file",
                action="append",
                default=[],
                metavar="docs/FILE",
                help="Also compare this downloaded shared document. Repeat as needed.",
            )
            command.add_argument(
                "--against",
                metavar="RECEIPT",
                help="Compare with project verify JSON. Use - for stdin.",
            )
        if name == "report":
            command.add_argument(
                "--before",
                metavar="AUDIT",
                help="Summarize changes since this project audit JSON file.",
            )
            command.add_argument(
                "--moved", action="append", nargs=2, default=[], metavar=("FROM", "TO")
            )
            for flag in ("retained", "exception", "rollback"):
                command.add_argument(
                    "--" + flag,
                    action="append",
                    default=[],
                    metavar="NOTE",
                    help="Record an operator note. Repeat as needed.",
                )
        if name == "init":
            command.add_argument(
                "--no-input", action="store_true", help="Skip prompts."
            )
            command.add_argument(
                "--repo",
                action="append",
                default=[],
                metavar="OWNER/REPO",
                help="Register and clone a repository. Repeat for more. Skips prompts.",
            )
        if name == "add":
            command.add_argument("repository", metavar="OWNER/REPO")
            command.add_argument(
                "--as", dest="key", metavar="NAME", help="Use this local folder name."
            )
            command.add_argument("--branch", help="Initial branch for a new clone.")
            command.add_argument(
                "--optional",
                action="store_true",
                help="Register without cloning. Select later with setup --repo NAME.",
            )
        if name == "setup":
            command.add_argument(
                "--repo",
                action="append",
                default=[],
                metavar="KEY",
                help="Also clone this optional repository. Repeat for more.",
            )
    return cli


def discover(root, report):
    for folder in sorted(root.iterdir()):
        if folder.name.startswith("."):
            continue
        try:
            if stat.S_ISREG(folder.lstat().st_mode):
                continue
            project = load_project(folder)
            local = inspect(Path.home() / project.slug)
            if local and not stat.S_ISDIR(local.st_mode):
                raise Problem(
                    "wrong_directory", "Review the conflicting local file or link."
                )
            status = "present" if local else "available"
        except (Problem, OSError) as error:
            status = "blocked"
            report.error(error, folder.name)
        report.projects.append({"slug": folder.name, "status": status})


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser().parse_args(argv)
        if args.command == "init" and not args.slug and not can_prompt(args):
            raise Problem("usage", "Provide a name, e.g. project init paper-plane.")
        if args.command == "report" and args.against == args.before == "-":
            raise Problem("usage", "Use stdin for only one input.")
    except Problem as error:
        report = Report(
            argv[0]
            if argv
            and argv[0]
            in ("list", "init", "add", "setup", "doctor", "audit", "verify", "report")
            else "unknown",
            "--dry-run" in argv,
        )
        report.find(error.code, str(error))
        report.show("--json" in argv)
        return 2
    if args.command == "spec":
        spec = Path(__file__).resolve().with_name("SPEC.md")
        if not spec.is_file():
            spec = spec.parents[2] / "SPEC.md"
        sys.stdout.write(spec.read_text(encoding="utf-8"))
        return 0
    report = Report(args.command, getattr(args, "dry_run", False))
    try:
        if args.command == "audit":
            audit(args, report)
        elif args.command in ("verify", "report"):
            verify(shared_root(), args, report)
        elif args.command == "list":
            discover(shared_root(), report)
        elif args.command == "doctor":
            doctor(shared_root(), args, report)
        else:
            if args.command == "add" and args.slug is None:
                args.slug = current_slug()
            root = initialize(args) if args.command == "init" else shared_root()
            provision(root, args, report)
    except (Problem, OSError) as error:
        slug = getattr(args, "slug", None)
        if slug and not report.projects:
            report.projects.append({"slug": slug, "status": "blocked"})
        if report.projects:
            report.projects[-1]["status"] = "blocked"
        report.error(error, slug)
    report.show(args.json)
    return int(report.failed)


if __name__ == "__main__":
    sys.exit(main())

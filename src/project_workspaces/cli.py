"""Command-line interface for project workspaces."""

import argparse
import sys
import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .doctor import doctor
from .manifest import Problem, load_project, shared_root
from .report import Report
from .workspace import provision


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
        ("setup", "Create missing links and checkouts."),
        ("doctor", "Check the local workspace without requesting remote state."),
    ):
        command = commands.add_parser(name, help=help_text, allow_abbrev=False)
        if name != "list":
            command.add_argument("slug")
        json_help = "Print one JSON object."
        if name in ("init", "setup"):
            command.add_argument(
                "--dry-run", action="store_true", help="Preview without writes."
            )
            json_help += " Use --dry-run for a preview."
        command.add_argument("--json", action="store_true", help=json_help)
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
            if not folder.is_symlink() and not folder.is_dir():
                continue
            project = load_project(folder)
            local = Path.home() / project.slug
            status = (
                "present" if not local.is_symlink() and local.is_dir() else "available"
            )
        except (Problem, OSError) as error:
            status = "blocked"
            if isinstance(error, Problem):
                report.find(error.code, str(error), folder.name)
            else:
                report.find("unavailable", "Check access to the project.", folder.name)
        report.projects.append({"slug": folder.name, "status": status})


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser().parse_args(argv)
    except Problem as error:
        report = Report(
            argv[0]
            if argv and argv[0] in ("list", "init", "setup", "doctor")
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
        root = shared_root()
        if args.command == "list":
            discover(root, report)
        elif args.command == "doctor":
            doctor(root, args, report)
        else:
            provision(root, args, report)
    except Problem as error:
        report.find(error.code, str(error))
    except OSError:
        report.find(
            "unavailable", "Check local filesystem permissions and availability."
        )
    report.show(args.json)
    return int(report.failed)


if __name__ == "__main__":
    sys.exit(main())

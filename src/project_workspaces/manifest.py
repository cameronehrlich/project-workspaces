"""Parse data only. Never interpret a manifest field as a command or URL."""

import json
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path


class Problem(Exception):
    """A safe diagnostic. Never include file contents or raw Git errors."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Repository:
    repo: str
    branch: str | None = None
    optional: bool = False


@dataclass(frozen=True)
class Storage:
    keep: tuple[str, ...] = ()
    on_demand: tuple[str, ...] = ()


@dataclass(frozen=True)
class Project:
    slug: str
    name: str
    repositories: dict[str, Repository]
    storage: Storage = Storage()


def default_root():
    return Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Projects"


def shared_root():
    override = os.environ.get("PROJECT_SHARED_ROOT")
    root = Path(override) if override is not None else default_root()
    try:
        if root.is_absolute() and root.is_dir():
            return root.resolve(strict=True)
    except (OSError, RuntimeError):
        pass
    raise Problem(
        "root_unavailable",
        "Prepare Projects in iCloud Drive or set "
        "PROJECT_SHARED_ROOT to an available absolute directory.",
    )


def check_slug(slug):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 255:
        raise Problem(
            "invalid_slug", "Use lowercase letters, numbers and single hyphens."
        )


def normalized(name):
    return unicodedata.normalize("NFD", name.casefold())


def require(condition):
    if not condition:
        raise Problem(
            "invalid_manifest", "Check project.json against the manifest specification."
        )


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def validate_branch(branch):
    require(isinstance(branch, str) and branch and branch not in ("HEAD", "@"))
    require(not branch.startswith("-") and not branch.endswith("."))
    require(".." not in branch and "@{" not in branch)
    require(all(c.isprintable() and c not in " ~^:?*[\\" for c in branch))
    require(
        all(
            part and not part.startswith(".") and not part.endswith(".lock")
            for part in branch.split("/")
        )
    )


def repository_location(repo):
    """Resolve a manifest name to a fixed host and a validated repository path."""
    require(isinstance(repo, str))
    if repo.startswith("gitlab.com/"):
        path = repo.removeprefix("gitlab.com/")
        require("/" in path and len(path) <= 1024)
        for part in path.split("/"):
            require(
                len(part) <= 255
                and re.fullmatch(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*", part)
                and not part.lower().endswith((".git", ".atom"))
            )
        return "gitlab.com", path
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}", repo))
    require(repo.split("/")[1] not in (".", "..") and not repo.lower().endswith(".git"))
    return "github.com", repo


def parse_repository(item):
    if isinstance(item, str):
        item = {"repo": item}
    require(isinstance(item, dict) and item.keys() <= {"repo", "branch", "optional"})
    repo = item.get("repo")
    repository_location(repo)
    if "branch" in item:
        validate_branch(item["branch"])
    require(type(item.get("optional", False)) is bool)
    return Repository(**item)


def valid_key(key):
    return (
        key
        and key.isprintable()
        and key == key.strip()
        and not key.startswith((".", "-"))
        and not set(key) & set("/:\\")
        and len(key.encode()) <= 255
        and normalized(key) not in {"shared", "output", "agents.md"}
    )


def parse_storage(data):
    require(isinstance(data, dict) and data.keys() <= {"keep", "on_demand"})
    seen = set()
    for paths in data.values():
        require(isinstance(paths, list))
        for path in paths:
            require(
                isinstance(path, str)
                and path.isprintable()
                and len(path.encode()) <= 1024
            )
            parts = path.split("/")
            require(len(parts) >= 2 and parts[0] in {"assets", "archive"})
            require(
                all(
                    part
                    and part == part.strip()
                    and not part.startswith((".", "-"))
                    and not set(part) & set(":*?[]\\")
                    and len(part.encode()) <= 255
                    for part in parts
                )
            )
            key = normalized(path)
            require(key not in seen)
            seen.add(key)
    for path in data.get("on_demand", []):
        require("restricted" not in normalized(path).split("/"))
    return Storage(**{k: tuple(v) for k, v in data.items()})


def parse_manifest(text, slug):
    check_slug(slug)
    try:
        data = json.loads(text, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise Problem(
            "invalid_manifest", "Fix the JSON syntax in project.json."
        ) from None
    require(isinstance(data, dict) and type(data.get("version")) is int)
    fields = {"version", "slug", "name", "repositories"}
    require(data["version"] == 1)
    if "storage" in data:
        fields.add("storage")
    require(set(data) == fields and data["slug"] == slug)
    storage = parse_storage(data.get("storage", {}))
    name = data["name"]
    require(isinstance(name, str) and name.strip() and name.isprintable())
    require(isinstance(data["repositories"], dict))
    seen = set()
    repos = {}
    for key, item in data["repositories"].items():
        require(valid_key(key) and normalized(key) not in seen)
        seen.add(normalized(key))
        repos[key] = parse_repository(item)
    return Project(slug, name, repos, storage)


def read_file(path):
    def open_local(name, flags):
        return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    try:
        # Refuse a last-minute symlink swap or a named pipe in place of a file.
        with open(path, encoding="utf-8", opener=open_local) as stream:
            if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return stream.read()
    except (OSError, UnicodeError):
        pass
    raise Problem("file_unavailable", f"Make {path.name} a readable local UTF-8 file.")


def load_project(folder):
    check_slug(folder.name)
    if folder.is_symlink() or not folder.is_dir():
        raise Problem(
            "invalid_folder", "Check the shared project directory and its availability."
        )
    return parse_manifest(read_file(folder / "project.json"), folder.name)

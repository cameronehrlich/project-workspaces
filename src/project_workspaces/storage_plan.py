"""Expiring per-Mac review records. Paths used for actions always come from a fresh scan."""

import fcntl
import hashlib
import json
import os
import secrets
import stat
import time
from contextlib import contextmanager
from pathlib import Path

from .manifest import Problem
from .storage_scan import check
from .workspace import identity, inspect


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def output_id(ws):
    return digest([ws.slug, identity(ws.local), identity(ws.local / "output")])


def state_folder():
    path = Path.home().resolve() / ".project-storage"
    info = inspect(path)
    if info is not None:
        check(
            stat.S_ISDIR(info.st_mode)
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o077
        )
    return path


def reviewed(ws):
    info = inspect(state_folder() / ("reviewed-" + output_id(ws)))
    if info is None:
        return False
    check(
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077
    )
    return True


def record_review(ws):
    marker = state_folder() / ("reviewed-" + output_id(ws))
    if not reviewed(ws):
        marker.touch(mode=0o600, exist_ok=False)


def snapshot(ws, groups):
    return digest(
        {
            "slug": ws.slug,
            "home": str(ws.local),
            "shared": str(ws.shared),
            "output": output_id(ws),
            "shared_id": identity(ws.shared),
            "definition": ws.definition,
            "manifest": ws.original,
            "groups": [
                (g.name, g.kind, [(str(p), v) for p, v in g.members.items()])
                for g in groups
            ],
        }
    )


def plan_name(slug, mode):
    return digest([slug, mode]) + ".json"


def save(ws, groups, options):
    folder = state_folder()
    folder.mkdir(mode=0o700, exist_ok=True)
    plan = {
        "options": options,
        "stamp": snapshot(ws, groups),
        "created": time.time(),
        "nonce": secrets.token_hex(12),
    }
    key = digest(plan)[:24]
    # Bound history to the latest preview for this project and action.
    dest = folder / plan_name(ws.slug, options["mode"])
    temp = folder / key
    with temp.open("x") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(plan, f)
    temp.replace(dest)
    return key


@contextmanager
def load(slug, key):
    folder = state_folder()
    missing = Problem(
        "stale_plan", "Use a fresh preview for this workspace on this Mac."
    )
    if not folder.exists():
        raise missing
    for mode in ("cloud", "output"):
        path = folder / plan_name(slug, mode)
        if inspect(path) is None:
            continue
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
            info = os.fstat(f.fileno())
            check(
                stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid()
                and info.st_nlink == 1
                and not info.st_mode & 0o077
            )
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                plan = json.load(f)
            except (BlockingIOError, ValueError, RecursionError):
                raise missing from None
            if digest(plan)[:24] != key:
                continue
            if (
                not 0 <= time.time() - plan["created"] < 900
                or plan["options"]["mode"] != mode
            ):
                raise missing
            yield plan
            return
    raise missing

"""Local storage operations. Neither action has a deletion fallback."""

import ctypes
import json
import os
import pwd
import socket
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from .manifest import Problem, default_root
from .storage_scan import DATALESS, check, stamp


def resident(group):
    return [
        (p, s)
        for p, s in group.members.items()
        if p.name != ".DS_Store" and stat.S_ISREG(s[2]) and not s[-1] & DATALESS
    ]


def rows(items):
    return [
        {
            "path": str(p),
            "device": s[0],
            "inode": s[1],
            "size": s[3],
            "modified": s[4],
            "changed": s[5],
        }
        for p, s in items
    ]


def native(mode):
    return ["/usr/bin/swift", str(Path(__file__).with_name("cloud.swift")), mode]


def environment():
    return {"PATH": "/usr/bin:/bin", "HOME": str(Path.home())}


def apple(items, *, uploads=False):
    if sys.platform != "darwin":
        return []
    try:
        proc = subprocess.run(
            native("uploads" if uploads else "check"),
            input=json.dumps(rows(items)).encode(),
            check=False,
            capture_output=True,
            timeout=300,
            env=environment(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    return (
        proc.stdout.decode("ascii", "replace").splitlines()
        if not proc.returncode
        else []
    )


def interrupted():
    return Problem(
        "eviction_stopped",
        "Download removal interrupted. Inspect storage for partial completion.",
    )


@contextmanager
def eviction_session():
    """One private channel per apply. Never queue a future group or replay a request."""
    if sys.platform != "darwin":
        raise interrupted()
    client, child = socket.socketpair()
    with client, child:
        proc = subprocess.Popen(
            native("evict"),
            stdin=child,
            stdout=child,
            stderr=subprocess.DEVNULL,
            env=environment(),
        )
        child.close()
        try:
            with client.makefile("rb") as replies:
                sequence = 0

                def send(items):
                    nonlocal sequence
                    sequence += 1
                    request = json.dumps({"id": sequence, "items": rows(items)})
                    try:
                        deadline = time.monotonic() + 300
                        client.settimeout(300)
                        client.sendall(request.encode() + b"\n")
                        client.settimeout(max(0, deadline - time.monotonic()))
                        expected = f"ok {sequence} {len(items)}\n".encode()
                        if replies.readline(64) != expected:
                            raise interrupted()
                    except OSError:
                        raise interrupted() from None

                yield send
            try:
                client.shutdown(socket.SHUT_WR)
                if proc.wait(timeout=5):
                    raise interrupted()
            except (OSError, subprocess.TimeoutExpired):
                raise interrupted() from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def attributes(path):
    """Names only. Darwin lacks Python's os.listxattr on some builds."""
    if sys.platform != "darwin":
        return os.listxattr(path, follow_symlinks=False)
    # Darwin sys/xattr.h: XATTR_NOFOLLOW. A larger list during the second
    # call fails closed with ERANGE, never returning a partial list.
    name = os.fsencode(path)
    length = _list_attrs(name, None, 0, 1)
    if length < 0:
        raise OSError(ctypes.get_errno(), "Cannot read file metadata")
    if length == 0:
        return []
    buf = ctypes.create_string_buffer(length)
    count = _list_attrs(name, buf, length, 1)
    if count < 0:
        raise OSError(ctypes.get_errno(), "Cannot read file metadata")
    return os.fsdecode(buf.raw[:count]).split("\0")


if sys.platform == "darwin":
    _list_attrs = ctypes.CDLL(None, use_errno=True).listxattr
    _list_attrs.restype = ctypes.c_ssize_t
    _list_attrs.argtypes = [
        ctypes.c_char_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_int,
    ]


def pinned(path):
    # Only a veto. Eligibility also requires the provider's affirmative response.
    return any("fileprovider.pinned" in key.lower() for key in attributes(path))


def has_pin(group):
    parents = group.path.parents
    return any(
        pinned(p) for p in parents if p.is_relative_to(default_root().parent)
    ) or any(pinned(p) for p in group.members)


def check_cloud(groups):
    items = []
    owners = []
    for g in groups:
        if g.reason or g.kind == "output":
            continue
        if has_pin(g):
            g.block("pinned")
            continue
        files = resident(g)
        items.extend(files)
        owners.extend([g] * len(files))
    if not items:
        return
    results = apple(items)
    if len(results) != len(items):
        for g in owners:
            g.block("native check unavailable")
        return
    for g, result in zip(owners, results, strict=True):
        if result != "ok":
            g.block(result)


def check_busy(group):
    # Query paths only on apply, never open candidate files for inspection.
    try:
        proc = subprocess.run(
            ["/usr/sbin/lsof", "-Fn", "-nP"],
            check=False,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise Problem("busy_unknown", "Cannot verify open files.") from None
    if proc.returncode or not proc.stdout:
        raise Problem("busy_unknown", "Cannot verify open files.")
    name = os.fsencode(group.path)
    if any(
        line[1:] == name or line[1:].startswith(name + b"/")
        for line in proc.stdout.splitlines()
        if line.startswith(b"n")
    ):
        raise Problem("busy", "Close files in the group before cleanup.")


def evict(group, send):
    check(
        group.kind in ("assets", "archive")
        and group.path.is_relative_to(default_root())
    )
    files = resident(group)
    check(not has_pin(group))
    send(files)
    pending = False
    for path, old in files:
        current = path.lstat()
        check(stat.S_ISREG(current.st_mode) and current.st_size == old[3])
        if not getattr(current, "st_flags", 0) & DATALESS:
            pending = True
    return "pending" if pending else "done"


def trash(ws, group):
    folder = ws.local / "output"
    check(
        group.kind == "output"
        and group.path.parent == folder
        and folder
        == Path(pwd.getpwuid(os.getuid()).pw_dir).resolve() / ws.slug / "output"
    )
    check(
        folder.resolve(strict=True) == folder
        and not folder.is_mount()
        and group.path.resolve(strict=True) == group.path
    )
    # Refuse cloud managed or redirected directories even when they are outside the selected provider.
    for p in (ws.local, folder, *group.members):
        if any(
            "fileprovider" in a.lower() or "ubiquity" in a.lower()
            for a in attributes(p)
        ):
            raise Problem(
                "cloud_output", "Keep output in an unmanaged local directory."
            )
    check((folder.stat().st_dev, folder.stat().st_ino) == ws.parents[folder])
    check(all(stamp(p.lstat()) == old for p, old in group.members.items()))
    if sys.platform != "darwin":
        raise Problem("unsupported", "Trash requires macOS.")
    proc = subprocess.run(
        ["/usr/bin/trash", "-s", "./" + group.path.name],
        cwd=folder,
        check=False,
        capture_output=True,
    )
    if proc.returncode or os.path.lexists(group.path):
        raise Problem(
            "trash_stopped", "Trash failed. Inspect the remaining local output."
        )
    return "done"

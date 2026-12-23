"""Exercise actual IPC with an isolated helper and synthetic metadata."""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from project_workspaces import storage_ops as ops
from project_workspaces.manifest import Problem

ITEM = (Path("/fake/space and ü"), (1, 2, 0, 4, 5, 6, 0))


class NativeSession(unittest.TestCase):
    def helper(self, source):
        self.enterContext(patch.object(ops.sys, "platform", "darwin"))
        return self.enterContext(
            patch.object(
                ops,
                "native",
                return_value=[
                    sys.executable,
                    "-IS",
                    "-c",
                    "import sys, json\n" + source,
                ],
            )
        )

    def test_one_helper_and_ordered_non_overlapping_groups(self):
        argv = self.helper("""
for seq, line in enumerate(sys.stdin, 1):
    data = json.loads(line)
    assert data['id'] == seq
    assert len(data['items']) == seq
    for row in data['items']:
        assert row == dict(path='/fake/space and ü', device=1, inode=2, size=4, modified=5, changed=6)
    print(f'ok {seq} {seq}', flush=True)
""")
        with ops.eviction_session() as send:
            for count in range(1, 21):
                send([ITEM] * count)
        argv.assert_called_once_with("evict")

    def test_reject_invalid_reply_eof_count_sequence_or_exit(self):
        for reply in ["", "ok 1 0", "ok 2 1", "ok 1", "failed", "ok 1 1"]:
            with self.subTest(reply=reply):
                self.helper(f"input(); print({reply!r},flush=True); sys.exit(1)")
                with self.assertRaises(Problem), ops.eviction_session() as send:
                    send([ITEM])

    def test_no_replay_after_failure(self):
        self.helper("""
input()
print('ok 1 1', flush=True)
input()
print('ok 1 1', flush=True)
input()
print('ok 3 1', flush=True)
""")
        with self.assertRaises(Problem), ops.eviction_session() as send:
            send([ITEM])
            send([ITEM])
            self.fail("unexpected confirmation of second group")

    def test_timeout_reaps_process(self):
        self.helper("input(); import time; time.sleep(60)")
        create = subprocess.Popen
        children = []

        def launch(*a, **kw):
            children.append(create(*a, **kw))
            return children[-1]

        with (
            patch.object(ops.subprocess, "Popen", side_effect=launch),
            patch.object(ops.socket.socket, "sendall", side_effect=TimeoutError),
            self.assertRaises(Problem),
            ops.eviction_session() as send,
        ):
            send([ITEM])
        self.assertIsNotNone(children[0].returncode)

    def test_unavailable_native_helper(self):
        with (
            patch.object(ops.sys, "platform", "other"),
            self.assertRaises(Problem),
            ops.eviction_session(),
        ):
            self.fail("unsupported platform")

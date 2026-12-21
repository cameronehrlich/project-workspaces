# Development

Use Python 3.11 or newer. The CLI has no runtime dependencies outside the standard library. From the checkout, run the offline suite with an existing interpreter.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

Use `uv sync --locked` to build the entry point, then `uv run project --help`. Tests use temporary homes and shared roots. Keep real project definitions and credentials out of fixtures.

## Implementation notes

- #2 provides the manifest reader, shared output contract and `project list`. Discovery checks immediate directories only. A blocked definition produces exit 1 without hiding healthy neighbors. Six tests passed on Python 3.14, including a closed-loop archive symlink and deliberately malformed data.
- #3 adds `init`. The same plan drives previews and exclusive writes. All 12 tests passed, including a concurrent destination and a replaced parent.
- #4 adds `setup`. All 18 tests passed with Git restricted to local test remotes. New clones use the existing GitHub SSH setup. The CLI reserves each new directory exclusively. A failed clone may leave an empty or partial checkout. Inspect it before retrying. Setup never removes or replaces that directory.
- #5 adds `doctor`. All 22 tests passed, including index byte and timestamp preservation with the Git remote unavailable.
- #6 packages the CLI with the exact spec. The isolated wheel and pinned Git install at `8dab099` passed `python3 tests/installed.py /absolute/path/to/project SPEC.md` outside the source directory. The installed test runs without Git transport, starts with a missing shared root and uses a temporary home.
- #8 adds the opt-in skill. Its structure passed the skill validator. A manual exercise used the installed CLI and synthetic data. The audit preserved files, recognized a stale index and found an inbound link that resolved outside the workspace. Repair moved a source and target, preserved a different file with the same name, updated the link, anchors, guide and symlink, and preserved an unmanaged Git checkout. Rollback restored the initial contents and link. The second repair and audit passed. This exercised the instructions directly. Fresh-session discovery belongs to the two-Mac pilot in #7.

## Using doctor in a workspace audit

Treat `optional_missing` as information and `local_edits` as a preservation warning. Investigate `missing_checkout`, `link_conflict`, `wrong_directory` and `wrong_origin` before proposing a repair. Invalid manifests, missing guides, unreadable Git state or inaccessible paths block a clean result. Read the severity and location of every finding. A local pass says nothing about delivery to another Mac, remote history or content inside submodules.

## Pilot status (#7)

The local rehearsal passed 23 tests on Python 3.11, 3.13 and 3.14 with Git 2.54. The two temporary homes in `tests/test_handoff.py` share one local directory. They see a guide edit through both links and keep separate branches, local modifications, output and optional clones. Only the local file transport is allowed for these Git fixtures.

Codex CLI 0.179.0-alpha.5.1 rendered prompts locally with `codex debug prompt-input`, separate marker strings and a temporary skill directory. The parent prompt included the linked guide. The checkout prompt included its own guide and omitted the parent. The companion skill appeared in both inventories. No model invocation was needed.

Still pending on two physical Macs with a disposable cloud root and independent homes. Confirm actual delivery of the definition and edited guide before testing each consumer, compare preview and execution on both, test offline editing and reconnect, remove and restore one archive download, verify prompts and rehearse the skill. Record permission prompts and any gaps. Keep #7 open until those results are available. Defer #9 and real project adoption.

# Development

Use one installed Python 3.11 or newer and Git. The CLI has no third-party runtime dependencies. For routine development, use the newest supported interpreter already available. The minimum version is a compatibility floor. A local installation of every supported version is unnecessary.

## Checks

From the checkout, substitute your interpreter for `python3.14` if needed. These commands exercise the source directly and build the entry point with the same interpreter.

```sh
PYTHONPATH=src python3.14 -m unittest discover -s tests
uv sync --locked --no-python-downloads --python "$(command -v python3.14)"
.venv/bin/project --help
```

The first command works offline. Building may require fetching the build backend. After installing from a reviewed Git commit, verify the installed executable against the specification at that commit.

```sh
python3.14 tests/installed.py "$(uv tool dir --bin)/project" SPEC.md
```

The installation check uses an empty working directory, no source imports, no Git transport and a temporary home. It starts without a shared root, compares the exact bundled spec, checks previews against actual changes and exercises error exits.

## Review against the approved spec

- **Discovery and reporting (#2)**. Invalid definitions and local path conflicts block individual entries. Other projects remain visible. A missing shared root retains the requested slug in failure reports.
- **Initialization and setup (#3, #4)**. Preview and execution use the same local plan. Check permissions before starting, then verify directories at write time. Setup checks the two active files for changes while working. Another machine can still edit the same files. Explicit remote branches are checked before reserving the new checkout. If a clone itself fails, inspect the partial directory before retrying. The CLI will never replace it.
- **Diagnostics (#5)**. Review all findings. `optional_missing` is informational. `local_edits` warns about work to preserve. Check `wrong_origin`, `missing_checkout`, `link_conflict` and `wrong_directory` before suggesting repairs. A clean result covers local top-level checkouts. Remote history, submodule contents and delivery to another device remain separate questions.
- **Packaging (#6)**. The earlier 23-test suite passed on Python 3.11 through 3.14. The revised 36-test suite, expanded lint checks, wheel installation and offline checks passed on Python 3.14.11. The Git fixtures used local file transport only. A run with an unrelated Git index and configuration preserved both.
- **Skill (#8)**. Validation and an isolated manual repair exercise passed. The audit preserved files, spotted a stale index and located an inbound link that resolved outside the workspace. The repair preserved both same-named files and an unmanaged checkout. Rollback restored the initial contents and symlink. The second repair and audit passed.

## Before adoption

The physical two-Mac pilot (#7) is on hold. The test in `tests/test_handoff.py` uses two temporary homes and one local shared directory. It checks links, independent branches, local edits, output and optional clones. It cannot verify cloud behavior.

Codex CLI 0.179.0-alpha.5.1 rendered prompts locally with `codex debug prompt-input` and separate guide markers. The parent session included its linked guide. A session opened inside a nested Git checkout included its own guide and omitted the parent. Both listed the opt-in skill.

When approved, run #7 with a disposable shared root and separate temporary homes. Verify actual delivery, offline editing and reconnect, archive eviction and restoration, instruction discovery and the skill on both Macs. Record any prompts and gaps. Keep #9 and real project adoption deferred until the pilot is complete.

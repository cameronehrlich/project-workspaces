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

## Two-Mac pilot (#7)

**Passed for the approved scope.** Both Macs used identical wheels from [a473090](https://github.com/cameronehrlich/project-workspaces/commit/a473090d5c6b269ee571dedc3ef18bca684467d9) and the matching skill. Separate temporary homes pointed to a disposable iCloud Drive folder through `PROJECT_SHARED_ROOT`. Git 2.54 used only local fictional repositories. No new Python, account, permanent tool installation or settings change was needed. No interactive macOS permission prompts were observed.

| Machine | macOS | Python | uv |
| --- | --- | --- | --- |
| MacBook Pro | 27.3 | 3.14.11 | 0.14.0 |
| Mac Studio | 27.2.1 | 3.14.8 | 0.9.21 |

- **Provisioning.** The Studio received matching manifest, guide and archive bytes before setup. JSON previews made no workspace changes and matched execution. All four commands, exit codes 0, 1 and 2, a conflicting file and repeat runs behaved as specified. Both machines started on the requested branch and retained independent branches, edits and output. Only the Studio added the optional checkout.
- **Cloud delivery.** Both guide edits arrived through iCloud in sequence. Both links survived. The MacBook evicted one confirmed uploaded archive file. It stayed undownloaded during discovery, diagnostics and setup previews. The Studio retained its original and the restored MacBook copy matched byte for byte.
- **Offline scope.** Both machines stayed online by request. A per-process sandbox denied network access on each Mac. Local diagnostics worked. With all Git transports blocked, a missing checkout failed safely. Enabling only file transport allowed a clean retry. Edits were staged in isolated copies outside iCloud and their deltas replayed against verified originals. Automatic iCloud queuing and reconciliation after a real outage remain untested.
- **Discovery and repair.** Codex CLI 0.179.0-alpha.5.1 rendered prompts locally. Only the parent prompt included the shared guide. Nested sessions read checkout guidance. Both listed the skill. On each Mac the skill instructions were exercised directly. A read-only audit found a misplaced memo and broken reference. Repair, rollback and second repair preserved independent work. All nine final shared files matched across machines.
- **Cleanup and next steps.** Removed the verified disposable data, confirmed removal on both Macs and removed the temporary installations. No real project was migrated. For [#9](https://github.com/cameronehrlich/project-workspaces/issues/9), resolve parent guidance explicitly in nested sessions, keep current idea pointers and distinguish local health from verified delivery. The repeatable test in `tests/test_handoff.py` covers two local homes only.

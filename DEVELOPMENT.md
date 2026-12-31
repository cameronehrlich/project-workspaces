# Development

Use one installed Python 3.11 or newer and Git. The CLI has no third-party runtime dependencies. For routine development, use the newest supported interpreter already available. The minimum version is a compatibility floor. A local installation of every supported version is unnecessary.

## Checks

For clone changes, exercise the SSH and HTTPS fixtures for GitHub and GitLab.com.
`tests/test_gitlab.py` uses local Git URL rewrites with all network transports disabled.
Check both hosts together, nested groups, aliases, origin mismatches and offline behavior. A filter-capable
local remote should leave old file contents absent after setup and offline
checks. The current files and commit history must remain available. Fixtures
without filter support exercise Git's full-clone fallback. The installer
still uses a pinned source revision independent of workspace clones.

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

### Recovery checks

Run `PYTHONPATH=src python3.14 -m unittest discover -s tests -p test_recovery.py` to exercise isolated Git repositories, mocked GitHub and GitLab tips, provider errors, private filename redaction and cloud-only definitions. The installed check exercises `recovery --all --offline` against an alternate root. Verify native iCloud metadata and live Git host access separately on each authorized Mac. Do not seed real credentials or run cleanup as part of verification.

### Portfolio checks

Run `PYTHONPATH=src python3.14 -B -m unittest discover -s tests -p 'test_portfolio*.py'` for the isolated two-capture, Git, provider, output and backup tests. The installed check also compares two offline captures. For a live handoff, run the same version on both Macs and inspect both exit codes. Retain the source result when a comparison needs investigation. Recheck manifest or guide changes with two fresh captures. An unverified peer layout must stay visible even if the guide is available.

## Update the Homebrew formula

This repository is also the tap. Commit and publish the tested source first. Use its full commit ID in the archive URL in `Formula/project-workspaces.rb`. Download the archive with `curl -fL`, verify it against the expected source, and compute its checksum with `shasum -a 256`. Set the version to match `pyproject.toml` and update the checksum. Publishing the formula in a second commit keeps the archive independent of the formula that references it.

Test a clean install using the [two commands](README.md#install), run `brew test cameronehrlich/workspaces/project-workspaces`, and repeat the installed check above with the Homebrew executable. Confirm the bundled skill matches the source. Downstream installers that pin the formula or skill must review and update those digests separately.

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
- **Cleanup.** Removed the verified disposable data, confirmed removal on both Macs and removed the temporary installations. The repeatable test in `tests/test_handoff.py` covers two local homes only.

## Workspace integration (#9)

Both Macs installed the CLI and workspace skill from [a630fb1](https://github.com/cameronehrlich/project-workspaces/commit/a630fb187983f07352341b8767ab3a4bd6e120db) using the targeted dotfiles setup. The bundled spec matched this repository. The 36 tests, lint and formatting passed on the MacBook. Offline installation checks passed on both Macs. Catchup and Distill are separately versioned in their private home. Neither is required to run the CLI.

- **Discovery.** Local Codex prompt renders found all three skills in the project parent, nested checkout and legacy example on both Macs. A nested checkout omitted the parent guide. Open the parent for project-wide work or read it explicitly.
- **Briefing.** An isolated read-only review found a valid local layout at a stale revision. Delivery to another machine remained unverified. An unavailable root and an inaccessible document were reported without creating replacements.
- **Documentation and routing.** Both machines resolved matching synthetic documents and a legacy idea pointer. We rehearsed editing separate code and private topics and restoring their contents. A duplicate issue, missing owner, incomplete checklist transfer and open dependency stayed visible. The blocked item remained open.
- **Limits.** These were direct exercises of the instructions and offline prompt discovery. They did not run an autonomous agent or change a live tracker. Existing portfolio links were checked separately on the Studio.

The disposable integration checks ended before the first real adoption. Until the provider root exists, `root_unavailable` is expected. Start with a read-only project audit. Keep the existing idea source until its replacement, links and readers have been verified on each intended machine. Review tracker changes separately.

## First existing-project adoption

An existing plain parent with a regular guide, output, a Git checkout and linked worktrees was adopted in place. A second Mac received the shared definition and cloned the default branch. Both Macs passed doctor and a second setup preview proposed no changes. A guide edit on the receiving Mac was verified independently at the source. The installed CLI required no changes.

- **Revision check.** Some guide links initially worked only on the source Mac. Comparing the targets and headings with the revision a fresh clone would receive exposed unpublished documentation. That work was reconciled before setup.
- **Two link bases.** A Markdown link can work from the actual document and fail through a compatibility path. Test both. Use workspace-relative instructions for destinations outside the shared tree if a portable relative link is impossible.
- **Cloud delivery.** Directory entries arrived before some contents were available. Compare actual bytes for the approved transfer and allow time for the receiving side to settle. The archive check compared the file inventory, verified ZIP integrity and resolved the index to its members. Keep the original when a derived copy has been redacted.
- **Regression coverage.** The new existing-parent test exercises refusal to replace a guide, explicit operator preparation, a links-only plan, local edits, a repeated preview and rollback after a later shared edit. The test uses isolated folders and a local Git fixture. It does not require access to cloud storage.

## 0.4.0 manual storage

The layout supplies default policy. Existing projects keep version 1. See [manual local storage](SPEC.md#9-manual-local-storage) for current manifest fields and review boundaries. The implementation separates classification, local review records and native actions. There is no scheduled cleanup or service. The 0.4.0 formula packages the tested source at `88c6f0e`.

### Candidate verification

The MacBook passed 89 tests on Python 3.14, Python lint and formatting, Swift format lint and the offline installed-wheel check. The wheel contains both the specification and the native helper. Read-only checks on two existing MacBook projects used temporary plan storage. The native metadata query accepted eight groups on one project and none on the other. A 2 GB preview correctly stopped short. Neither output preview selected anything. A live open-file check distinguished an open disposable file from a closed one. Tests simulate eviction, Trash, conflicts, refusal and interruption. These initial checks left real projects untouched.

The Swift helper needs the system Swift toolchain. Missing or inconclusive native evidence excludes candidates. Darwin attribute names are an additional veto. Their absence alone cannot establish that Finder pinning is off. A local scan cannot certify every automation dependency. File checks and native calls are separate operations. Perform cleanup while writers are idle.

### Disposable trial procedure

1. Use a fresh, uniquely named test workspace with synthetic data on two Macs. Leave installed clients and existing manifests alone. Give each test batch its own archive child. Include a recently edited file and old files with known hashes. Confirm independent receipt before continuing.
2. Use Finder to keep one file and one entire parent downloaded. Include an opaque package. Confirm direct and inherited pins, packages and files with unresolved upload status stay excluded. Verify that a recent, fully uploaded file can qualify. Age synthetic output by more than seven days for the Trash test. If a pinned item appears eligible, stop before apply and fix the provider guard.
3. On one Mac only, preview one eligible test batch by exact group and apply the printed ID. Check the local placeholder via metadata before reading it. Verify the other Mac retains identical bytes. Restore with Download Now and compare hashes. Try a changed group, stale ID and an open file. Check that an interrupted run requires a fresh assessment.
4. Separately preview one disposable output group. Verify Trash and Finder Put Back, including the untouched output root and other Mac. Leave Trash contents outside the test alone. Run doctor on both Macs. Record results before any formula, skill or installer rollout. Review the first real cleanup separately.

### Two-Mac trial results

The 0.4.0 candidate at `7f9d616` passed the disposable trial on macOS 27.3 and 27.2.1. One Mac used the isolated wheel and the other used a temporary, hash-checked source export over SSH. Both installed CLIs remained at 0.3.1. The test used ten synthetic files and a v1 workspace. Each Mac independently verified the guide, manifest and fixture hashes before and after the trial.

- **Local eviction in both directions.** On the first Mac a 2 MiB file became a zero-block placeholder. On the second Mac the same test with a different 1 MiB file also released all its allocated blocks. In each direction, the opposite Mac retained its original resident file, inode and allocation before any content read. Both downloads restored through the native iCloud download API with matching SHA-256. Volume free space fluctuated independently. Use per-file allocation for this check.
- **Protections.** Finder confirmed Keep Downloaded on a file and a separate ancestor directory on the first Mac. Both groups were excluded even with exact selection. The nested file had no pin attribute of its own. The opposite Mac independently considered both groups eligible. Recent edits, an opaque package, unclassified assets, the guide, manifest and docs stayed excluded.
- **Interruption.** A changed scratch file invalidated the plan. A held-open middle file produced done, interrupted and skipped across three groups. Retrying the old ID failed. A new preview omitted the evicted file without rehydrating it. The recovered bytes matched.
- **Scratch and retirement.** An unreviewed output directory required explicit selection. Finder Put Back recovered the exact 1 KiB test file with its original inode and hash. The second Mac's output stayed empty. Both diagnostics passed. Both Macs confirmed the synthetic workspace and temporary plan state were gone after test teardown.

No live provider failure or conflict was induced. Those refusal cases remain simulated. Recheck the pin behavior after platform changes. Review the first real selection and dependencies separately before applying.

## 0.4.1 storage policy

The only manifest version is 1. Storage rules are optional. The experimental second schema from 0.4.0 is retired. Anyone who tried it should first upgrade all readers, then change the version to 1 and retain the storage object. No automatic manifest writes occur.

Inventory walks the metadata of resident package contents and hidden files even for excluded groups. Symlinks count once and never expand the measurement to external targets. Offline directory placeholders report their local allocation and a gap for unavailable internal sizes. The command does not hydrate them to populate totals. With a cloud-only workspace definition the scanner reports sizes but withholds eligibility.

The seven-day minimum applies only to local output Trash. Every iCloud download still needs current provider confirmation at preview and apply. An older successful upload cannot authorize a modified file. The CLI never deletes shared files.

## 0.4.2 cleanup performance and safety

A cloud apply starts one short-lived eviction helper after the read-only inventory. Python sends one group at a time over a private socket pair. The helper confirms the request number and file count only after the last successful operation. A failed request, invalid response or timeout stops the run. An interruption can leave some downloads removed. Inspect local state and preview again. There is no listener, service, speculative queue or automatic retry.

The link scan uses directory entry types to avoid repeated metadata queries for ordinary files. Every group still gets fresh checks for open files, workspace identity, policy, inbound links, group membership and pins. Neither an open-file snapshot nor an upload result is reusable between groups. Swift checks the current iCloud state, package ancestors and exact file identity at each operation. Local output uses the separate Trash path. Avoid concurrent writers and inspect partial results.

### Reproducing the comparison

Use a fresh disposable project on two Macs. Verify the original bytes on both before exercising download removal in either direction. Use two equivalent batches of ten archive groups containing two resident 32 KiB files each. Time apply with a fresh preview per batch. Repeat in reverse order to expose provider variability. Keep the other device's copies resident and restore the test downloads before comparing all bytes. Never benchmark on real project data.

The 51-file fixture included those batches, three interruption groups, protected and unclassified files, documentation, the guide and manifest. Each normal batch released all 655,360 allocated bytes. On one Mac, 0.4.1 took 81.8 seconds and the candidate took 28.9 seconds. On the other, the first comparison was 13.2 versus 10.1 seconds. With the final wheel first, the latter Mac took 11.2 seconds on 0.4.2 and 10.9 seconds on 0.4.1. These small samples include variable provider latency. The repeatable improvement is one eviction helper launch per plan instead of one per group.

On both Macs, an open file in the middle group interrupted the plan and left the last group untouched. The previous plan failed on retry, and a fresh preview completed the remaining groups. Each device retained all 51 original files while the other removed local downloads. Restored bytes matched on both. The native helper rejected an intentionally stale timestamp and left the next file alone. Provider conflicts and protocol failures were simulated. The suite includes 104 tests and a separate offline installed-command check.

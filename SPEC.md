# Project Workspaces v1

**[Approved design](https://github.com/cameronehrlich/project-workspaces/issues/1)** · macOS · Python · Homebrew or uv

Open the same project on either Mac. Git supplies the code, a shared folder carries project knowledge, and each Mac owns its working copies and disposable output. The CLI creates and checks the layout. A companion skill helps people adopt it and put misplaced files back where they belong.

## 1. One project, one folder

```text
~/paper-plane/                            Local on each Mac
├── AGENTS.md → shared/AGENTS.md
├── shared → <shared-root>/paper-plane/
├── app/                                  Required Git checkout
├── api/                                  Starts on development
├── website/                              Optional Git checkout
└── output/                               Disposable local files
```

```text
<shared-root>/paper-plane/                Shared between Macs
├── project.json
├── AGENTS.md
├── docs/                                 Optional
├── assets/                               Optional
└── archive/                              Optional, available on demand
```

The parent is a plain local directory outside Git and cloud sync. Each Mac creates a link named `shared` to its local copy of the shared folder and a relative link from `AGENTS.md` to `shared/AGENTS.md`. The shared root defaults to **Projects in iCloud Drive**. Set `PROJECT_SHARED_ROOT` to an existing absolute directory to use another provider. Interactive init can offer to create only the final Projects folder in an existing iCloud Drive. Other modes require an existing root. Never silently substitute a local directory.

Use this layout even for one repository. A new project can start with just the two shared files. Local checkout names, display names and remote names can differ. Keep checkouts directly under the parent in v1. Reserved names apply only at that level. A repository can have its own `shared/` or `AGENTS.md`.

## 2. Where files belong

| Material | Home |
| --- | --- |
| Code, tests, fixtures, build inputs and instructions tied to a revision | Owning Git repository |
| Approved project decisions, research, campaign drafts and design sources | `shared/` |
| Rarely used, durable files suitable for cloud storage | `shared/archive/` |
| Reproducible exports, test results and scratch files | Local `output/` |
| API keys, signing passwords and other compatible secrets | A synced Keychain or approved secret store |
| Approved file credentials such as service-account JSON and signing keystores | One optional `shared/private/` directory on a trusted personal provider |
| Sign-in sessions, live databases, service state, restricted records and machine caches | Their existing service or separately approved storage |

Deleting all of `output/` should cost only the time to regenerate it. Existing folders may contain unique evidence. Review their contents before adopting this rule. Only an explicitly applied output plan can send disposable entries to macOS Trash. Shared data never goes to Trash.

## 3. The manifest

Keep one UTF-8 `project.json` per shared project folder. Version 1 requires the four fields below and accepts an optional storage policy. Use `project init` and `project add` to register repositories. Hand editing is optional. Use a string for a required checkout on the remote default branch and an object for exceptions.

```json
{
  "version": 1,
  "slug": "paper-plane",
  "name": "Paper Plane",
  "repositories": {
    "app": "example-org/paper-plane",
    "api": {
      "repo": "example-org/paper-plane-server",
      "branch": "development"
    },
    "website": {
      "repo": "example-org/paper-plane-web",
      "optional": true
    }
  }
}
```

- `version` must be the integer 1. Section 9 describes the optional `storage` object. The `slug` matches the shared directory and uses lowercase ASCII letters, digits and single separating hyphens. `name` is a nonempty display name.
- `repositories` maps a local directory name to a repository string or an object. In an object, `repo` is required, `branch` is an optional Git branch name and `optional` is a Boolean that defaults to false. An empty map is valid.
- Use GitHub `owner/repo` or GitLab.com `gitlab.com/namespace/repo` in either form. Include all subgroups, as in `gitlab.com/group/team/repo`. GitLab support requires 0.6.0 or later on each Mac. The path after the host is limited to 1,024 characters. Each component is up to 255 ASCII letters or digits with optional single separators (`.`, `_`, `-`) between runs. Exclude `.git` and `.atom` suffixes. Other hosts are unsupported.
- `branch` selects the initial working branch for a **new clone only**. If omitted, use the remote default. Fail if the named remote branch is missing, even if a tag matches. Never change remote settings or switch an existing checkout.
- Reject duplicate keys, unknown fields or versions, invalid types, unsafe Git arguments, URLs, credentials and executable instructions. Validate local names as single visible path components. Reject path escapes, case or Unicode collisions and reserved names (`shared`, `output`, `AGENTS.md`) at the workspace root.

## 4. Command contract

| Command | Behavior |
| --- | --- |
| `project list [--json]` | Discover projects one level below the shared root. Report local presence. Flag invalid or unavailable definitions individually and continue listing other projects. |
| `project init [slug] [--repo REPOSITORY] [--no-input]` | Create a new shared definition, guide, local workspace and any requested clones. Refuse an existing folder on either side. |
| `project add [slug] REPOSITORY [--as KEY] [--branch NAME] [--optional]` | Register a repository and check or clone it. Omit the slug inside the local workspace or one of its checkouts. |
| `project setup <slug> [--repo <key>] [--dry-run] [--json]` | Read an existing shared manifest and guide. Create missing local directories, links and required checkouts. Leave shared files unchanged. |
| `project doctor <slug> [--json]` | Check the manifest, both links, readable nonempty guide, local output directory, checkout identities and local Git state. A missing optional checkout is informational. Local edits are warnings. A broken layout is an error. |
| `project audit <folder> [--json]` | Inventory a local parent, including a legacy name, without requiring shared storage. Run local diagnostics when the definition is available. |
| `project verify <slug> [--file docs/FILE] [--against RECEIPT] [--json]` | Capture selected hashes and Git commits. Supply a second capture for comparison. |
| `project report <slug> [verify options] [--before AUDIT] [--moved FROM TO] [--retained NOTE] [--exception NOTE] [--rollback NOTE]` | Combine verification, inventory, optional top-level changes and separately labeled operator notes. |
| `project recovery SLUG` or `project recovery --all` | Review restore risks, live remote branch tips and available iCloud upload metadata. Accept `--offline` to omit remote queries and `--json` for findings. |
| `project portfolio [--offline] [--against RECEIPT] [--runtime SLUG=FOLDER] [--json]` | Combine recovery, storage, starting branch comparisons and an optional second Mac's portfolio receipt. Read-only. |
| `project storage SLUG` or `project storage --all` | Inspect groups or summarize local allocations across projects. |
| `project clean SLUG [--target 2GB] [--group NAME ...]` | Preview removal of eligible local iCloud downloads. |
| `project clean SLUG --output [--group NAME ... or --reviewed]` | Preview moving approved disposable output to Trash. |
| `project clean SLUG --apply PLAN_ID [--progress]` | Recheck and execute the reviewed local selection. |
| `project spec` | Print this release’s bundled specification offline. |
| `project --version` | Print the installed CLI version. |

**Initialization.** In an interactive terminal, init prompts for a missing slug and accepts one GitHub or GitLab repository per line. A blank repository ends input. Each checkout uses the final path component as its folder. Use add for aliases, reserved names, optional checkouts and initial branches. For scripts provide a slug and repeat `--repo REPOSITORY` or use `--no-input` to create an empty workspace. Explicit repositories, JSON, previews, redirected input or redirected output suppress prompts. If a clone fails after creation, review the partial checkout before retrying with setup.

**Adding a checkout.** A matching origin is reused in place. Conflicting names, links and origins block registration. Add checks or clones the requested repository before atomically replacing the shared definition. It detects changes during cloning and serializes local writes. Use one writer across Macs and wait for sync before another edit. If registration fails after cloning, review the local checkout and retry add. Repeating an identical registration preserves its contents. `--optional` registers without cloning. On other Macs use setup after the updated definition arrives.

**Transport.** Init, add and setup support `--https` for HTTPS clones on both hosts on that invocation. SSH remains the default. Transport is a per-Mac choice. Existing origins are preserved.

**Selection.** Setup always includes required repositories. Repeat `--repo` to add optional ones by local key. Deduplicate keys and reject unknown keys before writing. For example, `project setup paper-plane` creates `app` and `api`. A later `project setup paper-plane --repo website` adds the website. Ordinary setup then leaves all three in place.

**Partial clones.** New checkouts from init, add and setup request `--filter=blob:none` over either transport. Git downloads the selected revision's files during checkout and can fetch older file contents later. Commit history remains available. A server that ignores the filter may return a complete clone. Preserve existing clones. Local checks disable lazy fetching.

**Execution.** Init, add and setup write by default. Add `--dry-run` to perform the same local checks and preview destinations, sources, initial branches, skips and blockers without writing, cloning or contacting either host. Identify remote assumptions as unverified. A valid preview may include missing items the command would create. Cleanup previews store a local plan. Cleanup with `--apply` can change local availability or move disposable output to Trash. Other commands are read-only. The storage provider may download requested files on read.

**Preservation.** Validate the full local plan first. Recheck targets before each write and stay within the intended roots. Refuse conflicting files, unexpected symlinks, overlapping roots, a Git checkout as the parent and wrong origins. Recognize equivalent SSH and HTTPS origins only when the host and entire namespace and repository path match. Preserve unrelated folders, edits, branches and previously cloned repositories, even if the manifest changes. Repeat setup on a complete workspace without changes.

**Recovery.** On failure, report completed work, the blocker and the next safe step. Leave partial work intact. Never overwrite a partial checkout. Once the shared definition is complete, use setup to finish a missing local layout. An incomplete shared definition requires review.

### JSON and exit status

`--json` requests structured output and suppresses prompts. It does not prevent writes. Use `--dry-run --json` for provisioning previews. For cleanup, `clean SLUG --json` previews by default and saves a local review record when a plan is available. Scripting and GUI clients should inspect structured fields rather than parse the human messages.

Return one UTF-8 JSON object on stdout, including on failure for commands supporting JSON. Keep progress on stderr. Omit credentials, raw Git logs and file contents.

| Field | Contract |
| --- | --- |
| `schema_version`, `command`, `dry_run` | Integer `1`, subcommand name and Boolean preview flag. This version describes the response independently of the manifest. |
| `projects` | Array of projects with `slug` and `status`. List distinguishes `available` from locally `present`. Provisioning reports `planned` for a valid preview and `ready` for success. Doctor uses `ready` on success. Audit uses `inventoried`. Verify and report use `captured` for local evidence or `matched` for a successful comparison. Use `blocked` for an error or `partial` if some changes were made before failure. |
| `actions` | Section 9 describes cleanup actions. For init, add and setup use an ordered array. Each entry identifies `kind` (`mkdir`, `write`, `update`, `link`, `clone`), `root` (`local` home or `shared` root), relative `path` and `status` (`planned`, `done`, `skipped`, `blocked`, `failed`). Include `key` and `repo` for registration updates, `target` for links and `repo` and requested `branch` for clones. A null branch means remote default. |
| `findings` | Array of stable `code`, `severity` (`info`, `warning`, `error`) and `message` with affected `slug` and relative `path` when known. Include remediation for blockers. |

Always emit all arrays, using `[]` when empty. Read-only commands have no actions. A preview never reports completed writes. Unchanged paths may be omitted. Use `skipped` for unselected optional clones and `blocked` for actions prevented by an error. Exit **0** for success, warnings or a valid preview, **1** for a validation or operational failure, and **2** for invalid command usage.

## 5. Working on two Macs

- Open the parent for project-wide sessions. Express guide paths relative to the workspace root. Edit the real `shared/AGENTS.md` so editors cannot replace the link. Keep repository-specific guidance in each checkout.
- Keep the two shared files and active documents downloaded. Use the provider’s on-demand feature for archives where available. Keep independent backups. Discovery and diagnostics avoid recursively reading assets or archives.
- The provider controls synchronization. Check the receiving Mac before an important handoff. Local health cannot prove another device received an edit. Local checks never fetch, pull, push or treat cached remote references as current.
- Provisioning uses existing Git authentication. It never runs project scripts, installs services, changes credentials or download settings, or rearranges an existing project.

## 6. Scope and acceptance

Implement `project` in Python with the standard library by default. Install the Homebrew formula or use `uv tool install` from a reviewed Git commit. Bundle this exact `SPEC.md` for offline use. Installation, help, version and spec must work without a shared drive or a workspace checkout. Personal manifests stay outside the distribution.

Validate on a disposable two-Mac workspace before adopting a real project. Test offline access, instruction discovery, a received edit, removing and restoring a local archive download, optional and preferred-branch clones, JSON previews, actual changes and failures, preservation of existing work, refusal of unsafe paths and a repeat run with no changes.

## 7. Workspace skill

The [v1 companion skill](https://github.com/cameronehrlich/project-workspaces/issues/8) is optional to install. The CLI works independently.

1. **Audit** by default. Check the layout, instructions and relevant files. For legacy projects without a manifest, inventory the existing paths before using CLI diagnostics. Distinguish verified drift from judgment calls.
2. **Plan** migrations or repairs. Map each source to its destination, rationale, affected references, verification and rollback. Cover single-repo parents, nested layouts, inconsistent names, compatibility links, private docs repositories and local-only Git history.
3. **Repair** only the approved scope. Recheck for concurrent work, preserve history, update affected links and local references, verify the files and rerun diagnostics. Report unresolved external dependencies. Never assume authority to publish, retire a repository or upload restricted material.

A migration can start with the existing docs in Git. Move only material whose ownership and sharing requirements support it. Keep task tracking and conversation summaries in their existing tools.

## 8. Migration evidence

### Migration checklist

Use this for an existing project, including one already set up on one Mac. Agree on the project, devices, sources and permission boundaries first. Start read-only. Run the relevant checks again if a writer changes the source. None of these checks grants permission to publish, delete, change access, run live jobs or transfer secrets.

1. **Discover on both Macs.** Use current and former names, domains, repository names and app identifiers. Search relevant user folders, cloud storage (including old code folders), archives, agent work folders, company records, sibling repos, prototypes and review sites. Start with names and metadata. Include legacy outputs, hidden config and ignored paths. Record each scope as searched with results, searched with no matches, inapplicable with reason, or blocked. Respect access and package boundaries.
2. **Reconcile Git.** Confirm ownership and check for active writers. Compare every checkout with its intended live remote and branch where authorized. Account for alternate clones, worktrees, open pull and merge requests, branches, stashes, tracked edits and unique untracked or ignored work. Look for squash merges before calling work unpublished. Preserve uncertain work. Publishing and branch retirement need their own authority.
3. **Decide ownership.** Inspect tracked docs and assets even in clean repos. Keep revision-bound material in Git. Route approved private decisions, reusable originals and historical evidence to shared docs, assets and archive respectively. Keep company records with their owner. Check both old and new output for unique inputs, symbols, patches and evidence. Identify how to regenerate anything called disposable.
4. **Check credentials.** Inventory requirements and consumers without values. Apply the recovery rules below. Distinguish synced keys, approved private files, per-device sign-ins and server state. For authorized transfers test each consumer on its intended machines without exposing secrets. Check generated copies and backups. Report provider acceptance separately from local access.
5. **Consolidate.** Group each source under one decision: keep in place, move, archive, consolidate, regenerate, retire or pending review. Record the authoritative destination, readers, rollback and evidence. Compare original bytes against the receiver, including archive members. Resolve dependencies before retiring anything. After separately approved cleanup, rescan old locations, references and consumer fallback paths. Recheck retained copies. Keep unresolved originals.
6. **Validate from both Macs.** Compare Git revisions, shared documents and the full transferred inventory independently. Check upload, conflicts and recovery findings. Follow the guides as a new user. Test representative offline workflows, links and automation inputs. Compare running jobs' working directories with saved configuration before retiring old paths. Document untested live operations separately.

#### Retire temporary checkout links

Keep the workspace’s `shared` and `AGENTS.md` links. Use the physical checkout for new readers. If a migration needs a compatibility link at an old checkout path, record its target, device, remaining consumers and removal condition.

For each device, check launchers, virtual environment activation and entry points, shell and editor settings, working directories, jobs, guides and scripts. Check both literal and constructed paths. With approval, verify the link and target again, set aside only the old link and rerun the affected checks with the alias absent. Confirm the canonical checkout is unchanged. Restore the link only if the old path is vacant and its target still matches. Never remove the directory behind it.

Record the outcome for each device. A link retained for a live dependency needs an owner, reason, recovery path and a specific retirement check. Unknown consumers or untested dependencies remain open even if `project doctor` passes.

### Completion criteria

Report the highest supported milestone and the exact scope. These are human conclusions, independent of CLI exit status.

| Milestone | Evidence required |
| --- | --- |
| Workspace ready | Intended local layouts, links and required checkouts work. |
| Migration verified | Also confirmed delivery of the identified material and tested the relevant readers and workflows. |
| Migration complete | Also accounted for every in-scope source and warning, confirmed legacy dispositions, and resolved every migration decision. |

An inaccessible source, incomplete search, pending cleanup or unresolved conflict blocks completion. A deliberate local exception needs an owner, reason and recovery path. A missing receipt blocks verification. Record gaps with the next action. Keep the current outcome in the existing private workspace guide when authorized. Exclude secrets and restricted details. Sync is not an independent backup.

### What the commands check

Audit takes one visible folder name under the home directory. It records visible parent entries and the number of immediate output entries, flagging common script and Markdown filenames for review. It checks Git at the parent, children and one additional level, stopping at child checkouts. It skips symlink traversal, hidden folders, shared storage and common build, cache and archive trees. Check deeper sources, unique output and hidden instructions separately. Local commits count commits reachable from local branches and HEAD outside cached remote refs. Review the dirty flag, worktrees and stashes separately. This is a triage aid. It cannot establish current remote state or whether a file is safe to delete.

Verify runs local diagnostics, records the UTC capture time and hashes the shared manifest and guide with SHA-256. Repeat `--file docs/FILE` to include selected downloaded regular documents under the shared folder. Use the same selection on each Mac. Verification records HEAD for each declared checkout and flags local edits. Required commits must match. An optional checkout present on only one Mac is skipped with a finding. Dirty work remains outside the comparison.

Pass the other Mac's fresh, trusted `project verify --json` capture to `--against`. Report accepts the same input. A different selection, hash or shared checkout revision blocks the comparison. No command infers a sender, freshness or synchronization from the input. Obtain evidence independently on the intended machine. Review both timestamps and all warnings. The CLI opens no network connection to the peer.

Report accepts an earlier successful `project audit --json` for the same folder via `--before`. It compares visible parent entries by name and type. Repeat note options to describe moves, retained paths, exceptions and recovery steps. These statements are operator evidence. The report never infers a move or deletion from a renamed entry. Without a peer capture, report flags delivery as unverified.

Receipt inputs accept one UTF-8 JSON object up to 1 MiB each, from a regular file or `-` for standard input. Only one input may use standard input. Keep names, hashes and notes private. Exclude secrets and customer details. These commands write only to stdout.

## 9. Manual local storage

Use `project storage --all` to compare projects, then `project storage SLUG` to review groups. Both are read-only. Use Finder **Download Now** for missing offline essentials and **Keep Downloaded** if you need them to stay available. The tool never changes pins. Keep independent backups of irreplaceable files.

### Defaults and optional overrides

- Protect the guide, manifest, docs and skills. Keep restricted material, signing inputs, known linked dependencies and unknown locations out of cleanup. Record job inputs explicitly. Scanning local links cannot identify every reader, especially jobs and references inside Git.
- Consider shared archive groups first, then explicitly approved assets. Require positive iCloud confirmation for the current version of every resident file, both during planning and immediately before eviction. A previous upload cannot qualify a later edit. No minimum age applies to removing downloads. Largest local allocation wins within a class. Edit time cannot establish last use. Verify receipt of recent migrations on the other Mac separately.
- Select immediate archive and asset children, splitting `archive/artifacts`, `assets/marketing` and directories containing narrower rules into independent batches. Do not split opaque packages. Skip groups with unsafe links, checkouts, mounts, hard links, special files or protected content. Measure protected groups by metadata, including hidden files and package contents. Count a link itself without following it and deduplicate hard-linked files. Report offline directory and mount boundaries as measurement gaps. Never download content to measure it.
- Count local blocks, logical size and cloud-only bytes separately. A target uses positive decimal B, KB, MB, GB or TB. Stop after the first whole group meeting the target. Report overshoot or shortfall. Shared blocks, compression and concurrent writes make actual free-space changes uncertain.

Existing manifests need no edits. Keep version 1. Upgrade all readers to 0.4.1 or later before adding this optional fifth field. Both lists are optional. Init still creates v1 and add preserves existing rules.

```json
"storage": {
  "keep": ["assets/video/current", "archive/automation"],
  "on_demand": ["assets/video"]
}
```

Use literal shared-relative paths below `assets/` or `archive/`. Directory rules include descendants. No wildcards, traversal, hidden components or duplicate normalized paths. Keep and safety exclusions take precedence. Check warnings for unmatched rules. Overrides cannot grant permission to touch local output.

### Preview, apply and recovery

1. Inspect the workspace. For example, `project clean paper-plane --target 2GB` previews removal of downloads. Repeat `--group NAME` to narrow the preview to known eligible names. Review its actions and any jobs that use those paths. The default iCloud Drive Projects root is the only supported eviction provider. Other roots allow shared inventory only.
2. For scratch use a separate `project clean paper-plane --output --group run-001`. Review existing output before bulk selection. Patches, scripts and symbols are review hints. Move anything unique separately. Output groups with any file or directory modified in the last seven days stay protected from Trash, including explicit group selections. Only after reviewing the entire directory, use `--output --reviewed` and apply that plan to mark the local directory reviewed. Unsafe groups prevent that mark. Replacing the directory requires another review. Later `--output` previews can select ordinary scratch. No bulk action runs automatically.
3. Use the printed `project clean paper-plane --apply PLAN_ID` within 15 minutes. Only reporting flags may accompany it. Owner-only state under `~/.project-storage` retains the latest plan per project and mode. Plans bind the selection, policy, directories, identities and file metadata. Recheck workspace health, selected groups, open files and provider state. Stop on uncertainty, including a missing native helper. Avoid concurrent writers. Operations can stop partway through a group. Inspect storage again before retrying.
4. Cloud mode requires macOS with Swift available. It checks upload, conflict, transfer and purgeability metadata, rejects observed pins and uses only Foundation local download eviction for resident regular files. A pending result means the local blocks may still be present. Use Finder **Download Now** to restore. Output mode uses only macOS Trash for immediate children of the real local output directory. Use **Put Back** while available. Trash retains disk space. The tool never empties it or falls back to permanent deletion.

During apply, human-readable progress goes to stderr at the start, at group boundaries about every two seconds and after the last group. A large group can take longer between updates. Counts include pending groups, while completed bytes include only groups marked done. Use `--json` for a single final report or `--json --progress` to also show progress on stderr.

Cloud apply uses one temporary Swift process. It accepts only the current group after fresh checks for open files, links, policy and membership. It rechecks each file's identity and iCloud state immediately before removing its download. A timeout, unexpected reply or refusal stops the run. No later group is queued. Inspect partial results, then preview again before retrying.

All storage commands accept `--json`. An inspected project includes byte totals, per-group reasons and a partial-estimate flag. Cleanup includes selected bytes, target differences if applicable, and a plan ID for actionable previews. Ordered actions identify the kind (`evict` or `trash`), relative path, root, bytes and status (`planned`, `skipped`, `blocked`, `interrupted`, `pending` or `done`). Check findings even on partial success. Completed bytes, observed released allocation and the change in volume free space measure different things.

## 10. Recovery check

Run `project recovery --all` on each Mac. It checks the projects visible one level below the configured shared root, including definitions without a local parent. Use `project recovery SLUG` for one project. It makes no workspace, Git, Keychain or cloud changes, saves no plan and runs no cleanup.

- Read the v1 definition and active guide when local. For a local workspace, reuse doctor checks. Flag extra local entries, suspicious links and absolute Mac home paths in the guide. A missing local parent is normal on a new Mac. A cloud-only definition limits the checks possible on that Mac.
- For each required or locally installed optional repository, query the declared repository on its host using noninteractive SSH with strict host key checks. Compare the default or requested starting revision with the checkout when present. Never clone, fetch or push. `--offline` skips those queries and leaves remote status unknown. Count stashes, extra worktrees and commits outside cached remote refs separately. Stale refs and squash merges can cause warnings. Inspect other worktrees individually.
- For regular shared files under the default iCloud root, check current identity and upload, error and conflict metadata. Skip symlinks, offline directories and opaque package contents. Report gaps, pending uploads and unavailable metadata. Other providers have unverified upload state. Cloud-only files may have confirmed uploads. This check does not compare device contents.
- Use filename hints for possible credentials in registered checkouts, including ignored names, shared files outside `private/` and direct local entries. Report counts only. Never read private file contents or Keychain values for this check. Do not scan local output, which is disposable by contract. A generic name can evade detection. Review ignored work and credential requirements separately.

Terminal output summarizes exceptions. JSON adds `local`, `files_checked` and `uploaded` per project. `checked` means the implemented checks found no warnings for a local workspace. `available` means the same for a shared definition without a local parent. `review` indicates warnings, `unknown` indicates incomplete evidence and `blocked` indicates an error. Inspect findings even on exit 0. A successfully uploaded file may still be deleted everywhere by sync. These checks cannot discover missing projects, deleted files, omitted credentials or unsaved service state. Keep independent backups and test restoration separately.

Use `shared/private/` only when the provider, sharing permissions and account recovery arrangements are appropriate for the files. Its name conveys no access control. Keep file credentials together there, directly under that directory. Keep passwords in Keychain. Keep all of `private/` outside cleanup and ordinary content inspection. Add short, value-free recovery steps in `shared/AGENTS.md` when needed. No manifest extensions, credential registry or automatic imports are required.

## 11. Portfolio review

Run `project portfolio --json` on the source Mac. Keep the receipt private. On
the receiving Mac run `project portfolio --against RECEIPT --json`. A trusted
transport can stream the first result into `--against -`. Inspect both exit
codes, timestamps and findings. A peer receipt cannot select local files,
servers or commands. The same 1 MiB limit as verify applies.

- The recovery checks run once. Use `--offline` to omit live Git queries.
  No checkout is fetched or switched. The Git summary compares each HEAD
  with the declared starting tip. Counts require local history. An absent
  tip object or shallow history can leave the relationship unknown. An
  identical tree can have a different history. Review side branches separately.
- `comparison` covers SHA-256 of the guide and manifest, a combined digest of
  visible regular-file relative names and lengths, required HEADs, and optional
  HEADs present on both Macs. A match can coexist with dirty worktrees and
  recovery warnings. Other files can have equal sizes and different content.
  Use verify for selected documents and independent hashes for migrations.
  Review unreadable files, links and opaque packages separately. Package upload
  status covers the boundary only. Private contents stay unopened. Cloud issues
  include paths for ordinary docs only. Keep receipts private.
- On the service host, repeat `--runtime demo=demo/service` or
  `--runtime demo=service-folder` to check for an expected local directory
  under the home folder. This presence check never starts a service,
  changes the manifest or suppresses warnings.
- `space` separates eligible downloads from additional asset estimates under a
  hypothetical on-demand policy. The latter includes fresh structural and
  provider checks. Review pinned files, active readers and incomplete scans.
  Output hints cover media, code, symbols, patches, archives and literal
  references in selected tracked text. They miss computed paths, external jobs
  and open files. Even an unflagged folder needs a known regeneration path.
  The report creates no plan, removes no downloads and grants no cleanup.
- The Time Machine result reports only whether a destination is configured.
  Verify recent backups and test a restore separately. Include downloaded
  project material and consistent exports of service state in that check.

# Project Workspaces v1

**Draft for [owner review](https://github.com/cameronehrlich/project-workspaces/issues/1).** No implementation yet.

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

The parent is a plain local directory outside Git and cloud sync. Each Mac creates its own two links. The shared root defaults to **Projects in iCloud Drive**. Set `PROJECT_SHARED_ROOT` to an existing absolute directory to use another provider. If the root is unavailable, explain how to prepare it. Never silently substitute a local directory.

Use this layout even for one repository. A new project can start with just the two shared files. Local checkout names, display names and GitHub names can differ. Keep checkouts directly under the parent in v1.

## 2. Where files belong

| Material | Home |
| --- | --- |
| Code, tests, fixtures, build inputs and instructions tied to a revision | Owning Git repository |
| Approved project decisions, research, campaign drafts and design sources | `shared/` |
| Rarely used, durable files suitable for cloud storage | `shared/archive/` |
| Reproducible exports, test results and scratch files | Local `output/` |
| Credentials, live databases, service state, restricted records and machine caches | Their existing Keychain, service or approved storage |

Deleting all of `output/` should cost only the time to regenerate it. Existing folders may contain unique evidence. Review their contents before adopting this rule. Neither setup nor diagnosis deletes anything.

## 3. The manifest

One UTF-8 `project.json` per shared project folder. A string is enough for a required checkout on the remote default branch. Use the object form for exceptions.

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

- `version` is the integer 1. The `slug` matches the shared directory and uses lowercase ASCII letters, digits and single separating hyphens. `name` is a nonempty display name.
- `repositories` maps a local folder name to a GitHub `owner/repo` string or an object with required `repo`, optional `branch` and `optional` fields. `optional` is a Boolean that defaults to false. An empty map is valid.
- `branch` selects the initial working branch for a **new clone only**. If omitted, use the remote default. Fail if the named remote branch is missing, even if a tag matches. Never change GitHub settings or switch an existing checkout.
- Reject duplicate keys, unknown fields or versions, invalid types, unsafe Git arguments, URLs, credentials and executable instructions. Validate local names as single visible path components. Reject path escapes, case or Unicode collisions and reserved names (`shared`, `output`, `AGENTS.md`) at the workspace root. Names inside a repository are its own concern.

## 4. Command contract

| Command | Behavior |
| --- | --- |
| `project list [--json]` | Discover immediate shared project folders and report local presence. Flag unavailable or invalid manifests individually. |
| `project init <slug> [--dry-run]` | Create a new shared folder with a minimal manifest, name derived from the slug, empty repository map and starter guide. Create its local parent, links and output directory. Refuse existing project folders. |
| `project setup <slug> [--repo <key>] [--dry-run]` | Provision missing local layout and required checkouts. Repeat `--repo` to include optional checkouts by their manifest keys. Reject unknown keys before writing. |
| `project doctor <slug> [--json]` | Check manifest, links, guide readability, output directory, checkout identities and local Git state. Report missing optional checkouts as information, local edits as warnings and broken layout as errors. |
| `project spec` | Print the bundled specification offline. |
| `project --version` | Print the installed CLI version. |

For the example above, `project setup paper-plane` provisions `app` and `api`. Later, `project setup paper-plane --repo website` adds the website. A subsequent ordinary setup leaves it alone.

**Write behavior.** Init and setup execute by default. With `--dry-run`, run the same local checks and show intended paths, sources, branches, skips and blockers without writing or cloning. Mark remote checks as unverified. All other commands are read-only. A provider may download requested files when read.

**Preservation.** Validate the plan before writing and recheck destinations at use. Confine writes to the intended roots. Refuse conflicting files, unexpected links, a Git checkout as the workspace parent, overlapping storage roots and wrong remotes. Recognize equivalent GitHub SSH and HTTPS origins. Preserve matching checkouts, branches, edits, extra directories and optional clones. Never remove a checkout dropped from a manifest. Repeating a successful setup makes no changes.

**Failures.** Report completed steps, blockers and safe next actions. Preserve partial work. Never overwrite a partial clone. Missing required inputs and failed operations return nonzero. A valid preview can show missing items that setup would create. Warnings alone succeed.

**Machine-readable output.** With `--json`, write one JSON object to standard output, including on a diagnostic failure. Include `schema_version` (1), `command`, `projects` and `findings`. Use arrays for `projects` and `findings`. Each project has a `slug` and `status`. Each finding has a stable `code`, `severity` (`info`, `warning` or `error`), `message` and, when known, a `slug` and relative `path`. Keep progress off standard output. Omit credentials and raw file contents.

## 5. Working on two Macs

- Open the parent for project-wide sessions. Express guide paths relative to the workspace root. Edit the real `shared/AGENTS.md` so editors cannot replace the link. Keep repository-specific guidance in each checkout.
- Keep the two shared files and active documents downloaded. Use the provider’s on-demand feature for archives where available. Keep independent backups. Discovery and diagnostics avoid recursively reading assets or archives.
- The provider controls synchronization. Check the receiving Mac before an important handoff. Local health cannot prove another device received an edit. Local checks never fetch, pull, push or treat cached remote references as current.
- Provisioning uses existing Git authentication. It never runs project scripts, installs services, changes credentials or download settings, or rearranges an existing project.

## 6. Scope and acceptance

Ship a standalone CLI installable from a pinned Git revision. Bundle this same document for offline use. Installation must work before the shared drive is available. Keep personal manifests outside the distribution.

Validate on a disposable two-Mac workspace before adopting a real project. Test offline access, instruction discovery, a received edit, archive removal and restoration, optional and preferred-branch clones, both dry runs, JSON diagnostics, preservation of existing work, refusal of unsafe paths and a repeat run with no changes.

## 7. Workspace skill

The [v1 companion skill](https://github.com/cameronehrlich/project-workspaces/issues/8) is optional to install. The CLI works independently.

1. **Audit** by default. Check the layout, instructions and relevant files. Distinguish verified drift from judgment calls.
2. **Plan** migrations or repairs. Map each source to its destination, rationale, affected references, verification and rollback. Cover single-repo parents, nested layouts, inconsistent names, compatibility links, private docs repositories and local-only Git history.
3. **Repair** only the approved scope. Recheck for concurrent work, preserve history, update affected links and local references, verify the files and rerun diagnostics. Report unresolved external dependencies. Never assume authority to publish, retire a repository or upload restricted material.

A migration can start with the existing docs in Git. Move only material whose ownership and sharing requirements support it. Keep task tracking and conversation summaries in their existing tools.

**Future idea.** If delayed handoffs become a recurring problem, consider `project verify` to compare selected active files with a trusted second Mac. Avoid downloading archives. This would check delivery without taking over synchronization. A GUI, background daemon and custom sync engine are outside v1.

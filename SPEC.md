# Project Workspaces v1

**Draft for review.** This document proposes the behavior of the `project` command on macOS. Implementation starts after the owner approves the design in [issue #1](https://github.com/cameronehrlich/project-workspaces/issues/1).

## 1. One project, one folder

Open `~/<slug>/` on either Mac. The paths are familiar, the repositories can be on different branches, and both Macs use the same project instructions.

```text
~/paper-plane/                         Local folder on each Mac
├── AGENTS.md → shared/AGENTS.md
├── shared → <shared-root>/paper-plane/
├── app/                               Independent Git checkout
├── website/                           Independent Git checkout
└── output/                            Disposable local files
```

```text
iCloud Drive/Projects/paper-plane/      One shared project folder
├── project.json
├── AGENTS.md
├── docs/                              Optional
├── assets/                            Optional
└── archive/                           Optional
```

The parent stays outside Git and cloud sync. Its two links are local to each Mac. The shared folder holds the real files. The default shared root is **Projects in iCloud Drive**. Set `PROJECT_SHARED_ROOT` to an absolute path to use another existing directory on this Mac. If the root is unavailable, workspace commands explain how to locate or prepare it. Never silently substitute a local directory.

## 2. Where files belong

| Question | Home |
| --- | --- |
| Does a particular revision need this file to build, test, ship or explain the code? | Its Git repository, including any repository-specific instructions. |
| Should both Macs have this durable project material? | `shared/` for approved documents, decisions, designs, research and working assets. |
| Is it valuable but rarely used? | `shared/archive/` for historical material suitable for cloud storage. |
| Could the entire directory be deleted and regenerated without loss? | `output/` for local exports, test results and scratch files. Move unique evidence elsewhere before treating it as disposable. |
| Is it a credential, live database, service state, cache or restricted record? | Its existing Keychain, service, local or approved restricted storage. Outside the shared workspace. |

A folder name alone cannot establish that existing material is disposable. Migration requires a separate inventory. The CLI never cleans up existing files.

## 3. The manifest

One UTF-8 JSON file per project makes the project discoverable on a fresh Mac. This example is fictional.

```json
{
  "version": 1,
  "slug": "paper-plane",
  "name": "Paper Plane",
  "repositories": {
    "app": "example-org/paper-plane",
    "website": "example-org/paper-plane-web"
  }
}
```

- `version` is the integer schema version. `slug` matches the shared folder name and uses lowercase letters, digits and single separating hyphens. `name` is a nonempty display name.
- `repositories` maps local directory names to GitHub `owner/repo` identifiers. An empty map is valid. Each key is a single visible path component. A key may match the project slug.
- Reject unknown fields or versions, duplicate JSON keys, paths that escape the workspace, reserved names (`shared`, `output`, `AGENTS.md`) and names that collide under macOS case or Unicode normalization rules. Reject URLs, credentials, executable instructions and Git options in repository identifiers.
- Use the remote default branch for a new clone. Branch selection and Git authentication belong to the local developer. A manifest change never directs the CLI to remove, rename or switch an existing checkout.

## 4. Command contract

| Proposed command | Behavior |
| --- | --- |
| `project list` | Discover immediate project folders and show which workspaces exist locally. Report invalid or unavailable manifests separately. |
| `project init <slug>` | Plan a new shared folder with a minimal manifest, display name derived from the slug, empty repository map and starter instructions. Include the local layout. Refuse to adopt existing project folders. |
| `project setup <slug>` | Plan the missing local folder, two links, output directory and requested GitHub clones for an existing manifest. |
| `project doctor <slug>` | Check manifest, links, instruction readability, output directory, repository identities and local Git state. Report local edits as warnings and broken layout as a failure. |
| `project spec` | Print the specification bundled with the installed release, even offline. |
| `project --version` | Print the CLI version. |

**Preview first.** Both `init` and `setup` show the proposed changes by default. Only `--apply` authorizes writes. Show destinations and repository sources, then recheck them before acting. All other commands are read-only. Reading cloud files may prompt macOS to download them.

**Preserve existing work.** Validate the whole plan before writing. Confine writes to the intended directories, including after resolving links. Reuse matching links and checkouts. Stop on conflicting files, unexpected links, wrong remotes or overlapping storage roots. Recognize equivalent GitHub SSH and HTTPS origins. Preserve local edits, branches and extra folders. A second setup on a complete workspace makes no changes.

**Handle interruptions.** Report completed steps, failures and the next safe action. Never overwrite a partial checkout. Retry only missing work. A failed operation returns a nonzero exit status. Local status checks never fetch, pull, push or imply that a cached remote reference is current.

## 5. Working on two Macs

- Start project-wide Codex sessions at the parent. Edit the real `shared/AGENTS.md` so an editor cannot replace the parent link. Keep repository-specific guidance in each checkout. Test instruction discovery separately when opening a nested repository.
- Keep `project.json`, `AGENTS.md` and active documents downloaded on each Mac. Leave archives available on demand. Use Finder’s **Remove Download** to reclaim local space. Keep an independent backup of irreplaceable files.
- The storage provider controls synchronization. Check the receiving Mac before an important handoff. A healthy local workspace cannot prove that another device has received an edit. Discovery and diagnostics must avoid recursively reading assets or archives.
- Keep automated builds reproducible from committed inputs. Provisioning never starts services, changes credentials, runs project scripts, changes download settings or migrates existing data.

## 6. Scope and acceptance

Ship a standalone CLI with this specification. Dotfiles can install a pinned release from Git without a source checkout or access to the shared drive. Personal inventories stay in their project folders.

Before adapting a real project, demonstrate the convention with a disposable project on two Macs. Verify setup from an empty local folder hierarchy, a repeat run with no changes, preservation of existing edits, safe refusal of a wrong destination, Codex instruction discovery, an offline read, a received edit and removal and restoration of an archive download. Record limitations and any permission prompts.

A GUI, background service, custom sync engine, cross-machine verification command, automatic migration, Codex skill and changes to real projects are outside v1.

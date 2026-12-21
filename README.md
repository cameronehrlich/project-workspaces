# Project Workspaces

Open the same project on two Macs. Each Mac keeps its own Git checkouts, branches and disposable output. Both read one project guide and share the documents and assets that matter across machines.

**[v1](https://github.com/cameronehrlich/project-workspaces/milestone/1)** · Python and uv · macOS

The [two-Mac pilot](DEVELOPMENT.md#two-mac-pilot-7) passed with a disposable project in iCloud Drive. Both Macs stayed connected. We tested offline CLI behavior in isolation. Check that important edits arrived on the other Mac before switching devices.

[Specification](SPEC.md) · [Example manifest](SPEC.md#3-the-manifest) · [Integration checks](DEVELOPMENT.md#workspace-integration-9)

## Install

Use one existing Python 3.11 or newer, Git with access to this private repository, and uv. Replace `FULL_COMMIT_SHA` with a reviewed 40-character commit ID. The command below prevents uv from downloading another interpreter. To choose a specific installation, add `--python "$(command -v python3.14)"` if that is your preferred interpreter.

```sh
uv tool install --no-python-downloads "git+ssh://git@github.com/cameronehrlich/project-workspaces.git@FULL_COMMIT_SHA"
uv tool dir --bin
project --version
project spec
```

The executable directory printed by uv must be on your PATH. No active virtual environment or local checkout is needed. Keep the pin with your setup instructions. To upgrade or roll back, repeat the install with `--reinstall` and the desired revision. Dotfiles can check `command -v project`, `project --version` and the installed pin in `uv tool list --show-version-specifiers` before offering a change.

Create the shared root in your storage provider before the first workspace command. For private clones, test your usual GitHub SSH access separately. Existing HTTPS origins are accepted too.

## One folder to open

```text
~/paper-plane/
├── AGENTS.md → shared/AGENTS.md
├── shared → <shared-root>/paper-plane/
├── app/
├── api/
├── website/       Optional
└── output/
```

The default shared root is **Projects in iCloud Drive**. To use another provider, set `PROJECT_SHARED_ROOT` to an existing local directory. Git checkouts stay outside the synced folder. Keep active documents downloaded and leave archives on demand.

**Open the parent in Codex for project-wide work.** A session started inside a Git checkout can miss the parent guide. Keep revision-specific instructions in that checkout and explicitly ask for the parent guide when needed. Edit the real `shared/AGENTS.md` to preserve its link.

## Starting a project

On the first Mac, preview the layout and then initialize it.

```sh
project init paper-plane --dry-run --json
project init paper-plane
```

Edit `shared/project.json` to register repositories. In the [example](SPEC.md#3-the-manifest), the app uses its remote default branch, the API starts on `development` and the website is optional. Run setup after editing the manifest. On another Mac, start at setup once the definition and guide arrive.

```sh
project list
project setup paper-plane --dry-run --json
project setup paper-plane
project setup paper-plane --repo website
project doctor paper-plane --json
```

Setup clones only missing repositories. It leaves existing branches and edits alone. **`--json` changes the format. `--dry-run` prevents writes.** [Read the command contract](SPEC.md#4-command-contract) for failure handling, exit codes and JSON fields.

If setup stops, review the reported path and any completed steps. Resolve the conflict or correct the shared manifest, then preview setup again. Inspect a partial clone for local work before moving it aside. Setup never overwrites it.

## Adopting an existing project

Start with a [workspace audit](SPEC.md#7-workspace-skill). `init` refuses an existing parent. Review the existing files, worktrees, links and readers before adopting the layout. The optional companion skill identifies misplaced files and outdated references, proposes a migration and verifies approved repairs. A single-repository project uses the same layout. Documentation tied to code stays with its revision.

### When the parent already has an AGENTS.md

1. Check which revision a fresh clone will receive. Test guide links and headings against that revision. A file on a local branch or an ignored link may exist on only one Mac.
2. After approval, prepare the shared manifest and reviewed guide in the provider folder. Verify their contents on both Macs. Choose a unique local backup path outside the synced folder.
3. A regular `AGENTS.md` at the workspace root will cause `link_conflict`. Setup preserves the file. For the approved switch, recheck the original, move it to the backup path and preview `project setup SLUG --dry-run --json`. Check every action. If all checkouts and `output/` already exist, expect just the missing links.
4. Apply the reviewed plan. Verify the parent and real shared guide, then run `project doctor SLUG --json` and repeat the setup preview. Check for unexpected writes and test the same entry points on the second Mac.

For rollback, verify the exact targets before removing only links created by this operation. Restore the previous local guide to an empty path. Keep all shared edits and checkouts intact. If another writer changed a target, stop and compare the versions.

## Companion skill and validation

The CLI works independently of Codex and any task tracker. To opt into the [companion skill](skills/project-workspaces/SKILL.md), copy the entire `skills/project-workspaces` directory from the reviewed revision into `$CODEX_HOME/skills/` (normally `~/.codex/skills/`). Review any existing directory before replacing it. In a fresh Codex session, ask `$project-workspaces` to audit a project. Review the proposed moves before authorizing repairs.

Read the [pilot results](DEVELOPMENT.md#two-mac-pilot-7) for the tested setup, findings and limits.

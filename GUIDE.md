# Setup and handoffs

[Quick start](README.md#quick-start) · [Add repositories](#add-repositories) · [Verify a handoff](#verify-a-handoff) · [Troubleshooting](#if-something-goes-wrong) · [Optional tools](#optional-tools-for-two-macs) · [Adopt an existing project](#adopting-an-existing-project)

## Install on both Macs

Use [Homebrew](https://brew.sh/) for the CLI. On a new Mac, run `xcode-select --install` if Git is missing. Follow Homebrew's shell setup instructions, reopen Terminal, and check `brew --version` and `git --version`. Then follow the [two installation commands](README.md#install) on each Mac. Homebrew uses this Git repository as a custom tap. Keep the full formula name to select the intended source. If Homebrew asks for trust, check that it names `cameronehrlich/workspaces/project-workspaces` before confirming. Run `project --version` and expect 0.3.0 or newer.

If you already have a working installation, check `command -v project` before adding another. Use one package manager for this command. For the Homebrew version, run `brew update` and `brew upgrade cameronehrlich/workspaces/project-workspaces` when you want an update.

### Alternative installation with uv

**On both Macs**, open Terminal. The walkthrough uses zsh, the default macOS shell. You'll need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), and Python 3.11 or newer.

1. Run `git --version`. If macOS prompts you to install Command Line Tools, finish that installation first. You can also start it with `xcode-select --install`.
2. Run `uv --version`. If it's missing, follow the [macOS installation instructions](https://docs.astral.sh/uv/getting-started/installation/) and reopen Terminal. If you already use Homebrew, `brew install uv` works too.
3. Run `uv python find '>=3.11'`. If it can't find a compatible interpreter, run `uv python install 3.14`.
4. Install the CLI and check the version.

```sh
uv tool install --no-python-downloads --python '>=3.11' git+https://github.com/cameronehrlich/project-workspaces.git
export PATH="$(uv tool dir --bin):$PATH"
project --version
```

Expect `project 0.3.0` or newer on both Macs. The `export` applies to this Terminal session. If a new window can't find `project`, run `uv tool update-shell` and reopen Terminal.

For repeatable installation, append `@` and a reviewed full commit ID to the Git URL. Run the install command with `--reinstall` to upgrade or roll back.

## Connect the shared folder

[Enable iCloud Drive](https://support.apple.com/guide/icloud/set-up-icloud-drive-mm203b05aec8/icloud) on both Macs with the same Apple Account. In Finder on **Mac A**, open iCloud Drive and create a folder named **Projects** if needed. Interactive init can also create this last folder after you confirm. Wait until you see it on **Mac B**. Keep the guide and repository list downloaded.

<details>
<summary>Using Dropbox or another sync provider?</summary>

On each Mac, set `PROJECT_SHARED_ROOT` to the absolute path of the same synced folder. For example, if `$HOME/Dropbox/Projects` already exists and syncs, use `export PROJECT_SHARED_ROOT="$HOME/Dropbox/Projects"`. Add the correct line to each Mac's `~/.zshrc` to keep it across sessions. The paths may differ between Macs.

</details>

## What lives where

Open `~/paper-plane/` on either Mac. The tilde (`~`) means your home folder. Keep this folder outside iCloud Drive and other sync services, including Desktop or Documents if you sync them.

```text
~/paper-plane/                   Local folder on each Mac
├── project-workspaces/           Local checkout in the quick start
├── output/                      Local scratch files and exports
├── AGENTS.md → shared/AGENTS.md
└── shared → iCloud Drive/Projects/paper-plane/
    ├── project.json             Repository list
    ├── AGENTS.md                Shared project instructions
    ├── docs/                    Notes you add
    ├── private/                 Approved private files, only if needed
    └── assets/                  Files you choose to share
```

The CLI creates both symbolic links (the arrows). `shared` points to the Mac's own copy of the synced folder. The top-level `AGENTS.md` opens the shared guide. Edit `shared/AGENTS.md` directly to preserve the link. Keep live databases, sign-in sessions and machine settings outside the workspace.

Inspect the links in Terminal with `ls -ld ~/paper-plane/{shared,AGENTS.md}`. Your provider synchronizes changes, including deletions. Keep an independent backup of work you cannot recreate.

## Add repositories

Run `project init` for a guided setup. Choose a short name like `paper-plane` with lowercase letters, digits and hyphens. At the repository prompt, press Return to finish, or enter one repository per line. Use `owner/repository` for GitHub. For GitLab.com use `gitlab.com/group/repository` or include the full subgroup path. Upgrade both Macs to 0.6.0 or later before registering a GitLab project. Omit URL schemes, credentials and `.git`. The last component names the local checkout by default. Use a repository with at least one commit.

- Use `project add paper-plane owner/repository` from anywhere. Inside the workspace, omit `paper-plane`.
- Run `project add paper-plane gitlab.com/example/platform/service --as api` to put a GitLab subgroup project in `~/paper-plane/api`. A GitHub checkout can sit alongside it.
- Use `--as app` for a different local name. Use `--branch development` to select the starting branch of a new clone.
- Use `--optional` to register without cloning. Later, `project setup paper-plane --repo app` selects an optional repository registered as `app`.
- For a public example without SSH keys, pass `--https` to each command that clones. Existing matching SSH and HTTPS checkouts are reused in place.
- For private repositories, set up access on each Mac following the [GitHub SSH guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh) or the [GitLab clone guide](https://docs.gitlab.com/topics/git/clone/). Recovery uses SSH even for HTTPS checkouts. If SSH access or host trust is missing, it reports the remote as unverified.

After you add a repository, wait for the shared definition to arrive and run setup on the other Mac. Add from one Mac at a time. If two devices edit the definition while offline, compare both copies before continuing.

### Preview and automation

`init`, `add`, and `setup` write by default. Append `--dry-run` to preview without writing or contacting either host. JSON alone allows writes. For scripts, provide the slug and use `--no-input` for an empty workspace or repeated `--repo REPOSITORY` flags for automatic clones. JSON, previews, explicit repositories and redirected input or output skip prompts. Prepare the shared root first for unattended setup.

```sh
project init paper-plane --repo cameronehrlich/project-workspaces --https --dry-run --json
project add paper-plane owner/repository --as app --optional --dry-run --json
```

These previews are independent. The second assumes an existing workspace. See the [full command reference](SPEC.md#4-command-contract) for errors and recovery.

## Verify a handoff

`doctor` checks one Mac. To compare both, take a fresh snapshot on **Mac A**. It contains hashes of the guide and repository list plus the checked-out commit for each repository.

```sh
(umask 077 && project verify paper-plane --json > ~/paper-plane-source.json)
```

If the command succeeded, use AirDrop or another private transfer to put the file in **Downloads on Mac B**. Use the actual filename if macOS renamed it. On Mac B, run the comparison.

```sh
project verify paper-plane --against ~/Downloads/paper-plane-source.json
```

Look for `paper-plane matched` and review any warnings. To include a downloaded document, add `--file docs/plan.md` to **both** commands. Uncommitted edits stay local. For the next handoff, push your work, update the other checkout through Git, and compare fresh snapshots.

### If something goes wrong

| What you see | What to check |
| --- | --- |
| `root_unavailable` | Confirm Projects exists in iCloud Drive or check `PROJECT_SHARED_ROOT` in this shell. |
| `link_conflict` or `exists` | Inspect the existing path and [audit the project](#adopting-an-existing-project) before moving anything. |
| `clone_failed` | Check access to the declared host and inspect any partial clone before retrying. |
| `file_mismatch` | Wait for the shared edit, make sure both copies are downloaded, and take a fresh snapshot. |
| `revision_mismatch` | Compare `git -C ~/paper-plane/project-workspaces status -sb` and the commit IDs on both Macs. Preserve local edits before switching branches or pulling. |

## Recover on a replacement Mac

1. Before a loss, run `project recovery --all` on each Mac. Resolve pending uploads and review local-only work. Use `--offline` for an inspection without remote queries. Local history warnings can include already merged work. `--json` provides individual findings. Compare important documents with `project verify` and keep a separate backup of anything irreplaceable.
2. Keep API tokens and keystore passwords in a synced Keychain. If you approve storing file credentials on a personal drive, use one `shared/private/` folder for files such as Google service-account JSON or Android keystores. Check who can access the project before doing this. A directory name provides no encryption or permissions. A file may itself grant full access. Use another approved store if needed.
3. In the shared guide, record any special sign-in, import or file-path requirements without values. Prefer workspace-relative paths. Keep machine-specific sessions local. Back up live service data separately. Keep a way to recover the Apple and Git hosting accounts independently of either Mac.
4. On the replacement Mac, restore account access, connect the drive, authorize each Git host and install the CLI. Use `project list` and wait for the definition and guide to arrive. Review `project setup paper-plane --dry-run`, run `project setup paper-plane` and add any optional checkouts with `--repo KEY`. Follow the guide for provider sign-ins and imports. Run `project recovery paper-plane` and test the project's normal workflow.

A check can only inspect what is visible now. It does not know which keys are required, prove Keychain sync or credential validity, cover unregistered projects, or recover deleted data. [See the recovery contract](SPEC.md#10-recovery-check) for coverage and warning meanings.

## Optional tools for two Macs

The basic workflow is complete. Add only the tools you need. The CLI leaves credentials and remote access settings alone.

### Use the workspace with Codex

Open `~/paper-plane` in Codex so it can find the shared `AGENTS.md`. Keep instructions tied to a specific revision in the checkout. A session opened directly inside a checkout may miss the parent guide.

The optional [workspace skill](skills/project-workspaces) helps you audit an existing folder, find references that might break, and plan a move. The CLI installer leaves skills alone.

1. On each Mac, review `~/paper-plane/project-workspaces/skills/project-workspaces/` from the public example. Homebrew also ships the skill at `$(brew --prefix project-workspaces)/share/project-workspaces/skills/project-workspaces`.
2. Copy that entire folder into the [user skills directory](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills), creating it if needed. The result should be `~/.agents/skills/project-workspaces/SKILL.md` alongside the `agents/` folder. If your setup already provides this skill, keep one copy and review differences before replacing it.
3. In a fresh session, try “Use $project-workspaces to audit this project and explain what would change.” If the skill doesn't appear, restart Codex.

### Share a credential through iCloud Keychain

If a trusted project script needs the same credential on both Macs, use a secret store separate from the project files.

1. On both Macs, sign in to the same Apple Account and [enable iCloud Passwords & Keychain](https://support.apple.com/en-us/109016). Approve the second Mac if prompted.
2. For command-line access, review and install the signed [icloud-keychain v2 package](https://github.com/piotrrojek/icloud-keychain/releases/tag/v2.0.0) on each Mac. Check `icloud-keychain --version`.
3. In your private script, pipe the value from a trusted source into `icloud-keychain set --sync --stdin SERVICE ACCOUNT`. Replace the last two words with your own identifiers. Writes default to local storage, so include `--sync` for a shared item.
4. After sync, have the receiving script read `icloud-keychain get --sync --raw SERVICE ACCOUNT` directly into the consumer's standard input. Running that command by itself prints the secret. Verify access through the consuming tool without logging the value.

Keep secrets out of shell arguments, Git, shared notes, and reports. Other processes running as your signed-in user may be able to invoke the utility. Use separate credentials when a service supports them.

### Check a handoff over Tailscale

If both Macs are online, you can compare files and commits without saving a receipt. This example uses ordinary macOS SSH over a private Tailscale connection.

1. [Install Tailscale](https://tailscale.com/docs/install/mac) on both Macs and sign in to the same private network. Confirm that its access rules permit the intended SSH connection.
2. On the source Mac, enable [Remote Login](https://support.apple.com/guide/mac-help/allow-a-remote-computer-to-access-your-mac-mchlp1066/mac) only if appropriate. Restrict it to the intended user. This setting can also allow access over other networks.
3. From the receiving Mac, use the source Mac's [MagicDNS name](https://tailscale.com/docs/features/magicdns) or Tailscale IP. Verify its SSH host key independently and test key-based login. Replace `user@source-mac` with your destination. On the source Mac, run `command -v project` and use that path in place of `/opt/homebrew/bin/project` below.

```sh
set -o pipefail
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes user@source-mac \
  '/opt/homebrew/bin/project verify paper-plane --json' | \
  project verify paper-plane --against -
```

The pipe carries a verification record with filenames, hashes, Git revisions, and warnings. Source files stay on the original Mac. If remote access is unavailable, use the [file-based handoff](#verify-a-handoff).

## Adopting an existing project

Use the [six-phase checklist](SPEC.md#migration-checklist) before declaring a migration complete. It is also available offline in section 8 of `project spec`. The commands below establish the layout and help collect evidence.

Start with a read-only inventory. For an existing folder at `~/paper-plane`, run the following before changing anything.

```sh
project audit paper-plane
```

Review the checkouts, worktrees, links and anything unique in `output/`. The audit works even before you have a shared folder. Use this approach when **Mac A** has a plain local folder containing one or more Git checkouts and **Mac B** has no folder for this project yet. If the parent itself is a Git checkout, pause and plan a separate plain parent first.

1. **Mac B** · If the project has no shared definition yet, run `project init paper-plane` here. Press Return at the repository prompt. Wait for the shared files to arrive on Mac A. If a definition already exists, review it and skip initialization.
2. **Mac A** · If you have a regular `~/paper-plane/AGENTS.md`, copy the guidance you want on both Macs into the shared guide in Projects. Check relative links on both Macs. Verify the new contents, then move the original to an unused backup path outside the synced folder. Setup refuses to replace a file.
3. **Mac A** · Run `project setup paper-plane --dry-run`. Expect the missing links, `output/` if needed, and any missing required checkouts already in the shared list. Resolve unexpected changes first. Run `project setup paper-plane` to apply.
4. **Mac A** · Register each existing checkout by its actual host, repository path and folder. For example, for `~/paper-plane/app` with origin `owner/repository`, run `project add paper-plane owner/repository --as app`. A matching checkout stays in place, including uncommitted edits.
5. **Mac B** · Once the shared list arrives, run `project setup paper-plane` to clone the repositories. Add `--https` for the public example. Run `project doctor paper-plane` on each Mac and [check the handoff](#verify-a-handoff).

<details>
<summary>How to roll back the local links</summary>

For rollback, verify the targets before removing only the links you created. Restore the original guide to an empty path. Preserve shared edits and checkouts. If another writer changed a target, compare the versions first.

</details>

<details>
<summary>How to record a migration</summary>

Save the baseline on the Mac you're changing, before the move.

```sh
umask 077
project audit paper-plane --json > ~/paper-plane-before.json
```

Afterward, get a fresh verification capture from the other Mac. Use the same file selection on both machines. This example assumes you included `--file docs/plan.md` and saved that capture as `~/paper-plane-peer.json`.

```sh
project report paper-plane --before ~/paper-plane-before.json \
  --against ~/paper-plane-peer.json --file docs/plan.md \
  --moved docs/plan.md shared/docs/plan.md \
  --retained "Local render inputs" --exception "Historical exports await review" \
  --rollback "Check for newer edits before restoring the saved local guide" --json
```

The report separates observed changes from your notes. Keep these files private. See [migration evidence](SPEC.md#8-migration-evidence) for scope and limitations.

</details>

### Example migration report

Record a short result in the existing private workspace guide. Include the date and devices. This fictional example shows why a working layout can still have an open decision.

**Paper Plane · Mac A and Mac B · Migration verified · January 15**

| Review | Evidence and disposition |
| --- | --- |
| Discovery | Both home folders, cloud storage and portfolio searched under both names. No matches in old code folders. No review site was ever used. |
| Git and placement | Both app revisions match published main. No other worktrees, stashes or edits. Build fixtures stay in Git. Pricing moved to shared docs. |
| Credentials | Local signing check passed on both Macs using Keychain. No live request made. No old key files found on rescan. |
| Consolidation | All 24 artwork files matched by hash and uploaded. Exports reproduce from the retained originals. **Pending** owner approval to retire the duplicate export folder. |
| Workflows | Guide links, offline render and scheduled input paths passed. Mac A owns the scheduler. Its state stays local and is recoverable from the operations backup. |
| Old checkout paths | Mac A’s renderer and Python launchers passed with the old link removed. Mac B never used it. Both workspace links still resolve on each Mac. |
| Recovery | Restore the previous asset path from the verified originals only if still vacant. Check for new work before restoring. |

After an approved retirement, confirm the old path is clear and rendering still works. Update this entry to **Migration complete** only if nothing remains unresolved.

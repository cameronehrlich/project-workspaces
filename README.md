# Project Workspaces

**Switch Macs without losing the notes that explain your code.**

You finish a feature on your laptop, push the branch, and sit down at your desktop. Git has the code. Where did you put the design brief, the test plan, and the instructions for your coding assistant?

Project Workspaces gives each project one folder to open on either Mac. Each machine keeps its own Git checkouts and build output. A shared folder holds the project guide, notes, and assets you choose to share. Git moves the code. iCloud Drive or another sync provider moves the shared files.

**New here?** [Install on both Macs](#install) → [Try a public example](#quick-start) → [Verify the handoff](#verify-a-handoff). Already have a project? [Start with an audit](#adopting-an-existing-project).

[Codex, Keychain and Tailscale](#optional-tools-for-two-macs) · [Troubleshooting](#if-something-goes-wrong) · [FAQ](#faq)

```mermaid
flowchart LR
    A["Mac A<br/>Local checkout"] <-->|Push and pull| G["GitHub<br/>Committed code"]
    G <-->|Push and pull| B["Mac B<br/>Local checkout"]
    A <-->|Sync| S["iCloud Drive<br/>Guide, notes and assets"]
    S <-->|Sync| B
```

Uncommitted edits, branches you haven't pushed, and build output stay on the Mac where you made them. Project Workspaces sets up the folders and checks the handoff. You decide when to push or pull.

## One folder to open

Open `~/paper-plane/` on either Mac. The tilde (`~`) means your home folder. Keep this folder outside iCloud Drive and other sync services, including Desktop or Documents if you sync them.

```text
~/paper-plane/                   Local folder on each Mac
├── app/                         Local Git checkout
├── output/                      Local scratch files and exports
├── AGENTS.md → shared/AGENTS.md
└── shared → iCloud Drive/Projects/paper-plane/
    ├── project.json             Repository list
    ├── AGENTS.md                Shared project instructions
    ├── docs/                    Notes you add
    └── assets/                  Files you choose to share
```

The CLI creates both symbolic links (the arrows). `shared` points to the Mac's own copy of the synced folder. The top-level `AGENTS.md` opens the shared guide. Edit `shared/AGENTS.md` directly to preserve the link. Keep credentials, live databases, and machine settings outside the workspace.

## Install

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

Expect `project 0.2.0` or newer on both Macs. The `export` applies to this Terminal session. If a new window can't find `project`, run `uv tool update-shell` and reopen Terminal.

## Quick start

The first Mac is **Mac A**. The other is **Mac B**. This example uses the public Project Workspaces repository. You can finish it without a GitHub account, SSH keys, Codex, or Tailscale. Use a new name if `paper-plane` already exists locally or in your sync folder.

### 1. Both Macs · Connect the shared folder

[Enable iCloud Drive](https://support.apple.com/guide/icloud/set-up-icloud-drive-mm203b05aec8/icloud) on both Macs with the same Apple Account. In Finder on **Mac A**, open iCloud Drive and create a folder named **Projects** if it doesn't already exist. Wait until you see it on **Mac B**. Keep the guide and repository list downloaded.

<details>
<summary>Using Dropbox or another sync provider?</summary>

On each Mac, set `PROJECT_SHARED_ROOT` to the absolute path of the same synced folder. For example, if `$HOME/Dropbox/Projects` already exists and syncs, use `export PROJECT_SHARED_ROOT="$HOME/Dropbox/Projects"`. Add the correct line to each Mac's `~/.zshrc` to keep it across sessions. The paths may differ between Macs.

</details>

### 2. Mac A · Create the workspace once

```sh
project init paper-plane --dry-run
```

Check the two destinations. The local folder should be under your home directory and the shared folder under Projects. If the preview looks right, create the workspace and add one line you can check on Mac B.

```sh
project init paper-plane &&
  printf '\nRun tests before committing.\n' >> ~/paper-plane/shared/AGENTS.md
project doctor paper-plane
```

Expect `paper-plane ready`. The guide and an empty repository list are now in the shared folder.

### 3. Mac B · Use the existing workspace

Run `project list`. Wait for `paper-plane available`. If the entry is missing, check Finder for `Projects/paper-plane/project.json` and `AGENTS.md`. Run `init` only on Mac A. Check the preview before continuing with setup.

```sh
project setup paper-plane --dry-run
project setup paper-plane
project doctor paper-plane
ls -ld ~/paper-plane/{shared,AGENTS.md}
tail -n 1 ~/paper-plane/AGENTS.md
```

Look for `paper-plane ready`, two links, and `Run tests before committing.` You now have a shared guide. If that's all you need, skip to [verification](#verify-a-handoff).

### 4. Both Macs · Add a local Git checkout

For this demo, clone the public example over HTTPS **on each Mac**. Each command creates its own `app/` folder.

```sh
git clone https://github.com/cameronehrlich/project-workspaces.git ~/paper-plane/app
```

**On Mac A only**, open the shared repository list with `nano ~/paper-plane/shared/project.json`. Replace the contents of this new demo file with the following JSON. Press Control-O, Return, then Control-X to save and exit.

```json
{
  "version": 1,
  "slug": "paper-plane",
  "name": "Paper Plane",
  "repositories": {
    "app": "cameronehrlich/project-workspaces"
  }
}
```

Wait for the edit on Mac B. **On both Macs**, confirm that the list shows the same `app` entry and the local checkout passes inspection.

```sh
cat ~/paper-plane/shared/project.json
project doctor paper-plane
git -C ~/paper-plane/app rev-parse --short HEAD
```

You should see `paper-plane ready` and the same commit on both machines. Open `~/paper-plane` in your editor. The demo uses a public repository you can read. Use a repository you own for work you intend to push.

<details>
<summary>How do I use my own repository and let setup clone it for me?</summary>

For a fresh project, repeat steps 1–3 with a new lowercase name such as `my-app`. Use an existing GitHub repository with at least one commit. You can let `setup` clone it automatically.

1. Set up [GitHub SSH access](https://docs.github.com/en/authentication/connecting-to-github-with-ssh) separately on **both Macs**. [Test access](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/testing-your-ssh-connection) with `ssh -T git@github.com`. Verify the host fingerprint before trusting it. A successful GitHub greeting can still exit with status 1.
2. On Mac A, edit the new `shared/project.json`. Keep the generated name and slug. Set `repositories` to `{"app": "your-account/your-repo"}`, substituting the GitHub owner and repository name. The key `app` sets the local folder name.
3. Once the file arrives, run `project setup YOUR-SLUG --dry-run`, then `project setup YOUR-SLUG` on both Macs. Replace `YOUR-SLUG` with your project name. Confirm with `project doctor YOUR-SLUG`.

Setup uses GitHub SSH for missing clones and recognizes existing HTTPS checkouts. It leaves existing branches and edits alone. See [initial branches and optional repositories](SPEC.md#3-the-manifest).

</details>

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
| `clone_failed` | Check GitHub access and inspect any partial clone before retrying. |
| `file_mismatch` | Wait for the shared edit, make sure both copies are downloaded, and take a fresh snapshot. |
| `revision_mismatch` | Compare `git -C ~/paper-plane/app status -sb` and the commit IDs on both Macs. Preserve local edits before switching branches or pulling. |

## Optional tools for two Macs

The basic workflow is complete. Add only the tools you need. The CLI leaves credentials and remote access settings alone.

### Use the workspace with Codex

Open `~/paper-plane` in Codex so it can find the shared `AGENTS.md`. Keep instructions tied to a specific revision in the checkout. A session opened directly inside `app/` may miss the parent guide.

The optional [workspace skill](skills/project-workspaces) helps you audit an existing folder, find references that might break, and plan a move. The CLI installer leaves skills alone.

1. On each Mac, review `~/paper-plane/app/skills/project-workspaces/` from the public example. If you skipped the example, use the same folder from a checkout of this repository.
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
3. From the receiving Mac, use the source Mac's [MagicDNS name](https://tailscale.com/docs/features/magicdns) or Tailscale IP. Verify its SSH host key independently and test key-based login. Replace `user@source-mac` below with your destination and adjust the remote executable path if needed.

```sh
set -o pipefail
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes user@source-mac \
  '~/.local/bin/project verify paper-plane --json' | \
  project verify paper-plane --against -
```

The pipe carries a verification record with filenames, hashes, Git revisions, and warnings. Source files stay on the original Mac. If remote access is unavailable, use the [file-based handoff](#verify-a-handoff).

## Adopting an existing project

Start with a read-only inventory. For an existing folder at `~/paper-plane`, run the following before changing anything.

```sh
project audit paper-plane
```

Review the checkouts, worktrees, links, and anything unique in `output/`. The audit works even before you have a shared folder. `init` refuses an existing parent.

<details>
<summary>How to preserve an existing AGENTS.md and plan a rollback</summary>

1. Check which guide links and headings will work in a fresh clone. Review ignored or unpublished files separately.
2. Prepare a reviewed manifest and guide in the shared project directory. Verify their contents on both Macs. Choose an unused local backup path outside the synced folder.
3. A regular local `AGENTS.md` causes `link_conflict`. Recheck the original and move it to the backup path when you're ready. Preview `project setup paper-plane --dry-run`. If all checkouts and `output/` already exist, expect only the missing links.
4. Apply the reviewed plan. Verify the parent and real shared guide, run `project doctor paper-plane`, and repeat the preview. Test the same entry points on both Macs.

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

## FAQ

**Does it run in the background?** No. Your sync provider handles delivery. Keep active guides downloaded and check the receiving Mac before relying on a change.

**Which commands write files?** Only `init` and `setup` change the workspace. Use `--dry-run` to preview them. `--json` changes the output format. If setup stops, inspect the reported conflict or partial clone before retrying. Setup preserves existing work.

**Can I pin or change versions?** Append `@` and a reviewed full commit ID to the install URL. Repeat the installation with `--reinstall` to upgrade or roll back.

## Further reading

- [Command reference and file layout](SPEC.md) — also available offline with `project spec`
- [Development and two-Mac tests](DEVELOPMENT.md)
- [MIT license](LICENSE)

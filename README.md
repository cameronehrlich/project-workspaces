# Project Workspaces

**Switch Macs without losing the notes that explain your code.**

You finish a feature on your laptop, push the branch, and sit down at your desktop. Git has the code. Where did you put the design brief, the test plan, and the instructions for your coding assistant?

Project Workspaces gives each project one folder to open on either Mac. Each machine keeps its own Git checkouts and build output. A shared folder holds the project guide, notes, and assets you choose to share. Git moves the code. iCloud Drive or another sync provider moves the shared files.

[Quick start](#quick-start) · [Keychain and Tailscale](#optional-tools-for-two-macs) · [Existing projects](#adopting-an-existing-project) · [Verify a handoff](#verify-a-handoff) · [FAQ](#faq) · [MIT license](LICENSE)

## One folder to open

Here's a project called `paper-plane` after you add an app repository and some notes.

```text
~/paper-plane/                     Open this folder on either Mac
├── AGENTS.md → shared/AGENTS.md   One set of project instructions
├── app/                           Local Git checkout
├── output/                        Local scratch files and exports
└── shared/ → Projects/paper-plane/  Link into your sync folder
    ├── project.json               Which repositories belong here
    ├── AGENTS.md                  Edit the shared guide here
    ├── docs/                      Plans and decisions
    └── assets/                    Design files and other shared inputs
```

Keep `~/paper-plane/` and its Git checkout `~/paper-plane/app/` on the local disk, outside iCloud Drive, Dropbox, and other synced folders. Avoid Desktop and Documents if your Mac syncs them. Each Mac can use a different branch without syncing `.git`, local edits, or caches.

The CLI creates two symbolic links on each Mac. You don't have to create them yourself.

| Local link | Where it leads |
| --- | --- |
| `~/paper-plane/shared` | The Mac's own path to `iCloud Drive/Projects/paper-plane/` or your chosen provider |
| `~/paper-plane/AGENTS.md` | `shared/AGENTS.md`, so opening the parent exposes the same guide on either Mac |

Run `ls -ld ~/paper-plane/{shared,AGENTS.md}` in zsh after setup to see both links. Edit the real guide through `~/paper-plane/shared/AGENTS.md` so your editor preserves the link. Keep credentials, live databases, and machine-specific settings in their usual secure locations.

## Install

On each Mac, you'll need Git, [uv](https://docs.astral.sh/uv/), and Python 3.11 or newer. The CLI has no third-party runtime dependencies.

```sh
uv tool install --no-python-downloads git+https://github.com/cameronehrlich/project-workspaces.git
project --version
```

If the shell can't find `project`, add the directory printed by `uv tool dir --bin` to your `PATH`. For a reproducible install, append `@` and a reviewed full commit ID to the Git URL. To upgrade or roll back, repeat the install with `--reinstall` and the desired revision.

## Quick start

### 1. Create a workspace on the first Mac

Create a **Projects** folder in iCloud Drive and let it sync. For another provider, set `PROJECT_SHARED_ROOT` on each Mac to the absolute path of an existing synced folder.

Pick a new name. Preview the changes first, then create the workspace.

```sh
project init paper-plane --dry-run
project init paper-plane
cd ~/paper-plane
project doctor paper-plane
```

You should see `paper-plane ready`. Open `shared/AGENTS.md` and add a sentence about how to run the project. You can already share this guide without adding a repository.

### 2. Add a GitHub repository when you're ready

Edit `~/paper-plane/shared/project.json`. Replace `your-account/your-repo` with a GitHub repository you can clone over SSH. The key `app` is the local folder name.

```json
{
  "version": 1,
  "slug": "paper-plane",
  "name": "Paper Plane",
  "repositories": {
    "app": "your-account/your-repo"
  }
}
```

```sh
project setup paper-plane --dry-run
project setup paper-plane
```

Setup clones missing repositories. It leaves existing branches and edits alone. You can also [choose an initial branch or make a checkout optional](SPEC.md#3-the-manifest).

### 3. Open the project on the second Mac

Wait for the shared files to arrive. Run `setup` on this Mac using the definition you created on the first one.

```sh
project list
project setup paper-plane --dry-run
project setup paper-plane
project doctor paper-plane
```

Open `~/paper-plane` and check that you can read the sentence you added. Each Mac has its own working copy. Push and pull through Git as usual when you want to switch machines.

## Verify a handoff

`doctor` checks the local layout. To compare two Macs, capture the shared guide, manifest, and checked-out commits on the first Mac.

```sh
umask 077
project verify paper-plane --json > ~/paper-plane-source.json
```

Send that file privately to the second Mac and save it at the same path. Then run this there.

```sh
project verify paper-plane --against ~/paper-plane-source.json
```

Look for `matched` and review any warnings. To include a downloaded document, add `--file docs/plan.md` to **both** commands. A match covers the selected files and commits. Uncommitted edits stay local. Use a fresh capture whenever you check delivery.

## Optional tools for two Macs

The CLI works without either tool below. It doesn't configure credentials, start a network service, or enable remote login.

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

The pipe carries hashes and Git revisions. No source files are copied. If remote access is unavailable, use the [file-based handoff](#verify-a-handoff).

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

**Do I need Codex?** The CLI works on its own. For a coding assistant, open the parent folder so it can find the shared `AGENTS.md`. Keep instructions tied to a specific revision in the relevant checkout. A session opened directly in a checkout may miss the parent guide.

**What does the optional Codex skill do?** It reviews existing layouts, tracks references that might break, and helps plan and verify moves. Copy the [project-workspaces skill directory](skills/project-workspaces) from a reviewed checkout into `$CODEX_HOME/skills/` (normally `~/.codex/skills/`). Preserve any local edits. In a fresh session, try “Use $project-workspaces to audit this project and explain what would change.”

**Does it run in the background?** No. Your sync provider handles delivery. Keep active guides downloaded and check the receiving Mac before relying on a change.

**Which commands write files?** Only `init` and `setup` change the workspace. Use `--dry-run` to preview them. `--json` changes the output format. If setup stops, inspect the reported conflict or partial clone before retrying. Setup preserves existing work.

## Further reading

- [Command reference and file layout](SPEC.md) — also available offline with `project spec`
- [Development and two-Mac tests](DEVELOPMENT.md)
- [MIT license](LICENSE)

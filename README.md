# Project Workspaces

**Work on the same project from either Mac.**

Keep your code in local Git checkouts and your project notes, designs, and AI instructions in a shared folder. Open the same path on your laptop and desktop. Each Mac keeps its own branches, uncommitted edits, and build output.

```mermaid
flowchart LR
    A["Mac A<br/>Local checkout"] <-->|Push and pull| G["GitHub or GitLab<br/>Committed code"]
    G <-->|Push and pull| B["Mac B<br/>Local checkout"]
    A <-->|Sync| S["iCloud Drive<br/>Guide, notes and assets"]
    S <-->|Sync| B
```

- **Set up once.** Register the repositories your project needs. A second Mac can clone them all with one command.
- **Keep Git out of cloud sync.** Only the files you choose to share go into iCloud Drive or [another provider](GUIDE.md#connect-the-shared-folder).
- **Pick up where you left off.** A shared `AGENTS.md` gives coding assistants the same project instructions. You can [check a handoff](GUIDE.md#verify-a-handoff) before you start.

## Install

Run these commands on **both Macs** with [Homebrew](https://brew.sh/). [New Mac or prefer uv?](GUIDE.md#install-on-both-macs)

```sh
brew tap cameronehrlich/workspaces https://github.com/cameronehrlich/project-workspaces.git
brew install cameronehrlich/workspaces/project-workspaces
```

New checkouts download current files and commit history. Git fetches older file contents on demand, so the first comparison with a past revision can require a connection. Existing checkouts stay as they are.

## Quick start

[Enable iCloud Drive](https://support.apple.com/guide/icloud/set-up-icloud-drive-mm203b05aec8/icloud) on both Macs with the same Apple Account. This demo uses a public repository. You can try it without a GitHub account.

**First Mac** · Start a new project.

```sh
project init paper-plane --https
```

If asked, allow the CLI to create **Projects** in iCloud Drive. At the repository prompt, enter `cameronehrlich/project-workspaces`, then press Return at the next prompt to finish. The CLI creates the workspace and clones the example.

**Second Mac** · Wait for `Projects/paper-plane` to appear in iCloud Drive, then run the following command.

```sh
project setup paper-plane --https
```

Open `~/paper-plane` on either Mac. Try adding a sentence to `shared/AGENTS.md` on one Mac and reading it on the other. Run `project doctor paper-plane` on each Mac to check the local layout. Look for `paper-plane ready`.

## Use your own repositories

Bringing over an existing project? Follow the [migration checklist](SPEC.md#migration-checklist) and [example report](GUIDE.md#example-migration-report). A green local check covers layout. Verify the receiving Mac, legacy sources and workflows separately.

Run `project init my-app` and enter one repository per line. Use `owner/repository` for GitHub or `gitlab.com/group/repository` for GitLab.com, including any subgroups. Both can share a workspace. [Set up SSH](GUIDE.md#add-repositories) on each Mac or use `--https` to clone. To add repositories later, replace the examples below with your own names.

```sh
cd ~/my-app
project add owner/repository
project add gitlab.com/group/subgroup/service
```

Once the shared project list arrives, run `project setup my-app` on the other Mac. Setup preserves your existing branches and edits.

**Day to day**, use Git to push and pull code as usual. Your sync provider handles the shared files. No background service or extra daily command is required. Keep a separate backup for files you can't recreate.

[Existing projects](GUIDE.md#adopting-an-existing-project) · [Codex, Keychain and Tailscale](GUIDE.md#optional-tools-for-two-macs) · [Troubleshooting](GUIDE.md#if-something-goes-wrong) · [Commands](SPEC.md#4-command-contract) · [Development](DEVELOPMENT.md) · [MIT](LICENSE)

## Check what you could restore

Run `project recovery --all` on each Mac or `project recovery paper-plane` for one workspace. It reports exceptions such as uncommitted work, stashes, a different remote starting revision, pending uploads and misplaced credential file hints. Use `--offline` to skip live SSH queries to GitHub and GitLab and `--json` for automation.

Use a synced Keychain for keys and passwords. On a trusted personal drive, approved file credentials can live together in `shared/private/`. Keep `output/` disposable. [Review restore limits and the replacement Mac steps](GUIDE.md#recover-on-a-replacement-mac).

For a multi-project review, run `project portfolio` on each Mac. Use
[`--against` with a second Mac's receipt](SPEC.md#11-portfolio-review) to compare
guides, manifests, file inventories and Git revisions. The report separates
download estimates from local output that needs a regeneration check.

## Review storage on this Mac

Start with `project storage --all` and use `project storage paper-plane` for details. Existing projects use safe defaults. No schedule or manifest edit is required.

```sh
project clean paper-plane --target 2GB
project clean paper-plane --output --group run-001
```

These are two independent previews. The first selects local iCloud downloads. The second selects disposable scratch for macOS Trash. Each prints a time-limited apply command when actionable. Read [the storage policy and recovery steps](SPEC.md#9-manual-local-storage) before applying. Use 0.4.1 or later for optional storage rules in v1. Protected groups count toward storage. Current, fully uploaded downloads can qualify immediately. The seven-day hold applies only to moving local output to Trash. Local iCloud download removal requires the system Swift toolchain. See [the two-Mac trial](DEVELOPMENT.md#two-mac-trial-results).

Starting in 0.4.2, applying a plan shows group progress and completed bytes. For scripts, use `--json --progress` to keep the final JSON on stdout and progress on stderr. A single Swift helper handles one cloud apply and exits afterward. Each group still gets fresh safety checks.

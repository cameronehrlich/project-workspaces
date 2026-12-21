# Project Workspaces

Open the same project on two Macs. Each Mac has its own Git checkouts and disposable output. A shared folder holds one project guide, the list of repositories and the files you want on both machines.

**Design review in progress.** The CLI and companion skill are planned. There is nothing to install yet.

[Read the v1 specification](SPEC.md) · [Review the design](https://github.com/cameronehrlich/project-workspaces/issues/1) · [Browse the milestone](https://github.com/cameronehrlich/project-workspaces/milestone/1)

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

The default shared root is **Projects in iCloud Drive**. Point `PROJECT_SHARED_ROOT` at another local folder to use a different storage provider. The provider handles sync. Each repository stays outside it.

The [example manifest](SPEC.md#3-the-manifest) puts the app on its GitHub default branch, starts the API on `development` and leaves the website optional. The proposed workflow on a second Mac looks like this.

```sh
project list
project setup paper-plane --dry-run
project setup paper-plane
project setup paper-plane --repo website
project doctor paper-plane --json
```

Only missing checkouts are cloned. Working branches and local edits stay where they are. [Command behavior and safeguards](SPEC.md#4-command-contract)

## Adopting an existing project

Start with a [workspace audit](SPEC.md#7-workspace-skill). The companion skill will identify misplaced files and outdated references, propose a migration and verify approved repairs. A single-repository project uses the same layout. Existing documentation can stay in Git while you decide which materials belong in shared storage.

## Development plan

Review [the open decisions](https://github.com/cameronehrlich/project-workspaces/issues/1) before implementation. Keep the CLI and its specification together. Bundle `SPEC.md` for offline use and support installation from a pinned Git revision.

The first acceptance test uses a disposable workspace on two Macs. Personal project manifests, real migrations, credentials and machine configuration stay outside this repository.

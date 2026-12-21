# Project Workspaces

Open the same project on two Macs. Each Mac keeps its own Git checkouts, branches and disposable output. Both read one project guide and share the documents and assets that matter across machines.

**[v1 design approved](https://github.com/cameronehrlich/project-workspaces/issues/1)** · Python and uv · macOS

Implementation is in progress. The walkthrough describes the approved interface. See [development](DEVELOPMENT.md) for current coverage and tests.

[Specification](SPEC.md) · [Example manifest](SPEC.md#3-the-manifest) · [Implementation milestone](https://github.com/cameronehrlich/project-workspaces/milestone/1)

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

## Adopting an existing project

Start with a [workspace audit](SPEC.md#7-workspace-skill). The optional companion skill will identify misplaced files and outdated references, propose a migration and verify approved repairs. A single-repository project uses the same layout. Documentation tied to code stays with its revision.

## Delivery plan

Build the Python CLI first, then verify a pinned Git installation with uv and test the companion skill. The [two-Mac pilot](https://github.com/cameronehrlich/project-workspaces/issues/7) uses disposable data. The CLI works independently of Codex and any task tracker. The installed `project spec` prints the specification shipped with its version.

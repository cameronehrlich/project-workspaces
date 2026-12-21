# Project Workspaces

A convention for opening the same project on two Macs. Keep independent Git checkouts, share project instructions and durable files through iCloud Drive, and let each Mac generate its own disposable output.

**Status — v1 design review.** This repository contains the proposal. There is no CLI to install yet.

[Read the specification](SPEC.md) · [Review the decisions](https://github.com/cameronehrlich/project-workspaces/issues/1) · [Browse the v1 milestone](https://github.com/cameronehrlich/project-workspaces/milestone/1)

## What a project looks like

```text
~/paper-plane/
├── AGENTS.md → shared/AGENTS.md
├── shared → iCloud Drive/Projects/paper-plane/
├── app/
├── website/
└── output/
```

Open the parent folder to work across repositories. Both Macs read one shared project guide. Each checkout can use a different branch and keeps its own development tools. Historical material can live in `shared/archive/` and stay available on demand.

## Review priorities

1. [Layout and storage](SPEC.md#1-one-project-one-folder) — Does every file have a clear home, including private material and generated evidence?
2. [Manifest](SPEC.md#3-the-manifest) — Is a map from local folder name to GitHub repository enough to provision another Mac?
3. [Commands](SPEC.md#4-command-contract) — Are preview, explicit application, failure handling and repeat runs predictable?
4. [Two-Mac workflow](SPEC.md#5-working-on-two-macs) — What must work offline, and how do we know the other Mac received an edit?

## Development plan

Start implementation only after the owner approves the design in [#1](https://github.com/cameronehrlich/project-workspaces/issues/1). Keep the specification and CLI together in this repository. The proposed installer uses a pinned Git revision. Individual project manifests stay in their shared folders.

The first validation uses a disposable workspace. Adopting the convention for existing projects, publishing a release and editing dotfiles are separate decisions.

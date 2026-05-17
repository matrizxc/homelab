---
title: Opencode Update Automation
type: feature
status: active
updated_at: "2026-05-17"
page_id: feature-opencode-update-automation
source_paths:
  - Makefile
  - scripts/update_opencode_release.sh
  - nixos/flake.nix
  - nixos/flake.lock
related:
  - page: flows/deploy-flow.md
    relation: extends
  - page: concepts/validation-contract.md
    relation: aligned-with
  - page: features/operator-documentation-artifacts.md
    relation: complements
tags: [nixos, opencode, automation, operations]
quality_score: "0.85"
---

# Opencode Update Automation

The repo includes a one-command workflow for bumping the upstream Opencode CLI flake input used by NixOS. It updates `nixos/flake.nix` (when pinning to a release) and `nixos/flake.lock` so rebuilds stay reproducible.

## Key Details

- `scripts/update_opencode_release.sh` accepts either `latest` or a specific release tag (`vX.Y.Z` / `X.Y.Z`).
  - `latest` resets `opencode.url` in `flake.nix` to `github:anomalyco/opencode` and runs `nix flake update opencode`.
  - A specific version pins `opencode.url` to `github:anomalyco/opencode/vX.Y.Z` and runs `nix flake lock`.
- `Makefile` exposes:
  - `make opencode-update VERSION=latest`
  - `make opencode-update VERSION=1.14.19`
  - `make opencode-update-latest`
- The updater intentionally changes only the flake input; it does not run `nixos-rebuild` automatically so operators can review the diff first.

## Operator Runbook

From repo root:

```bash
make opencode-update VERSION=latest
git diff -- nixos/flake.nix nixos/flake.lock
cd nixos
sudo nixos-rebuild switch --flake .#nixos
opencode --version
```

Pin to a specific release instead:

```bash
make opencode-update VERSION=1.14.19
```

## Source References

- [Makefile](../../Makefile) — `opencode-update` and `opencode-update-latest` targets
- [update_opencode_release.sh](../../scripts/update_opencode_release.sh) — flake input update automation
- [nixos/flake.nix](../../nixos/flake.nix) — opencode flake input declaration
- [nixos/flake.lock](../../nixos/flake.lock) — locked opencode source revision

## See Also

- [End-to-End Deploy Flow](../flows/deploy-flow.md) — broader operational deploy sequence
- [Validation and CI Contract](../concepts/validation-contract.md) — repository validation posture
- [Operator Documentation Artifacts](operator-documentation-artifacts.md) — generated/manual docs strategy

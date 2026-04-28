---
title: Opencode Update Automation
type: feature
status: active
updated_at: "2026-04-20"
page_id: feature-opencode-update-automation
source_paths:
  - Makefile
  - scripts/update_opencode_release.sh
  - nixos/flake.nix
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

The repo now includes a one-command workflow for bumping the upstream Opencode CLI release used by NixOS. It updates both the target version and the tarball hash in `nixos/flake.nix` so rebuilds stay reproducible.

## Key Details

- `scripts/update_opencode_release.sh` resolves a target version (`latest`, `vX.Y.Z`, or `X.Y.Z`), computes the release tarball SRI hash via `nix store prefetch-file`, and rewrites `opencodeVersion` + `opencodeTarballHash` in `nixos/flake.nix`.
- `Makefile` exposes:
  - `make opencode-update VERSION=1.14.19`
  - `make opencode-update VERSION=latest`
  - `make opencode-update-latest`
- The updater intentionally changes only release metadata; it does not run `nixos-rebuild` automatically so operators can review the diff first.
- This workflow is used because upstream source builds are currently unstable in Nix; the configuration installs the official upstream Linux release tarball while keeping the version pin explicit.

## Operator Runbook

From repo root:

```bash
make opencode-update VERSION=latest
git diff -- nixos/flake.nix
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
- [update_opencode_release.sh](../../scripts/update_opencode_release.sh) — version/hash update automation
- [nixos/flake.nix](../../nixos/flake.nix) — pinned Opencode release metadata

## See Also

- [End-to-End Deploy Flow](../flows/deploy-flow.md) — broader operational deploy sequence
- [Validation and CI Contract](../concepts/validation-contract.md) — repository validation posture
- [Operator Documentation Artifacts](operator-documentation-artifacts.md) — generated/manual docs strategy

---
title: Operator Documentation Artifacts
type: feature
status: active
updated_at: "2026-04-29"
page_id: feature-operator-documentation-artifacts
source_paths:
  - README.md
  - services.md
  - storage.md
  - wiki/vault-secrets.md
  - scripts/render_homelab_docs.py
  - generated/dns-proxy-map.json
  - generated/host-inventory.json
  - generated/mount-storage-map.json
  - generated/operator-runbook.md
  - generated/service-catalog.json
  - generated/service-catalog.md
related:
  - page: concepts/single-source-of-truth.md
    relation: uses
  - page: concepts/validation-contract.md
    relation: validated-by
  - page: features/homepage-dashboard.md
    relation: documents
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [docs, generated, operations]
quality_score: "1.0"
---

# Operator Documentation Artifacts

The repo ships both hand-written and generated operator-facing documentation. `README.md`, `services.md`, and `storage.md` provide narrative context, while `scripts/render_homelab_docs.py` generates machine-readable inventories and runbooks under `generated/` from the validated infrastructure model.

## Key Details

**Human-maintained docs**:
- `README.md` — architecture, bootstrap, validation/deploy workflow, and Docker app onboarding contract
- `services.md` — active LXC/service inventory, service notes, and backup strategy summary
- `storage.md` — ZFS pools, datasets, datastores, and future capacity plan
- `wiki/vault-secrets.md` — Vault bootstrap, token storage, fallback lookup, and recovery notes without raw secret values

**Generated docs pipeline** (`scripts/render_homelab_docs.py`):
- Loads the infrastructure model (validator first, inventory fallback)
- Builds host inventory, service catalog, DNS/proxy map, and mount/storage map JSON outputs
- Renders markdown artifacts (`generated/service-catalog.md`, `generated/operator-runbook.md`)
- Uses `<public-domain-from-vault>` placeholder for vault-backed public domain references
- **Host inventory** now matches runtime inventory logic for `ansible_common` (defaults based on `guest_type` and group, not unconditionally `True`)
- **Service catalog** resolves route TLS mode as `"internal"` or `"dns"` based on whether the hostname template uses the internal or public domain, rather than always `"dns"`

**Freshness contract**: `make validate` runs `scripts/render_homelab_docs.py --check` to fail CI when generated docs drift from `infrastructure.yml`.

## Source References

- [README.md](../../README.md) — primary operator entrypoint
- [services.md](../../services.md) — LXC/service inventory snapshot
- [storage.md](../../storage.md) — storage topology snapshot
- [vault-secrets.md](../../wiki/vault-secrets.md) — Vault operations note
- [render_homelab_docs.py](../../scripts/render_homelab_docs.py) — generator implementation
- [generated/operator-runbook.md](../../generated/operator-runbook.md) — generated workflow runbook

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — root model for generated artifacts
- [Validation and CI Contract](../concepts/validation-contract.md) — generated-doc freshness gate
- [Homepage Dashboard](../features/homepage-dashboard.md) — one downstream consumer of documented URLs and metadata

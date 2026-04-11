# Homelab Pass Plan

This file tracks the phased cleanup/refactor plan for the homelab repo so future passes can resume from a stable checkpoint instead of reconstructing intent from diffs.

## Status

| Pass | Status | Scope |
|---|---|---|
| 1 | Completed | Canonical validation ownership and repo entrypoint |
| 2 | Completed | Shared route/DNS helper layer and spec-driven Homepage bookmarks |
| 3 | Completed | Host-local role resolution and stricter bookmark contract |
| 4 | Completed | CI enforcement for the repo validation contract |
| 5 | Completed | Broader helper adoption and service-role data-shape cleanup |
| 6 | Pending | Targeted regression tests for spec validation and helper semantics |

## Completed Passes

### Pass 1

- Made `ansible/validate_infrastructure.py` the canonical infrastructure validator.
- Added repo-level `make validate` as the single validation entrypoint.
- Reduced `terraform/validation.tf` to documentation of the ownership boundary instead of duplicating validation logic.
- Standardized validation on canonical infrastructure validation, docs freshness, `tofu validate`, inventory rendering, and playbook syntax checks.

### Pass 2

- Added `ansible/infrastructure_helpers.py` as the shared interpreter for service URLs, proxy hostnames, DNS alias targets, and bookmark URLs.
- Added spec-driven `homepage.bookmarks` declarations in `infrastructure.yml`.
- Rewired Homepage, OpenCloud, Technitium DNS alias rendering, Caddy route hostname resolution, and generated docs to use the shared helper layer.
- Removed the original Homepage bookmark drift caused by hardcoded Proxmox and Technitium URLs.

### Pass 3

- Removed fixed host-name assumptions from service-specific roles and Docker Compose templates by resolving the current host from `inventory_hostname`.
- Tightened `homepage.bookmarks` validation so bookmarks must point at HTTP(S) or proxied services that actually resolve to URLs.
- Updated generated DNS docs to derive the wildcard record source host from the configured DNS server IP rather than assuming `infra`.
- Synced repo docs and operator memory to the current contract.

### Pass 4

- Added [.github/workflows/validate.yml](/Users/kelvin/Documents/ai/homelab/.github/workflows/validate.yml) to enforce the repo validation contract on pushes and pull requests.
- Bootstrapped CI-safe placeholder vault inputs so Ansible inventory rendering and playbook syntax checks can run without production secrets.
- Added `tofu init -backend=false` to CI bootstrap so `make validate` can run `tofu validate` with provider schemas available.
- Synced repo docs and operator memory to the new CI-enforced validation contract.

### Pass 5

- Added generic current-host helpers in [ansible/infrastructure_helpers.py](/Users/kelvin/Documents/ai/homelab/ansible/infrastructure_helpers.py) for host, service, mount list, and mount path access.
- Exposed those helpers to Ansible/Jinja via [ansible/filter_plugins/homelab.py](/Users/kelvin/Documents/ai/homelab/ansible/filter_plugins/homelab.py).
- Replaced the repetitive current-host lookup chains in OpenCloud, Garage, Samba, Technitium, and Docker app templates where the helper layer made the role intent clearer.
- Kept service-specific behavior explicit rather than introducing broader generic role abstraction.
- Synced repo docs and operator memory to the helper-expanded contract.

## Next Pass Candidates

### Pass 6

Goal: add regression coverage for the declarative model.

- Add targeted tests for `infrastructure_spec.py` negative cases.
- Add tests for helper semantics that affect URLs, DNS aliases, and bookmark resolution.
- Cover host-rename scenarios so future changes do not reintroduce fixed-name assumptions.

## Usage

- When a user asks to continue from a given pass, use this file as the source of truth.
- Start from the first `Pending` pass unless the user explicitly asks for a different one.
- Update this file whenever a pass is completed or re-scoped.

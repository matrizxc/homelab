---
title: Spec Validation
type: concept
status: active
updated_at: "2026-04-21"
page_id: concept-spec-validation
source_paths:
  - ansible/infrastructure_spec.py
  - ansible/validate_infrastructure.py
  - Makefile
  - .github/workflows/validate.yml
related:
  - page: entities/infrastructure-spec.md
    relation: validates
  - page: concepts/single-source-of-truth.md
    relation: enforces
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [validation, ci, correctness]
quality_score: "0.9"
---

# Spec Validation

The infrastructure spec validator enforces schema correctness on `infrastructure.yml` before any deployment or generation step. It runs locally via `make validate` and in CI via GitHub Actions.

## Key Details

**Validator module** (`ansible/infrastructure_spec.py`):
- `load_infrastructure_config()` — loads YAML and runs full validation
- `validate_infrastructure_config()` — checks top-level keys, host structure, services, mounts, docker_app entries
- **Normalization**: the validator now normalizes values in-place (strips whitespace, lowercases sha256, coerces `ansible_roles` strings to lists) so downstream consumers receive clean data
- Enforces: unique IPs, unique VMIDs, valid subnets, required keys per entity type, source-specific field rules for docker_app
- Role availability check: `ansible_roles` must reference roles that exist on disk
- Docker app template existence check: `homelab_template` sources must have a matching file under `roles/docker-app/templates/`
- Homepage host uniqueness: exactly one host must run Homepage when any docker_app exists
- Proxmox host restriction: `proxmox_host` entries must have a static IP (no `dhcp`)

**CLI entrypoint** (`ansible/validate_infrastructure.py`):
Discovers available roles and template files, then calls `load_infrastructure_config()`.

**Validation contract** (`make validate`):
Runs `test` → `validate_infrastructure.py` → route-lock freshness check → generated-docs freshness check → `tofu validate` → Ansible inventory graph → Ansible syntax check.

**CI pipeline** (`.github/workflows/validate.yml`):
Bootstraps CI-safe vault placeholders, installs deps, runs the same `make validate` contract. Triggered on push to main/master and on PRs.

## Source References

- [infrastructure_spec.py](../../ansible/infrastructure_spec.py) — validator implementation
- [validate_infrastructure.py](../../ansible/validate_infrastructure.py) — CLI entrypoint
- [Makefile](../../Makefile) — `validate` target
- [validate.yml](../../.github/workflows/validate.yml) — CI pipeline

## See Also

- [Infrastructure Spec Entity](../entities/infrastructure-spec.md) — the schema being validated
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — also validated as part of the contract
- [Deploy Flow](../flows/deploy-flow.md) — validation is the first step
- [Validation and CI Contract](../concepts/validation-contract.md) — full lint/test/build gate details

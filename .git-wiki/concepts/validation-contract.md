---
title: Validation and CI Contract
type: concept
status: active
updated_at: "2026-04-19"
page_id: concept-validation-contract
source_paths:
  - Makefile
  - .github/workflows/validate.yml
  - ansible/validate_infrastructure.py
  - scripts/render_homelab_docs.py
  - tests/__init__.py
  - tests/conftest.py
  - tests/test_docker_app_routes.py
  - tests/test_host_rename_scenarios.py
  - tests/test_infrastructure_helpers.py
  - tests/test_infrastructure_spec.py
  - tests/test_update_docker_app_route_lock.py
related:
  - page: concepts/spec-validation.md
    relation: orchestrates
  - page: concepts/docker-app-route-lock.md
    relation: checks
tags: [ci, validation, makefile]
quality_score: "0.9"
---

# Validation and CI Contract

The `make validate` target is the canonical correctness gate for the entire repo. It runs the same checks locally and in CI, ensuring infrastructure.yml, generated artifacts, Terraform, and Ansible are all consistent.

## Key Details

**`make validate` steps** (in order, all must pass):
1. `make test` — Python test suite via pytest (`tests/`)
2. `ansible/validate_infrastructure.py` — spec schema validation
3. `scripts/update_docker_app_route_lock.py --check` — route lock freshness
4. `scripts/render_homelab_docs.py --check` — generated docs freshness
5. `cd terraform && tofu validate` — Terraform/OpenTofu config validation
6. `ansible-inventory -i inventory.yml --graph` — inventory rendering
7. `ansible-playbook site.yml --syntax-check` — playbook syntax check

**CI pipeline** (`.github/workflows/validate.yml`):
- Runs on `ubuntu-latest` with Python 3.12 and OpenTofu 1.10.6
- Bootstraps CI-safe vault placeholders (no real secrets)
- Installs Ansible collections and validation deps
- Initializes OpenTofu with `-backend=false` (no remote state in CI)
- Runs the full `make validate` contract

**Test suite** (`tests/`):
- `test_docker_app_routes.py` — route parsing, lock entry building, port mapping
- `test_infrastructure_helpers.py` — URL construction, DNS target resolution, bookmark generation
- `test_infrastructure_spec.py` — spec validation edge cases
- `test_update_docker_app_route_lock.py` — lock generation and validation
- `test_host_rename_scenarios.py` — verifies host-agnostic role resolution

## Source References

- [Makefile](../../Makefile) — validation entrypoint
- [validate.yml](../../.github/workflows/validate.yml) — CI pipeline
- [validate_infrastructure.py](../../ansible/validate_infrastructure.py) — spec validator CLI

## See Also

- [Spec Validation](../concepts/spec-validation.md) — the spec validator details
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — checked for freshness
- [Deploy Flow](../flows/deploy-flow.md) — validation precedes deployment
- [Operator Documentation Artifacts](../features/operator-documentation-artifacts.md) — generated-doc outputs and validation contract linkage

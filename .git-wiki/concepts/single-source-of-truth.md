---
title: Single Source of Truth
type: concept
status: active
updated_at: "2026-04-19"
page_id: concept-single-source-of-truth
source_paths:
  - infrastructure.yml
related:
  - page: entities/infrastructure-spec.md
    relation: defines
  - page: concepts/infrastructure-helpers.md
    relation: uses
  - page: concepts/docker-app-route-lock.md
    relation: uses
  - page: concepts/spec-validation.md
    relation: validates
  - page: features/inventory-plugin.md
    relation: consumes
tags: [architecture, ssot, declarative]
quality_score: "0.9"
---

# Single Source of Truth

`infrastructure.yml` at the repo root is the declarative spec that every tool in the homelab reads from. No host IP, port, or service metadata is hardcoded in templates or roles — everything derives from this file at runtime.

## Key Details

**Consumers** (all read `infrastructure.yml` directly or via derived artifacts):
- **OpenTofu** — `local.infrastructure` in `terraform/main.tf:29` reads the YAML via `yamldecode(file(...))`
- **Ansible inventory plugin** — `ansible/plugins/inventory/homelab_infrastructure.py:69` calls `load_infrastructure_config()` to build hosts, groups, and variables
- **docker-app role** — deploys Docker Compose projects from per-host `docker_app` entries
- **Technitium role** — creates DNS A records from host IPs and proxy metadata
- **Homepage role** — renders dashboard tiles and bookmarks from service declarations
- **Traefik role** — generates reverse proxy routes from proxy flags and the route lock
- **Generated docs** — `scripts/render_homelab_docs.py` turns the spec into JSON/Markdown artifacts under `generated/`

**Declarative controls per host**:
- `ansible_roles: [role1, role2]` — explicit role stack
- `ansible_common: true|false` — whether to apply the common LXC role
- `docker_app: [...]` — list of Docker Compose projects with source, env, volumes, and discovery metadata

**Top-level spec**: `homepage.bookmarks` declares management bookmarks that must target HTTP(S) or proxied services, resolved through the same helper logic used by DNS/proxy/docs.

## Source References

- [infrastructure.yml](../../infrastructure.yml) — the declarative spec itself

## See Also

- [Infrastructure Spec Entity](../entities/infrastructure-spec.md) — schema and validation rules
- [Infrastructure Helpers](../concepts/infrastructure-helpers.md) — Python helper layer consuming the spec
- [Spec Validation](../concepts/spec-validation.md) — how the spec is validated
- [Deploy Flow](../flows/deploy-flow.md) — how SSOT flows into actual deployments
- [Operator Documentation Artifacts](../features/operator-documentation-artifacts.md) — docs generated from the same model

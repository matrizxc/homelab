---
title: Infrastructure Helpers
type: concept
status: active
updated_at: "2026-04-21"
page_id: concept-infrastructure-helpers
source_paths:
  - ansible/infrastructure_helpers.py
  - ansible/filter_plugins/homelab.py
related:
  - page: concepts/single-source-of-truth.md
    relation: consumes
  - page: entities/infrastructure-spec.md
    relation: reads
  - page: concepts/docker-app-route-lock.md
    relation: integrates
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [helpers, filters, python]
quality_score: "0.9"
---

# Infrastructure Helpers

The shared Python helper layer canonicalizes service URLs, proxy hostnames, DNS alias targets, Homepage bookmarks, and current-host service/mount lookups. It is consumed by Jinja templates (via Ansible filter plugins) and by the doc/route-lock generation scripts.

## Key Details

**Core module** (`ansible/infrastructure_helpers.py`):
- `normalized_host_roles()` — safely coerces `ansible_roles` from either a string or list, trimming whitespace, so downstream code always sees `list[str]`
- `proxmox_hostnames()` / `proxmox_hostname()` / `proxmox_host()` — dynamic Proxmox host resolution (no hardcoded `pve` key)
- `service_hostname()` — resolves proxy hostname overrides
- `host_config()`, `host_service()`, `host_mounts()` — current-host data accessors
- `service_urls()`, `primary_service_url()` — URL construction from proto/port/proxy flags
- `host_dns_target_ip()` — returns DNS server IP for proxied hosts, backend IP otherwise
- `proxy_alias_records()` — merges service aliases with route-lock aliases for DNS
- `homepage_bookmarks()` — resolves bookmark entries from the spec
- `zfs_datasets_from_mounts()`, `unprivileged_mount_hosts()`, `bind_mount_ownership()` — UID mapping for bind mounts

**Filter plugin** (`ansible/filter_plugins/homelab.py`):
Exposes all helper functions as `homelab_*` Jinja filters (e.g., `homelab_host_service`, `homelab_proxy_alias_records`, `homelab_proxmox_host`, `homelab_proxmox_hostname`). Templates call these filters on `infrastructure_config` to resolve host-local values from `inventory_hostname` rather than hardcoding names.

**Key design principle**: Service-specific roles and templates resolve the current host from `inventory_hostname` through these helpers. If a role moves to a different hostname, no template patching is needed. The Proxmox host is resolved dynamically via `proxmox_hostname()`/`proxmox_host()` — templates never hardcode `infrastructure_config.hosts.pve`.

## Source References

- [infrastructure_helpers.py](../../ansible/infrastructure_helpers.py) — core Python helpers
- [homelab.py](../../ansible/filter_plugins/homelab.py) — Ansible filter bridge

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — what these helpers consume
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — route-lock helpers consumed here
- [Inventory Plugin](../features/inventory-plugin.md) — injects `infrastructure_config` into play

---
title: "Validation Normalization, Dynamic Proxmox Resolution, and Route Discovery Hardening"
type: bug
status: active
updated_at: "2026-04-29"
page_id: bug-normalization-and-hardening
source_paths:
  - ansible/infrastructure_spec.py
  - ansible/infrastructure_helpers.py
  - ansible/filter_plugins/homelab.py
  - ansible/docker_app_routes.py
  - ansible/plugins/inventory/homelab_infrastructure.py
  - ansible/roles/homepage/templates/services.yaml.j2
  - ansible/roles/homepage/templates/proxmox.yaml.j2
  - ansible/roles/traefik/tasks/main.yml
  - ansible/roles/traefik/templates/homelab-routed-guest-route.service.j2
  - scripts/render_homelab_docs.py
  - scripts/update_docker_app_route_lock.py
related:
  - page: concepts/spec-validation.md
    relation: fixed-in
  - page: concepts/infrastructure-helpers.md
    relation: fixed-in
  - page: concepts/docker-app-route-lock.md
    relation: fixed-in
  - page: features/inventory-plugin.md
    relation: fixed-in
  - page: features/homepage-dashboard.md
    relation: fixed-in
  - page: features/traefik-proxy.md
    relation: fixed-in
  - page: features/operator-documentation-artifacts.md
    relation: fixed-in
tags: [validation, normalization, security, correctness]
quality_score: "0.85"
---

# Validation Normalization, Dynamic Proxmox Resolution, and Route Discovery Hardening

A set of cross-cutting bugs where validated inputs survived into runtime consumers unchanged, where templates hardcoded Proxmox host references, and where route discovery was too permissive.

## Cause

Seven distinct root causes:

1. **No in-place normalization in validator** (`infrastructure_spec.py`): `_require_non_empty_string()` and other validators checked values but returned the original raw strings. Whitespace-padded values like `proto: "http "` passed validation but broke downstream string comparisons in `service_urls()` and other helpers. Uppercase SHA256 digests passed validation but generated mismatched integrity checks.

2. **`ansible_roles` string accepted but consumed as list** (`infrastructure_helpers.py`, `update_docker_app_route_lock.py`): The validator accepted `ansible_roles: "homepage"` (a string) via `_normalize_roles()`, but `homepage_hosts()` iterated `list(host.get("ansible_roles", []))`, producing `['h', 'o', 'm', 'e', ...]` instead of `["homepage"]`.

3. **Hardcoded Proxmox host key** (`hosts.pve`): Templates and tasks in `services.yaml.j2`, `proxmox.yaml.j2`, `main.yml` (Traefik), and `homelab-routed-guest-route.service.j2` all referenced `infrastructure_config.hosts.pve` directly. Renaming or moving the Proxmox host would break inventory rendering, route setup, and Homepage config.

4. **Homepage `proxmoxType` hardcoded to `lxc`** (`services.yaml.j2:16`): Every VMID-backed service was tagged `proxmoxType: lxc` regardless of `guest_type`, so VM guests like `nixos` showed incorrect type in the dashboard. A later OpenChamber regression found that Homepage expects VM guests as `qemu`, not the repo's internal `vm` label.

5. **Route discovery ignored `traefik.enable=false`** (`docker_app_routes.py:230-291`): All compose services with Traefik router labels generated routes regardless of `traefik.enable` value, so explicitly disabled services could be exposed.

6. **Route lock missing-file fallback was silent** (`docker_app_routes.py:29-32`): `load_docker_app_route_lock()` returned an empty apps list when the lock file didn't exist, making downstream code assume the file was valid and present.

7. **Inventory plugin hardcoded ProxyJump fallback** (`homelab_infrastructure.py:153-154`): When no `proxmox_host` entry was found, the plugin silently fell back to `192.168.1.100` for SSH ProxyJump — a stale IP that could route to the wrong host.

8. **Generated docs `ansible_common` mismatch** (`render_homelab_docs.py`): `build_host_inventory()` defaulted `ansible_common` to `True` unconditionally, while the real inventory defaults it based on `guest_type == "lxc"` and group. Route TLS was always reported as `"dns"` regardless of whether hostnames used the internal or public domain.

## Fix

- **Validator normalizes in place** (`infrastructure_spec.py`): Every validator that transforms values (strip, lower, coerce) now writes the normalized result back into the data dict. Downstream consumers receive clean data.
- **`normalized_host_roles()` helper** (`infrastructure_helpers.py`): New function safely coerces `ansible_roles` from string or list, trimming whitespace. Used by `homepage_hosts()` and `_homepage_hostnames()` in the route-lock script.
- **Dynamic Proxmox resolution** (`infrastructure_helpers.py`, `homelab.py`): New `proxmox_hostnames()`, `proxmox_hostname()`, `proxmox_host()` functions. Templates now use `homelab_proxmox_hostname` and `homelab_proxmox_host` filters instead of `hosts.pve`.
- **`proxmoxType` respects Homepage's schema** (`services.yaml.j2`): The template no longer hardcodes `lxc`; VM guests render as `qemu` and containers render as `lxc`.
- **`traefik.enable=false` respected** (`docker_app_routes.py`): `parse_compose_routes()` checks the `traefik.enable` label and skips services where it is explicitly false.
- **Missing route lock is an error** (`docker_app_routes.py`): `load_docker_app_route_lock()` raises `DockerAppRouteError` when the file doesn't exist.
- **No silent ProxyJump fallback** (`homelab_infrastructure.py`): Removes the hardcoded `192.168.1.100` fallback. If no static `proxmox_host` is found and guest hosts exist, raises `AnsibleError`.
- **`proxmox_host` requires static IP** (`infrastructure_spec.py`): Validator now rejects `ip: dhcp` on `proxmox_host` entries.
- **Generated docs match runtime** (`render_homelab_docs.py`): `build_host_inventory()` uses `normalized_host_roles()` and computes `ansible_common` based on `guest_type`/group. `build_service_catalog()` resolves route TLS mode to `"internal"` or `"dns"` based on hostname templates.

## Prevention

- All normalization bugs are covered by regression tests in `test_infrastructure_spec.py` (whitespace, SHA256 case, string roles), `test_docker_app_routes.py` (traefik.enable=false, missing lock file), `test_update_docker_app_route_lock.py` (string ansible_roles), `test_render_homelab_docs.py` (ansible_common default, TLS mode resolution), and `test_rendered_templates.py` (dynamic Proxmox hostname).
- The validator now acts as a true normalization boundary: downstream code can assume clean data.

## See Also

- [Homepage OpenChamber Card Name and Proxmox Stats](homepage-openchamber-card-stats.md) — follow-up Homepage schema regression

---
title: Inventory Plugin
type: feature
status: active
updated_at: "2026-04-21"
page_id: feature-inventory-plugin
source_paths:
  - ansible/plugins/inventory/homelab_infrastructure.py
  - ansible/inventory.yml
related:
  - page: concepts/single-source-of-truth.md
    relation: consumes
  - page: concepts/spec-validation.md
    relation: uses
  - page: features/ansible-playbook-orchestration.md
    relation: feeds
  - page: concepts/infrastructure-helpers.md
    relation: enables
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [ansible, inventory, plugin]
quality_score: "0.9"
---

# Inventory Plugin

The `homelab_infrastructure` Ansible inventory plugin reads `infrastructure.yml` and builds the complete inventory: hosts, groups, variables, and SSH connection settings. It validates the spec on every inventory render.

## Key Details

**Plugin class** (`ansible/plugins/inventory/homelab_infrastructure.py:46`): Extends `BaseInventoryPlugin`. Configured via `inventory.yml` which specifies `plugin: homelab_infrastructure` and `infrastructure_file: ../infrastructure.yml`.

**Inventory construction**:
- Creates `proxmox_host` and `lxc` groups
- For `proxmox_host` entries: adds host to `proxmox_host` group, sets `homelab_roles`, `homelab_common=False`, `homelab_host_tag=host`
- For LXC entries: creates a canonical group (avoids name collision with hostname via `_group` suffix), adds to `lxc` parent, sets `homelab_roles`, `homelab_common`, `homelab_docker_app`, `homelab_host_tag=<hostname>`
- Sets `ansible_host` to the host IP
- Sets `infrastructure_config` and `docker_app_route_lock` as group vars on `all`

**SSH proxy**: All LXC hosts share `ansible_ssh_common_args` on the `lxc` group — ProxyJump through the Proxmox bastion IP, with `StrictHostKeyChecking=accept-new`, disabled multiplexing, timeout/retry settings. The Proxmox bastion IP is resolved dynamically from the validated `infrastructure_config` — if no `proxmox_host` entry exists with a static IP, inventory rendering fails with `AnsibleError` rather than falling back to a hardcoded default.

**Role resolution** (`_resolve_roles`): Explicit `ansible_roles` wins; otherwise if hostname matches an available role name, that role is used. Validates that every non-DHCP host resolves to some Ansible work.

**Validation**: Calls `load_infrastructure_config()` and `load_docker_app_route_lock()` during `parse()`, raising `AnsibleError` on any validation failure. This means broken specs fail fast at inventory time.

## Source References

- [homelab_infrastructure.py](../../ansible/plugins/inventory/homelab_infrastructure.py) — plugin implementation
- [inventory.yml](../../ansible/inventory.yml) — inventory source config

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — what the plugin reads
- [Spec Validation](../concepts/spec-validation.md) — validation applied during inventory build
- [Infrastructure Helpers](../concepts/infrastructure-helpers.md) — helpers available via `infrastructure_config`

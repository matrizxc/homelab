---
title: Infrastructure Spec Entity
type: entity
status: active
updated_at: "2026-04-24"
page_id: entity-infrastructure-spec
source_paths:
  - infrastructure.yml
  - ansible/infrastructure_spec.py
related:
  - page: concepts/single-source-of-truth.md
    relation: defines
  - page: concepts/spec-validation.md
    relation: validated-by
  - page: features/inventory-plugin.md
    relation: consumed-by
tags: [schema, entity, yaml]
quality_score: "0.88"
---

# Infrastructure Spec Entity

The infrastructure spec is the YAML schema defined by `infrastructure.yml` and enforced by `infrastructure_spec.py`. This page documents the entity structure and validation rules.

## Schema

### Top-Level Keys

| Key | Required | Description |
|---|---|---|
| `domain` | yes | Internal DNS domain (e.g., `internal`) |
| `gateway` | yes | Default gateway IP |
| `subnet` | yes | CIDR subnet (e.g., `192.168.1.0/24`) |
| `dns_server` | yes | DNS server IP (the infra host) |
| `hosts` | yes | Map of hostname → host config |
| `homepage` | no | Dashboard config (bookmarks, including optional explicit `url` overrides) |

### Host Keys

| Key | Required | Description |
|---|---|---|
| `description` | yes | Human-readable description |
| `group` | yes | Ansible group (`proxmox_host`, `nas`, `apps`, etc.) |
| `ip` | yes | Static IP or `dhcp` (not allowed for `proxmox_host`) |
| `vmid` | conditional | Required for managed LXCs (not for proxmox_host or dhcp) |
| `ansible_roles` | conditional | Explicit role stack (string or list); auto-resolved if hostname matches role name |
| `ansible_common` | no | Apply common role (default: true for LXCs, false for VMs and proxmox_host) |
| `docker_app` | no | List of Docker Compose projects |
| `mounts` | no | List of `{host, lxc}` bind mounts |
| `services` | yes | Map of service name → service config (can be empty `{}`) |
| `ram`, `cores`, `disk` | no | LXC resource allocations |
| `privileged` | no | Unprivileged by default |
| `tags` | no | Proxmox tags |

### Service Keys

| Key | Required | Description |
|---|---|---|
| `description` | yes | Human-readable |
| `port` | yes | TCP/UDP port number |
| `proto` | yes | One of: `dns`, `http`, `https`, `smb` |
| `proxy` | no | Route through Traefik |
| `proxy_hostname` | no | Override hostname (requires `proxy: true`) |
| `tls` | no | `dns` (Cloudflare ACME) or `internal` (self-signed); requires `proxy: true`; omitted means no explicit TLS mode |
| `icon` | no | Homepage icon filename |

### Docker App Keys

| Key | Required | Description |
|---|---|---|
| `name` | yes | Unique app name on this host |
| `source` | yes | `git`, `compose_url`, or `homelab_template` |
| `repo_url` | conditional | Required for `git`; optional provenance for others |
| `ref` | conditional | Git ref (required for `git`) |
| `compose_path` | no | Relative compose path for `git` (auto-detected) |
| `compose_url` | conditional | Pinned URL (required for `compose_url`) |
| `sha256` | conditional | Content digest (required for `compose_url`; normalized to lowercase) |
| `compose_template` | conditional | Template path (required for `homelab_template`) |
| `discovery_service` | no | Homepage discovery; auto-detected when unambiguous |
| `env` | no | Dict of env vars for `.env` |
| `volumes` | no | List of host paths (strings) or dicts (`path`, `owner`, `group`, `mode`) to pre-create |
| `homepage` | no | `{name, group, icon, description}` for dashboard |

## Source References

- [infrastructure.yml](../../infrastructure.yml) — the spec instance
- [infrastructure_spec.py](../../ansible/infrastructure_spec.py) — validation rules

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — how consumers use this spec
- [Spec Validation](../concepts/spec-validation.md) — validation enforcement details
- [Inventory Plugin](../features/inventory-plugin.md) — translates spec to Ansible inventory

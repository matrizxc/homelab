---
title: Tailscale Subnet Router
type: feature
status: active
updated_at: "2026-04-23"
page_id: feature-tailscale
source_paths:
  - ansible/roles/tailscale/tasks/main.yml
  - ansible/roles/tailscale/defaults/main.yml
  - ansible/roles/tailscale/handlers/main.yml
  - ansible/roles/tailscale/meta/main.yml
  - ansible/roles/tailscale/templates/ethtool-gro.j2
  - ansible/requirements.yml
related:
  - page: features/ansible-playbook-orchestration.md
    relation: orchestrated-by
  - page: features/proxmox-host.md
    relation: depends-on-routes-from
  - page: features/technitium-dns.md
    relation: peer-service
  - page: features/traefik-proxy.md
    relation: peer-service
tags: [network, vpn, tailscale, ansible-role]
---

# Tailscale Subnet Router

The `tailscale` role configures a Tailscale subnet router and exit node inside an LXC container. It delegates Tailscale installation, authentication, and `tailscale up` management to the [`artis3n.tailscale.machine`](https://galaxy.ansible.com/ui/repo/published/artis3n/tailscale/) collection role, while retaining homelab-specific network tuning.

## What the Role Does

1. **ethtool GRO optimisation** — deploys `/etc/network/if-up.d/ethtool-gro` to enable `rx-udp-gro-forwarding` for improved WireGuard UDP throughput, and applies it immediately.
2. **Static routes for advertised subnets** — reads routed guest subnets from `infrastructure_config` and writes `systemd-networkd` drop-ins so the Tailscale LXC can reach subnets it advertises (e.g. `192.168.2.0/24 via 192.168.1.234`).
3. **Tailscale install & auth** — delegates to `artis3n.tailscale.machine` for:
   - apt repository setup and Tailscale package installation
   - Service enablement
   - Idempotent `tailscale up` with auth key, advertised routes, exit node, and `--accept-dns=false --reset`

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `tailscale_interface` | `eth0` | Network interface for ethtool GRO tuning |
| `tailscale_advertise_routes` | `["192.168.1.0/24", "192.168.2.0/24"]` | Subnets to advertise to the tailnet |
| `tailscale_advertise_exit_node` | `true` | Advertise this node as a Tailscale exit node |
| `tailscale_auth_key` | `""` | Tailscale auth key. Override via `vault_tailscale_auth_key` in group vars |

## Collection Mapping

The role maps its variables to the collection role:

| Local variable | Collection variable |
|---|---|
| `tailscale_auth_key` | `tailscale_authkey` |
| Built from routes + exit node + `--accept-dns=false --reset` | `tailscale_args` |
| `true` when `tailscale_auth_key` is empty | `tailscale_up_skip` |

## Collection Dependency

Declared in `ansible/requirements.yml`:

```yaml
collections:
  - name: artis3n.tailscale
    version: ">=1.2.1"
```

And in `ansible/roles/tailscale/meta/main.yml`:

```yaml
collections:
  - artis3n.tailscale
```

## Migration from Manual Install

The role includes a one-time cleanup task that removes legacy apt artefacts left behind by the previous `curl \| sh` installation method:

- `/etc/apt/sources.list.d/tailscale.list`
- `/usr/share/keyrings/tailscale-archive-keyring.gpg`

This prevents conflicts with the collection's `deb822_repository` module.

## Source References

- [tasks/main.yml](../../ansible/roles/tailscale/tasks/main.yml) — role tasks
- [defaults/main.yml](../../ansible/roles/tailscale/defaults/main.yml) — role defaults
- [handlers/main.yml](../../ansible/roles/tailscale/handlers/main.yml) — service restart handlers
- [meta/main.yml](../../ansible/roles/tailscale/meta/main.yml) — role metadata
- [templates/ethtool-gro.j2](../../ansible/roles/tailscale/templates/ethtool-gro.j2) — GRO optimisation script
- [requirements.yml](../../ansible/requirements.yml) — Galaxy collections

## See Also

- [Ansible Playbook Orchestration](../features/ansible-playbook-orchestration.md) — how roles are scheduled
- [Proxmox Host Configuration](../features/proxmox-host.md) — provides static routes to guest subnets
- [Deploy Flow](../flows/deploy-flow.md) — full deployment sequence

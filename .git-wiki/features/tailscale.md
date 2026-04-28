---
title: Tailscale Subnet Router
type: feature
status: active
updated_at: "2026-04-26"
page_id: feature-tailscale
source_paths:
  - ansible/roles/tailscale/tasks/main.yml
  - ansible/roles/tailscale/defaults/main.yml
  - ansible/roles/tailscale/handlers/main.yml
  - ansible/roles/tailscale/meta/main.yml
  - ansible/roles/tailscale/templates/ethtool-gro.j2
  - ansible/requirements.yml
  - terraform/tailscale-tun.tf
  - infrastructure.yml
related:
  - page: features/ansible-playbook-orchestration.md
    relation: orchestrated-by
  - page: features/proxmox-host.md
    relation: depends-on-routes-from
  - page: features/technitium-dns.md
    relation: peer-service
  - page: features/traefik-proxy.md
    relation: peer-service
tags: [network, vpn, tailscale, ansible-role, lxc]
quality_score: "0.88"
---

# Tailscale Subnet Router

The homelab runs a Tailscale subnet router and exit node inside an **unprivileged LXC container** (`tailscale`, VMID 100, IP `192.168.1.100`). This provides:

- **Subnet routing** — access to `192.168.1.0/24` and `192.168.2.0/24` from any Tailscale device
- **Exit node** — route all internet traffic through the homelab
- **Split DNS** — `.internal` domain resolution via Technitium DNS (`192.168.1.120`)

## LXC Configuration

Tailscale requires a TUN device (`/dev/net/tun`) to create its VPN interface. Unprivileged LXCs do not get this by default, so a Terraform `null_resource` patches the container config after creation:

**`terraform/tailscale-tun.tf`**:
- Adds `lxc.cgroup2.devices.allow: c 10:200 rwm` to `/etc/pve/lxc/100.conf`
- Adds `lxc.mount.entry: /dev/net/tun dev/net/tun none bind,create=file` to `/etc/pve/lxc/100.conf`
- Triggers `pct reboot 100` to apply the device rules

This runs as a `remote-exec` provisioner via SSH to the Proxmox host. It is idempotent (uses `grep -q` to avoid duplicate lines).

## Infrastructure Spec

The `tailscale` host in `infrastructure.yml`:

```yaml
tailscale:
  ip: 192.168.1.100
  vmid: 100
  description: Tailscale subnet router
  group: network
  ram: 512
  cores: 1
  disk: 4
  privileged: false
  ansible_common: true
  ansible_roles: [tailscale]
  tags: [network, tailscale, vpn]
  services: {}
```

## What the Role Does

1. **ethtool GRO optimisation** — deploys `/etc/network/if-up.d/ethtool-gro` to enable `rx-udp-gro-forwarding` for improved WireGuard UDP throughput, and applies it immediately.
2. **Static routes for advertised subnets** — reads routed guest subnets from `infrastructure_config` and writes `systemd-networkd` drop-ins so the Tailscale LXC can reach subnets it advertises (e.g. `192.168.2.0/24 via 192.168.1.234`).
3. **Tailscale install & auth** — delegates to `artis3n.tailscale.machine` for:
   - apt repository setup and Tailscale package installation
   - Service enablement
   - Idempotent `tailscale up` with auth key, advertised routes, exit node, and `--accept-dns=false --reset`

## Operational Safety

Routine Ansible runs should exclude the Tailscale LXC when the current remote access path must stay up:

```bash
cd ansible && ansible-playbook -i inventory.yml site.yml --limit 'all:!tailscale'
```

Use `--limit`, not only tags, because limiting prevents Ansible from targeting or gathering facts on the Tailscale LXC. The Tailscale role can restart `tailscaled` and `systemd-networkd`, and its collection-managed `tailscale up` state includes `--reset`, so targeting the host can cause a short VPN interruption.

When intentionally changing Tailscale, run it explicitly:

```bash
cd ansible && ansible-playbook -i inventory.yml site.yml --limit tailscale --tags tailscale
```

If VMID 100 reboots during `tofu apply` or `make deploy`, check `terraform/tailscale-tun.tf`: the TUN passthrough provisioner runs `pct reboot 100` when that resource is created or replaced so `/dev/net/tun` device rules take effect.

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
- [tailscale-tun.tf](../../terraform/tailscale-tun.tf) — TUN device passthrough
- [infrastructure.yml](../../infrastructure.yml) — host definition

## See Also

- [Ansible Playbook Orchestration](../features/ansible-playbook-orchestration.md) — how roles are scheduled
- [Proxmox Host Configuration](../features/proxmox-host.md) — provides static routes to guest subnets
- [Deploy Flow](../flows/deploy-flow.md) — full deployment sequence
- [Technitium DNS](../features/technitium-dns.md) — split DNS for `.internal`

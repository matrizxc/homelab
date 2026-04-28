---
title: Proxmox Host Configuration
type: feature
status: active
updated_at: "2026-04-21"
page_id: feature-proxmox-host
source_paths:
  - ansible/roles/proxmox-host/tasks/main.yml
  - ansible/roles/proxmox-host/handlers/main.yml
  - ansible/roles/proxmox-host/defaults/main.yml
  - ansible/roles/proxmox-host/templates/lxc-static-arp.sh.j2
  - ansible/roles/proxmox-host/templates/lxc-static-arp.service.j2
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: concepts/infrastructure-helpers.md
    relation: uses-filters
  - page: features/sanoid.md
    relation: co-located
  - page: features/tailscale.md
    relation: provides-routes-for
tags: [proxmox, zfs, host, arp, tailscale]
quality_score: "0.9"
---

# Proxmox Host Configuration

The `proxmox-host` role configures the Proxmox VE hypervisor itself — ZFS datasets, UID mapping for bind mounts, POSIX ACLs for shared media, datastores, boot optimizations, static ARP, SSH key injection into LXCs, and Tailscale subnet router tuning. All data derives from `infrastructure_config`.

## Key Details

**ZFS datasets** (`proxmox-host/tasks/main.yml:7`): Built from all hosts' `mounts[*].host` paths that match `tank-nvme/<name>`, plus `tank-nvme/backups`. Each gets `compression: lz4` and a mountpoint under `/mnt/`. The `homelab_zfs_datasets` filter converts the list.

**Bind mount ownership**: For unprivileged LXCs, the `homelab_unprivileged_mount_hosts` and `homelab_bind_mount_ownership` filters identify which mount paths need UID 101000 ownership (unprivileged LXC UID mapping). The role sets `owner: 101000, group: 101000` on these paths.

**Shared media ACLs** (`proxmox-host/tasks/main.yml:157`): `tank-nvme/media` gets `acltype=posixacl` on the ZFS dataset, plus `setfacl` rules granting rwx to UIDs 0, 1000, and 101000. Default ACLs ensure new files inherit permissions. This handles the mix of privileged (Docker UID 0/1000) and unprivileged (UID 101000) access.

**Subuid/subgid mapping**: Ensures `root:100000:65536` entries in `/etc/subuid` and `/etc/subgid` for unprivileged LXC user namespace mapping.

**Static ARP** (`lxc-static-arp.sh.j2`): A systemd service sets permanent ARP entries for all LXC MACs. Restarts on every Ansible run to pick up new MACs after `tofu apply` recreates containers.

**Boot optimizations**: `noatime` on root mount, `vm.swappiness=1` via sysctl.

**Proxmox datastores**: Registers ZFS pool and directory datastores via `pvesm add`.

**SSH key injection**: Pushes `~/.ssh/id_ed25519.pub` into each LXC's `authorized_keys` via `pct exec`.

**Tailscale LXC host-side network tuning** (`proxmox-host/tasks/main.yml:484`): The Tailscale subnet router LXC (VMID 100, group: network) runs Tailscale with `--advertise-routes=192.168.1.0/24,192.168.2.0/24`. Because this LXC uses systemd-networkd (not ifupdown), the role deploys an `ethtool-gro.service` systemd unit that applies `ethtool -K eth0 rx-udp-gro-forwarding on` and `rx-gro-list off` after `systemd-networkd.service`. A stale `if-up.d` script is removed. This survives LXC reboots.

> Note: The Tailscale LXC's own ethtool GRO configuration and static routes are now managed by the [`tailscale` role](../features/tailscale.md), which delegates Tailscale installation to the `artis3n.tailscale.machine` collection while retaining homelab-specific network tuning.

**Tailscale LXC static routes (legacy host-side)** (`proxmox-host/tasks/main.yml:503`): The LXC advertises `192.168.2.0/24` but its default gateway (`192.168.1.254`) does not know that subnet. The role injects a systemd-networkd drop-in (`/etc/systemd/network/eth0.network.d/static-routes.conf`) with a persistent route `192.168.2.0/24 via 192.168.1.234` (Proxmox's `vmbr1` bridge IP). Routes are defined in `tailscale_static_routes` and applied via `systemctl restart systemd-networkd` inside the LXC.

## Source References

- [proxmox-host/tasks/main.yml](../../ansible/roles/proxmox-host/tasks/main.yml) — role tasks

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — mount data source
- [Sanoid](../features/sanoid.md) — ZFS snapshot service, also runs on proxmox host
- [Infrastructure Helpers](../concepts/infrastructure-helpers.md) — ZFS/ACL filters
- [Garage](../features/garage.md) — consumes host-managed ZFS dataset and ACL behavior

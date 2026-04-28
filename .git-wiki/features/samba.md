---
title: Samba File Server
type: feature
status: active
updated_at: "2026-04-17"
page_id: feature-samba
source_paths:
  - ansible/roles/samba/tasks/main.yml
  - ansible/roles/samba/handlers/main.yml
  - ansible/roles/samba/templates/smb.conf.j2
  - ansible/roles/samba/defaults/main.yml
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: features/proxmox-host.md
    relation: depends-on
tags: [samba, nas, files]
quality_score: "0.9"
---

# Samba File Server

Samba runs on LXC 110 (192.168.1.110) as a native service (not Docker), providing SMB file shares with shadow_copy2 for ZFS snapshot browsing. Share definitions derive entirely from `infrastructure.yml` mounts.

## Key Details

**Mount-driven shares** (`ansible/roles/samba/tasks/main.yml:3`): The `homelab_host_mounts` filter resolves the current host's mounts. Each mount entry becomes one Samba share — `host` path is the backend ZFS dataset, `lxc` path is the share directory.

**Current shares** (from `infrastructure.yml`):
- `/data/files` → `tank-nvme/files` (Samba file shares)
- `/data/media` → `tank-nvme/media` (Samba media share, shared with Immich + OpenCloud)

**Configuration** (`smb.conf.j2`): Template renders shares from the mounts list. shadow_copy2 VFS module exposes ZFS snapshots as Windows Previous Versions.

**User setup**: Creates a dedicated `samba` system user/group. Password set from vault (`vault_samba_password`) on first run only (`pdbedit` check).

**Validation**: `testparm -s` runs after config deployment to verify smb.conf syntax.

**Service management**: `smbd` enabled and started via systemd.

## Source References

- [samba/tasks/main.yml](../../ansible/roles/samba/tasks/main.yml) — role tasks
- [smb.conf.j2](../../ansible/roles/samba/templates/smb.conf.j2) — config template

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — mount definitions
- [Proxmox Host](../features/proxmox-host.md) — ZFS dataset and ACL setup
- [Sanoid](../features/sanoid.md) — ZFS snapshots powering shadow_copy2

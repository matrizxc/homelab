---
title: Sanoid ZFS Snapshots
type: feature
status: active
updated_at: "2026-04-24"
page_id: feature-sanoid
source_paths:
  - ansible/roles/sanoid/tasks/main.yml
  - ansible/roles/sanoid/handlers/main.yml
  - ansible/roles/sanoid/templates/sanoid.conf.j2
  - ansible/roles/sanoid/defaults/main.yml
related:
  - page: features/proxmox-host.md
    relation: runs-on
  - page: features/samba.md
    relation: powers-shadow-copy
tags: [zfs, snapshots, backup, sanoid]
quality_score: "1.0"
---

# Sanoid ZFS Snapshots

Sanoid runs on the Proxmox host (not inside LXCs) and automates ZFS snapshot creation and pruning. It powers Samba's shadow_copy2 Previous Versions feature and is the first layer of the backup strategy.

## Key Details

**Deployment** (`ansible/roles/sanoid/tasks/main.yml`):
1. Create `/etc/sanoid` config directory
2. Deploy `sanoid.conf` from template
3. Enable and start `sanoid.timer`

**Configuration** (`sanoid.conf.j2`): Template renders dataset snapshot policies. Dataset list comes from all hosts' `mounts[*].host` paths — same ZFS datasets that proxmox-host creates. This includes app data like `tank-nvme/bifrost` as well as shared media and file stores.

**Sanoid package**: Installed by the proxmox-host role (not the sanoid role itself).

**Backup strategy context**: Sanoid is Layer 1 (local ZFS snapshots). Planned Layer 1.5 is `zfs send` replication to `tank-hdd/replicas` (pending HDDs). Layer 2 is rclone to Backblaze B2 (pending).

**Integration with Samba**: shadow_copy2 VFS module in smb.conf exposes Sanoid's snapshots as Windows Previous Versions — users can right-click a file and restore from a snapshot.

## Source References

- [sanoid/tasks/main.yml](../../ansible/roles/sanoid/tasks/main.yml) — role tasks
- [sanoid.conf.j2](../../ansible/roles/sanoid/templates/sanoid.conf.j2) — config template

## See Also

- [Proxmox Host](../features/proxmox-host.md) — creates the ZFS datasets and installs sanoid
- [Samba](../features/samba.md) — consumes snapshots via shadow_copy2

# Storage Layout

*Last updated: 2026-04-29*

## ZFS Pools

| Pool | Drives | Topology | Size | Proxmox Datastore | Content Types |
|---|---|---|---|---|---|
| `tank-fast` | P3700 (nvme0n1) | Single | 744GB | `tank-fast` (zfspool) | rootdir, images |
| `tank-nvme` | P4510 ×2 (nvme1n1, nvme2n1) | Mirror | 1.81TB | `tank-nvme` (zfspool) | rootdir, images |

## LVM (Boot Drive)

| Volume | Size | Purpose |
|---|---|---|
| `pve/root` | 96GB | Proxmox OS (`/`) |
| `pve/swap` | 8GB | Swap (swappiness=1) |
| `pve/data` | ~349GB | LVM thin pool (unused — LXCs moved to tank-fast) |

## ZFS Datasets

### tank-nvme (NAS data)

| Dataset | Mountpoint | Compression | Purpose |
|---|---|---|---|
| `tank-nvme/files` | `/mnt/tank-nvme/files` | lz4 | Samba file shares |
| `tank-nvme/media` | `/mnt/tank-nvme/media` | lz4 | Media files (Samba share) |
| `tank-nvme/opencloud` | `/mnt/tank-nvme/opencloud` | lz4 | OpenCloud data (locked filesystem) |
| `tank-nvme/immich` | `/mnt/tank-nvme/immich` | lz4 | Immich photos/videos + PostgreSQL |
| `tank-nvme/garage` | `/mnt/tank-nvme/garage` | lz4 | Garage S3 object storage |
| `tank-nvme/gitea` | `/mnt/tank-nvme/gitea` | lz4 | Gitea repositories and database |
| `tank-nvme/bifrost` | `/mnt/tank-nvme/bifrost` | lz4 | Bifrost AI gateway state |
| `tank-nvme/actual-budget` | `/mnt/tank-nvme/actual-budget` | lz4 | Actual Budget data |
| `tank-nvme/sure` | `/mnt/tank-nvme/sure` | lz4 | Sure storage, PostgreSQL, and Redis |
| `tank-nvme/vault` | `/mnt/tank-nvme/vault` | lz4 | Vault Raft storage |
| `tank-nvme/backups` | `/mnt/tank-nvme/backups` | lz4 | Proxmox backup storage |

### tank-fast (LXC/VM disks)

Managed by Proxmox — datasets auto-created as `tank-fast/subvol-<vmid>-disk-0`.

## Proxmox Datastores

| Name | Type | Path/Pool | Content |
|---|---|---|---|
| `local` | dir | `/var/lib/vz` | ISO, templates, backups, imports |
| `local-lvm` | lvmthin | `pve/data` | rootdir, images (unused now) |
| `tank-fast` | zfspool | `tank-fast` | rootdir, images |
| `tank-nvme` | zfspool | `tank-nvme` | rootdir, images |
| `tank-nvme-backups` | dir | `/mnt/tank-nvme/backups` | backup |

## Boot Drive Optimizations

- `/etc/fstab`: `noatime` on root mount
- `/etc/sysctl.d/99-swappiness.conf`: `vm.swappiness=1`
- `/tmp` on tmpfs (default)

## Future: tank-hdd

When 4× 14TB HDDs arrive:
- `zpool create tank-hdd raidz2 <disk1> <disk2> <disk3> <disk4>`
- ~28TB usable
- Datasets: `cold` (archive), `replicas` (zfs send from tank-nvme)
- Requires LSI 9207-8i HBA in IT mode connected to enclosure SATA backplane

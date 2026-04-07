# Homelab Master Context

*Last updated: 2026-04-07 10:05*

## Current State

Proxmox VE homelab — ZFS-native storage, services as LXCs, remote access via Tailscale.
All services fully deployed via OpenTofu + Ansible (IaC). Debian 13 (Trixie) on all managed LXCs.

### Architecture Overview

| Tier | Drive(s) | Pool | Purpose |
|---|---|---|---|
| Boot | Samsung MZVLQ512HALU 512GB NVMe | LVM (`pve`) | Proxmox OS only |
| Fast | Intel P3700 800GB (via AOC-SLG3-4E2P HBA) | `tank-fast` | LXC/VM root disks (Proxmox datastore) |
| NAS | Intel P4510 2TB ×2 (via AOC-SLG3-4E2P HBA) | `tank-nvme` | ZFS mirror — NAS data (files, media, backups) |
| Future | 4× 14TB HDD (RAIDz2, via LSI 9207-8i) | `tank-hdd` | Cold storage, replication target |

### ZFS Datasets (tank-nvme)

| Dataset | Mountpoint | Compression | Purpose |
|---|---|---|---|
| `tank-nvme/files` | `/mnt/tank-nvme/files` | lz4 | Samba shares |
| `tank-nvme/media` | `/mnt/tank-nvme/media` | lz4 | Shared media (Samba + OpenCloud + Immich external library) |
| `tank-nvme/opencloud` | `/mnt/tank-nvme/opencloud` | lz4 | OpenCloud data (locked filesystem) |
| `tank-nvme/immich` | `/mnt/tank-nvme/immich` | lz4 | Immich photos/videos + DB |
| `tank-nvme/garage` | `/mnt/tank-nvme/garage` | lz4 | Garage S3 object storage |
| `tank-nvme/backups` | `/mnt/tank-nvme/backups` | lz4 | Proxmox backups |

### LXC Inventory

| VMID | Name | IP | Storage | Purpose |
|---|---|---|---|---|
| 100 | ubuntu | DHCP | tank-fast (2GB) | Tailscale subnet router |
| 110 | samba | 192.168.1.110 | tank-fast (4GB) | Samba + shadow_copy2 |
| 111 | opencloud | 192.168.1.111 | tank-fast (8GB) | OpenCloud file sync (oCIS fork) |
| 112 | immich | 192.168.1.112 | tank-fast (16GB) | Immich photo management |
| 113 | garage | 192.168.1.114 | tank-fast (4GB) | Garage S3-compatible storage |
| 120 | infra | 192.168.1.120 | tank-fast (4GB) | Technitium DNS + Homepage + Caddy reverse proxy |

### Remote Access

- **Tailscale subnet router**: LXC 100 (`ubuntu`, 100.76.171.122) routes 192.168.1.0/24
- **NanoKVM**: `kvm-f982` (100.100.34.47) — BIOS/console access
- **Proxmox Web UI**: https://192.168.1.100:8006 (via subnet route)
- Proxmox host does NOT have Tailscale installed (DNS conflict with LXCs)

### Networking Notes

- **ProxyJump**: Ansible reaches LXCs via `ProxyJump=root@192.168.1.100` (Proxmox bastion). Combined with `StrictHostKeyChecking=accept-new` to auto-accept new host keys when LXCs are recreated.
- **Static ARP**: `lxc-static-arp.service` on Proxmox sets permanent ARP entries for LXC IPs on vmbr0. **Restarts on every Ansible run** to pick up new LXC MAC addresses after recreation (`tofu apply` generates new MACs).
- IP `.113` was conflicting with another device — Garage moved to `.114`
- **Local DNS**: Technitium DNS on LXC 120 (192.168.1.120) — authoritative for `.internal` zone. All LXCs use Technitium as primary DNS, `1.1.1.1` as fallback.
- **Caddy reverse proxy**: On LXC 120. Proxied hostnames resolve to Caddy IP via DNS; Caddy forwards to backend. Clean URLs: `http://immich.internal`, `http://home.internal`, `http://dns.internal`, `http://pve.internal`. Public domain services use Let's Encrypt certs via Cloudflare DNS-01: `https://opencloud.1110836.xyz`, `https://immich.1110836.xyz`, `https://home.1110836.xyz`, `https://dns.1110836.xyz`.
- **Tailscale split DNS**: Nameserver `192.168.1.120`, domains `internal` and `1110836.xyz` — enables `.internal` and public domain resolution on client devices via Tailscale.
- **Single source of truth**: `network.yml` at repo root defines all IPs, VMIDs, ports, and services. Read by Tofu, Ansible, Technitium (API), Homepage (templates), and Caddy (Caddyfile.j2).
- **Let's Encrypt via DNS-01**: Caddy uses Cloudflare DNS API to obtain wildcard certs for public domain. Internal clients resolve public domain to Caddy IP via Technitium override zone. No public exposure needed.

### Shared Media Architecture

- `tank-nvme/media` is bind-mounted into Samba (110), OpenCloud (111), and Immich (112) LXCs
- **Camera roll flow**: Phone → Syncthing/S3Drive → `tank-nvme/media` → Immich external library (RW) scans and indexes
- **Immich external library**: RW mount at `/usr/src/app/external` in Docker. Scans periodically (nightly cron + manual). Not real-time unless experimental inotify watcher enabled.
- **OpenCloud**: Bind mount at `/data/media` for read-only visibility. Do NOT rename/move files that Immich has indexed (Immich tracks by path — metadata lost on rename).
- **POSIX ACLs**: `setfacl` on `/mnt/tank-nvme/media` grants rwx to UIDs 0, 1000, 101000 (covers privileged Docker + unprivileged LXC UID mapping). Default ACLs ensure new files inherit permissions.
- **ZFS**: `acltype=posixacl` set on `tank-nvme/media` dataset

### Optimizations Applied

- Boot drive: `noatime` on root, `vm.swappiness=1`
- Boot drive health: 4% wear, 100% spare, 0 media errors (as of 2026-04-05)
- All NAS datasets: lz4 compression

### IaC & Secrets

- **OpenTofu**: `terraform/` — provisions LXCs via bpg/proxmox provider. `main.tf` loads `network.yml` into `local.network`.
- **Ansible**: `ansible/` — configures all services via roles (common, samba, opencloud, immich, garage, technitium, homepage, caddy, sanoid, proxmox-host)
- **Common role**: Base packages include `sudo`, `openssh-server`, `curl`, `wget`, `htop`, `nano`, `unattended-upgrades`
- **Ansible Vault**: secrets in `ansible/group_vars/all/vault.yml` (samba password, immich DB password, opencloud JWT secret, technitium admin password)
- **Vault password file**: `ansible/.vault_password` (gitignored, configured in `ansible.cfg`)
- **Fully automated redeploy**: `tofu apply` → `ansible-playbook site.yml` — no manual SSH key cleanup, no manual package installs
- **network.yml**: Single source of truth for all hosts/IPs/ports/services. Technitium DNS records, Homepage dashboard tiles, and Caddy reverse proxy routes are all dynamically generated from it.

### Deployed (as of 2026-04-06)

- ✅ 5 LXCs provisioned (`tofu apply`) — samba, opencloud, immich, garage, infra
- ✅ All services configured (`ansible-playbook site.yml`)
- ✅ ZFS snapshot automation (sanoid timer on Proxmox host)
- ✅ Static ARP service (persistent across reboots)
- ✅ Garage layout assigned (256 partitions, 1TB capacity, zone dc1)
- ✅ Shared media directory (`tank-nvme/media`) with POSIX ACLs — Samba + OpenCloud + Immich
- ✅ Technitium DNS (LXC 120) — `.internal` zone with A records for all hosts
- ✅ Homepage dashboard (LXC 120) — service tiles auto-generated from `network.yml`
- ✅ Caddy reverse proxy (LXC 120) — clean URLs, Caddyfile auto-generated from `network.yml`. Public domain services use Let's Encrypt via Cloudflare DNS-01 (`tls: dns` in network.yml). Internal services use HTTP. Not proxied: Garage (S3 API), Samba (SMB).
- ✅ `network.yml` — single source of truth for IPs/ports/services
- ✅ All LXCs use Technitium as primary DNS (192.168.1.120)
- ✅ Let's Encrypt wildcard cert for `*.1110836.xyz` via Cloudflare DNS-01

### Pending

- Backblaze B2 offsite backup (rclone)
- HDD evaluation: Toshiba MG08ACA14TE 14TB (~S$360) vs WD Ultrastar HC530 14TB (~S$480)
- Immich external library: create library in Immich UI pointing at `/usr/src/app/external` after deploy
- Syncthing setup for phone camera roll → `tank-nvme/media`

See also: `hardware.md`, `storage.md`, `services.md`, `README.md`

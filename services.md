# Services & Guest Inventory

*Last updated: 2026-04-21*

## Active Guests

| VMID | Name | OS | Storage | RAM | Cores | IP | Purpose |
|---|---|---|---|---|---|---|---|
| 100 | ubuntu | Ubuntu | tank-fast (2GB) | 512MB | 1 | DHCP / 100.76.171.122 (TS) | Tailscale subnet router + exit node |
| 110 | samba | Debian 13 | tank-fast (4GB) | 512MB | 1 | 192.168.1.110 | Samba + shadow_copy2 + sanoid snapshots |
| 111 | opencloud | Debian 13 | tank-fast (8GB) | 1GB | 2 | 192.168.2.111 | OpenCloud v4.0.5 file sync (oCIS fork) |
| 112 | immich | Debian 13 | tank-fast (16GB) | 4GB | 4 | 192.168.2.112 | Immich photo management (Docker) |
| 113 | garage | Debian 13 | tank-fast (4GB) | 256MB | 1 | 192.168.2.113 | Garage S3-compatible storage (Rust) |
| 120 | infra | Debian 13 | tank-fast (4GB) | 1GB | 2 | 192.168.1.120 | Technitium DNS + Homepage dashboard + Caddy reverse proxy (Docker) |

### Service Notes

- **OpenCloud** (v6.0.0): Config generated via `opencloud init`, lives at `/home/opencloud/.opencloud/config/opencloud.yaml`. Admin password printed during init. Do NOT template the config manually — it has dozens of interdependent secrets.
- **Immich**: Runs Docker Compose inside a privileged LXC (required for Docker). External library (RW) on `/data/media` for shared media — scans periodically. Create the library in Immich UI: Admin → External Libraries → path `/usr/src/app/external`.
- **Garage**: Layout must be assigned after first start (`garage -c /etc/garage/garage.toml layout assign ...`). Current: 256 partitions, 1TB capacity, zone dc1.
- **Samba**: shadow_copy2 VFS module exposes ZFS snapshots as Windows Previous Versions.
- **Technitium DNS** (LXC 120): Authoritative DNS for `.internal` zone. A records auto-managed via HTTP API from `infrastructure.yml`. Upstream forwarders: Cloudflare DoH + Google DoH. The current UI hostname is generated in `generated/service-catalog.md`.
- **Homepage** (LXC 120): Dashboard with service tiles and management bookmarks auto-generated from `infrastructure.yml`. Management bookmarks are declared under `homepage.bookmarks`; the current dashboard URL is generated in `generated/service-catalog.md`.
- **IaC contract**: Service-specific roles and package Compose templates resolve the current host from `inventory_hostname` through shared current-host helper filters, and Homepage bookmarks are restricted to HTTP(S) or proxied services declared in `infrastructure.yml`.
- **Traefik** (LXC 120): Reverse proxy with auto-generated dynamic config from `infrastructure.yml`. Public domain services use Let's Encrypt via Cloudflare DNS-01. Internal services use a private CA wildcard cert.
- **docker-app role**: Generic package-backed Docker Compose deployment role. Hosts with `packages` entries in `infrastructure.yml` get Docker Engine installed (via shared `docker` role dependency) and compose projects deployed to `/opt/<name>/`. Supports pinned `compose_url` sources or repo-managed package templates, plus `.env` generation and optional volume pre-creation. The playbook splits pre-Docker and post-Docker roles so build assets/configs exist before startup, while API-driven roles still run after containers are live.

## Service → Storage Mapping

| Service | Bind Mount (host) | Mount Inside LXC | Access Method |
|---|---|---|---|
| Samba | `/mnt/tank-nvme/files` | `/data/files` | SMB (Windows/Mac/Linux) |
| Samba | `/mnt/tank-nvme/media` | `/data/media` | SMB (Windows/Mac/Linux) |
| OpenCloud | `/mnt/tank-nvme/opencloud` | `/data/opencloud` | HTTPS + desktop/mobile sync clients |
| OpenCloud | `/mnt/tank-nvme/media` | `/data/media` | Read-only visibility (do NOT rename/move) |
| Immich | `/mnt/tank-nvme/immich` | `/data/immich` | HTTPS + Immich mobile app |
| Immich | `/mnt/tank-nvme/media` | `/data/media` → Docker `/usr/src/app/external` | External library (RW) — scans for photos |
| Garage | `/mnt/tank-nvme/garage` | `/data/garage` | S3 API (S3 Drive, Cyberduck, rclone) |

## Tailscale Network

| Device | Tailscale IP | OS | Status |
|---|---|---|---|
| ubuntu (LXC 100) | 100.76.171.122 | Linux | Subnet router (192.168.1.0/24) + exit node |
| kvm-f982 (NanoKVM) | 100.100.34.47 | Linux | Console/BIOS access |
| k-pang-m9f3x (Mac) | 100.84.73.40 | macOS | Primary workstation |
| kels-book3-pro | 100.86.103.87 | Windows | Laptop (offline) |
| kelvins-s26-ultra | 100.88.150.96 | Android | Phone |
| samsung-sm-s918b | 100.97.49.59 | Android | Phone |

## Backup Strategy

| Layer | Method | Source | Destination | Status |
|---|---|---|---|---|
| 1 | ZFS snapshots (sanoid) | tank-nvme | tank-nvme (local) | ✅ Active (sanoid.timer on Proxmox host) |
| 1.5 | zfs send replication | tank-nvme | tank-hdd/replicas | Pending (needs HDDs) |
| 2 | rclone → Backblaze B2 | tank-nvme | B2 bucket (offsite) | Pending |

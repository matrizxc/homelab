# Services & Guest Inventory

*Last updated: 2026-05-17*

## Service Categories

| Category | Purpose | Guests | Blast Radius If Lost |
|---|---|---|---|
| **Control Plane** | DNS, ingress, auth, secrets, dashboard | `infra` | **Total**: Every service becomes unreachable by name; SSO breaks; secrets unreadable; dashboard gone. Recovery order: DNS → Traefik → Vault → Pocket ID → Homepage. |
| **Network** | Tailscale subnet routing | `tailscale`, `proxmox-tailscale` | Remote access to `192.168.1.0/24` and `192.168.2.0/24` is cut off. Fallback: direct local network or Proxmox console. |
| **Storage** | File shares, object storage, sync | `samba`, `garage`, `opencloud` | File access stops. `garage` loss = S3-dependent apps (Immich, AI) cannot read/write objects. `samba` loss = SMB mounts break. `opencloud` loss = sync clients stop. |
| **Media** | Photo/video management | `immich` | Photo library UI/API unavailable. Mobile sync pauses. External library on `/data/media` remains accessible via Samba. |
| **Finance** | Personal finance apps | `actual-budget`, `sure` | Budget tracking stops. Data persists on ZFS mounts; app loss is temporary. |
| **Dev / Git** | Source control | `gitea` | Git push/pull stop. CI/web UI down. Mirror sync stops. Data persists on `/data/gitea`. |
| **AI** | Inference + chat UI | `ai` | Chat UI and API proxy stop. Circles-proxy and Open WebUI become unreachable. Bifrost data persists. |
| **VM** | NixOS utility workload | `nixos` | OpenChamber UI stops. Any NixOS-specific tools unavailable. |
| **Hypervisor** | Proxmox management | `pve` | Guest creation/management stops. Existing guests keep running. |

*Blast radius* = what breaks when this category or guest is down, assuming all others are up.

### Per-Service Blast Radius & Dependencies

| Guest | Category | If This Dies | Cascading Impact | Recovery Priority |
|---|---|---|---|---|
| `pve` | Hypervisor | Cannot create/destroy guests | Existing guests keep running | P4 |
| `tailscale` | Network | Remote access to `192.168.1.0/24` lost | None locally | P2 |
| `proxmox-tailscale` | Network | Redundant remote path lost | None if primary `tailscale` is up | P4 |
| `infra` | Control Plane | **Everything** | All `.internal` names fail; SSO fails; secrets unreadable; dashboard dead; Traefik can't route; no DNS recursion | **P1** |
| `samba` | Storage | SMB shares unavailable | Immich external library still accessible via local mount; OpenCloud can read `/data/media` directly | P2 |
| `garage` | Storage | S3 API down | Immich can't read/write S3 objects; AI (Bifrost) can't persist data | P2 |
| `opencloud` | Storage | File sync stops | Mobile/desktop clients pause. No cascade to other guests | P3 |
| `immich` | Media | Photo UI/API down | Mobile sync pauses. External library unaffected (still on Samba) | P3 |
| `actual-budget` | Finance | Budget app down | No cascade | P4 |
| `sure` | Finance | Finance app down | No cascade | P4 |
| `gitea` | Dev / Git | Git push/pull stop | CI stops. Mirror sync stops. Data safe on ZFS | P3 |
| `ai` | AI | Chat UI + API proxy stop | No cascade to other guests | P3 |
| `nixos` | VM | OpenChamber stops | No cascade to LXCs | P3 |

### Recovery Order Cheat Sheet

If `infra` dies:
1. Ensure Proxmox host is up
2. Start `infra` LXC
3. Verify Technitium DNS is resolving
4. Verify Traefik is listening on 80/443
5. Verify Vault unsealed
6. Verify Pocket ID responding
7. Restart downstream guests if they failed health checks due to DNS/SSO unavailability

If `tailscale` dies:
1. Verify `proxmox-tailscale` is up (failover)
2. If both are down, use local network or Proxmox console

If `garage` dies:
1. Immich and AI will accumulate errors but keep running
2. Restart `garage` — no data loss expected (ZFS)
3. Verify S3 connectivity from Immich/AI

## Active Guests

| VMID | Name | OS | Storage | RAM | Cores | IP | Purpose |
|---|---|---|---|---|---|---|---|
| 100 | tailscale | Debian 13 | tank-fast (4GB) | 512MB | 1 | 192.168.1.100 | Primary Tailscale subnet router |
| 101 | proxmox-tailscale | Debian 13 | tank-fast (4GB) | 512MB | 1 | 192.168.1.235 | Secondary Tailscale subnet router |
| 110 | samba | Debian 13 | tank-fast (4GB) | 512MB | 1 | 192.168.1.110 | Samba + shadow_copy2 + sanoid snapshots |
| 111 | opencloud | Debian 13 | tank-fast (8GB) | 1GB | 2 | 192.168.2.111 | OpenCloud v4.0.5 file sync (oCIS fork) |
| 112 | immich | Debian 13 | tank-fast (16GB) | 4GB | 4 | 192.168.2.112 | Immich photo management (Docker) |
| 113 | garage | Debian 13 | tank-fast (4GB) | 256MB | 1 | 192.168.2.113 | Garage S3-compatible storage (Rust) |
| 115 | gitea | Debian 13 | tank-fast (8GB) | 2GB | 2 | 192.168.1.115 | Gitea self-hosted Git forge (Docker) |
| 116 | ai | Debian 13 | tank-fast (10GB) | 2560MB | 1 | 192.168.2.116 | AI inference hub + Open WebUI + custom proxies (Docker) |
| 117 | actual-budget | Debian 13 | tank-fast (8GB) | 512MB | 1 | 192.168.2.117 | Actual Budget personal finance (Docker) |
| 118 | sure | Debian 13 | tank-fast (16GB) | 2GB | 2 | 192.168.2.118 | Sure personal finance management (Docker) |
| 120 | infra | Debian 13 | tank-fast (4GB) | 1GB | 2 | 192.168.1.120 | Technitium DNS + Homepage + Traefik + Vault (Docker) |
| 130 | nixos | NixOS | tank-fast (128GB) | 8GB | 4 | 192.168.2.130 | OpenChamber + NixOS utility VM |

### Service Notes

- **OpenCloud** (v6.0.0): Config generated via `opencloud init`, lives at `/home/opencloud/.opencloud/config/opencloud.yaml`. Admin password printed during init. Do NOT template the config manually — it has dozens of interdependent secrets.
- **Immich**: Runs Docker Compose inside a privileged LXC (required for Docker). External library (RW) on `/data/media` for shared media — scans periodically. Create the library in Immich UI: Admin → External Libraries → path `/usr/src/app/external`.
- **Garage**: Layout must be assigned after first start (`garage -c /etc/garage/garage.toml layout assign ...`). Current: 256 partitions, 1TB capacity, zone dc1.
- **Gitea** (LXC 115): The live imported guest is still on `vmbr0` at `192.168.1.115` with the original `/data/gitea` bind mount. `infrastructure.yml` already stages the deliberate cutover target (`192.168.2.115` on `vmbr1` plus `/data/git-mirror`), so a future targeted OpenTofu apply should be treated as a real migration window rather than routine drift convergence.
- **Samba**: shadow_copy2 VFS module exposes ZFS snapshots as Windows Previous Versions.
- **Technitium DNS** (LXC 120): Authoritative DNS for `.internal` zone. A records auto-managed via HTTP API from `infrastructure.yml`. Upstream forwarders: Cloudflare DoH + Google DoH. The current UI hostname is generated in `generated/service-catalog.md`.
- **Homepage** (LXC 120): Dashboard with service tiles and management bookmarks auto-generated from `infrastructure.yml`. Management bookmarks are declared under `homepage.bookmarks`; the current dashboard URL is generated in `generated/service-catalog.md`.
- **IaC contract**: Service-specific roles and package Compose templates resolve the current host from `inventory_hostname` through shared current-host helper filters, and Homepage bookmarks are restricted to HTTP(S) or proxied services declared in `infrastructure.yml`.
- **Traefik** (LXC 120): Reverse proxy with auto-generated dynamic config from `infrastructure.yml`. Public domain services use Let's Encrypt via Cloudflare DNS-01. Internal services use a private CA wildcard cert. Live validation on 2026-05-16 confirmed `home.1110836.xyz` and `dns.1110836.xyz` return Pocket ID forward-auth challenges, while unknown public names fail closed with `404`.
- **Vault** (LXC 120): HashiCorp Vault runs under Docker on `infra` with KV v2 mounted at `homelab/`. Ansible reads Vault first and falls back to encrypted `ansible/group_vars/all/vault.yml` for bootstrap/DR.
- **Actual Budget + Sure**: Finance apps run as package-backed Docker Compose deployments with Pocket ID native OIDC clients generated by the Pocket ID post-deploy hook.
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
| Gitea | `/mnt/tank-nvme/gitea` | `/data/gitea` | Git web/SSH service data |
| Git Mirror (planned) | `/mnt/tank-nvme/git-mirror` | `/data/git-mirror` | GitHub → Gitea sync state after the vmbr1 cutover |
| Actual Budget | `/mnt/tank-nvme/actual-budget` | `/data/actual-budget` | Budget app data |
| Sure | `/mnt/tank-nvme/sure` | `/data/sure` | Rails storage, PostgreSQL, Redis |
| Vault | `/mnt/tank-nvme/vault` | `/opt/vault/data` | Vault Raft storage |

## Tailscale Network

| Device | Tailscale IP | OS | Status |
|---|---|---|---|
| tailscale (LXC 100) | 100.76.171.122 | Linux | Primary subnet router (192.168.1.0/24) |
| kvm-f982 (NanoKVM) | 100.100.34.47 | Linux | Console/BIOS access |
| k-pang-m9f3x (Mac) | 100.84.73.40 | macOS | Primary workstation |
| kels-book3-pro | 100.86.103.87 | Windows | Laptop (offline) |
| kelvins-s26-ultra | 100.88.150.96 | Android | Phone |
| samsung-sm-s918b | 100.97.49.59 | Android | Phone |

Android handset note:

- `proxmox-tailscale` (LXC 101 at `192.168.1.235`) is staged as the secondary subnet-router container for cutover work and state reconciliation.

- With Tailscale connected, `home.1110836.xyz` and similar names resolve through AdGuard DNS to `192.168.1.120`, then ride the tailnet/subnet-router path back to `infra`.
- Without Tailscale connected, DNS can still resolve but traffic to `192.168.1.120` will not reach the homelab.

## Backup Strategy

| Layer | Method | Source | Destination | Status |
|---|---|---|---|---|
| 1 | ZFS snapshots (sanoid) | tank-nvme | tank-nvme (local) | ✅ Active (sanoid.timer on Proxmox host) |
| 1.5 | zfs send replication | tank-nvme | tank-hdd/replicas | Pending (needs HDDs) |
| 2 | rclone → Backblaze B2 | tank-nvme | B2 bucket (offsite) | Pending |

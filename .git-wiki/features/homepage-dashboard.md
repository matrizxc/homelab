---
title: Homepage Dashboard
type: feature
status: active
updated_at: "2026-04-29"
page_id: feature-homepage-dashboard
source_paths:
  - infrastructure.yml
  - ansible/roles/homepage/tasks/main.yml
  - ansible/roles/homepage/defaults/main.yml
  - ansible/roles/homepage/handlers/main.yml
  - ansible/roles/homepage/meta/main.yml
  - ansible/roles/homepage/templates/services.yaml.j2
  - ansible/roles/homepage/templates/docker.yaml.j2
  - ansible/roles/homepage/templates/bookmarks.yaml.j2
  - ansible/roles/homepage/templates/settings.yaml.j2
  - ansible/roles/homepage/templates/widgets.yaml.j2
  - ansible/roles/homepage/templates/proxmox.yaml.j2
  - ansible/roles/docker-app/templates/apps/homepage/docker-compose.yml.j2
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: concepts/docker-app-route-lock.md
    relation: reads
  - page: features/docker-app-role.md
    relation: discovers
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
  - page: bugs/homepage-openchamber-card-stats.md
    relation: fixed-in
tags: [dashboard, homepage, infra]
quality_score: "0.98"
---

# Homepage Dashboard

Homepage runs as a Docker Compose app on the `infra` host, providing a web dashboard for all homelab services. Configuration is fully generated from `infrastructure.yml` and the route lock — no manual config editing.

## Key Details

**Config files rendered from templates** (`ansible/roles/homepage/tasks/main.yml`):
- `services.yaml` — service tiles from infrastructure.yml services + docker app routes
- `docker.yaml` — Docker socket proxy connection for container discovery
- `bookmarks.yaml` — management bookmarks from `homepage.bookmarks` in infrastructure.yml
- `settings.yaml` — dashboard layout and theme
- `widgets.yaml` — system info widgets
- `proxmox.yaml` — Proxmox API integration for VM/container stats (credentials from vault)

**Proxmox host resolution**: The Proxmox node key and IP in `proxmox.yaml.j2` and `services.yaml.j2` are resolved dynamically via `homelab_proxmox_hostname` and `homelab_proxmox_host` filters — no hardcoded `pve` references. Homepage's Proxmox schema uses `qemu` for VM guests and `lxc` for containers, so `services.yaml.j2` maps internal `guest_type: vm` to `proxmoxType: qemu`.

**Service card names**: Static tiles generated from `infrastructure.yml` prefer `proxy_hostname` when present, so service aliases like OpenChamber render as `openchamber` instead of the backing host name (`nixos`). Non-aliased services keep the host-description naming pattern.

**Compose deployment template** (`ansible/roles/docker-app/templates/apps/homepage/docker-compose.yml.j2`): Runs Homepage at port 3000 with Traefik routing for `home.${PUBLIC_DOMAIN}` and computes `HOMEPAGE_ALLOWED_HOSTS` from route-lock hostnames plus local host aliases.

**Two discovery modes**:
1. **Static tiles**: Non-Docker services with `proto: http/https` get direct service tiles via `services.yaml.j2`, using URLs constructed by `homelab_service_url`
2. **Docker discovery**: Docker Compose apps are discovered via the Docker socket proxy. The `discovery_service` field (or auto-detected) tells Homepage which compose service to monitor. Traefik labels provide the URL.

**Bookmark URL overrides**: `homepage.bookmarks` entries may specify explicit `url` values in `infrastructure.yml` (for example, the Proxmox management bookmark can pin a direct IP URL rather than using a generated hostname).

**Socket proxy**: Homepage connects to the Docker socket proxy on its own host (firewalled to only the Homepage host's IP). This gives it read-only access to container status across Docker hosts.

**Uniqueness constraint**: Exactly one host must run Homepage when any docker_app exists (enforced by the spec validator).

**Version**: Pinned in `group_vars/all/vars.yml` (`homepage_version: "v1.8.0"` as of 2026-04-17).

## Source References

- [homepage/tasks/main.yml](../../ansible/roles/homepage/tasks/main.yml) — role tasks
- [templates/](../../ansible/roles/homepage/templates/) — config templates

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — data source for tiles
- [Docker App Role](../features/docker-app-role.md) — socket proxy for discovery
- [Homepage OpenChamber Card Name and Proxmox Stats](../bugs/homepage-openchamber-card-stats.md) — OpenChamber card/stat regression
- [Technitium DNS](../features/technitium-dns.md) — co-located on infra host
- [Traefik Proxy](../features/traefik-proxy.md) — routes the dashboard hostname

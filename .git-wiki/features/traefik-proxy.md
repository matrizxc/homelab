---
title: Traefik Reverse Proxy
type: feature
status: active
updated_at: "2026-04-21"
page_id: feature-traefik-proxy
source_paths:
  - ansible/roles/traefik/tasks/main.yml
  - ansible/roles/traefik/handlers/main.yml
  - ansible/roles/traefik/meta/main.yml
  - ansible/roles/traefik/templates/traefik.yml.j2
  - ansible/roles/traefik/templates/dynamic.yml.j2
  - ansible/roles/traefik/templates/homelab-routed-guest-route.service.j2
  - ansible/roles/traefik/defaults/main.yml
  - ansible/roles/docker-app/templates/apps/traefik/docker-compose.yml.j2
related:
  - page: concepts/docker-app-route-lock.md
    relation: reads
  - page: features/technitium-dns.md
    relation: cooperates
  - page: features/docker-app-role.md
    relation: receives-labels-from
  - page: concepts/pocket-id-oidc.md
    relation: routes
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [traefik, proxy, infra, tls]
quality_score: "0.87"
---

# Traefik Reverse Proxy

Traefik runs as a Docker Compose app on the `infra` host, serving as the ingress for all HTTP(S) services. It uses a file provider for non-Docker services (generated from infrastructure.yml) and Docker provider for compose apps (discovered via Traefik labels injected by the docker-app override).

## Key Details

**Static config** (`traefik.yml.j2`): Defines entrypoints (web, websecure), ACME certificate resolver (Cloudflare DNS-01 for public TLS), and the file/Docker providers.

**Compose template** (`ansible/roles/docker-app/templates/apps/traefik/docker-compose.yml.j2`): Pins image version, binds 80/443, injects Cloudflare token env var, and mounts static/dynamic config plus ACME storage paths.

**Dynamic config** (`dynamic.yml.j2`): Generated from infrastructure.yml for non-Docker services with `proxy: true`. Each service with `proxy: true` and `proto: http/https` gets a router, service, and loadbalancer entry. Docker app routes come from the route lock — hostnames, ports, and TLS settings are all derived.

**Routed guest networking** (`homelab-routed-guest-route.service.j2`): For hosts on a separate bridge subnet, Traefik configures an IP route via the Proxmox bastion. The bastion IP is resolved dynamically from `infrastructure_config` using `homelab_proxmox_host` — no hardcoded `pve` key.

**TLS modes**:
- `tls: dns` — Cloudflare DNS-01 ACME, used for public domain services (note: Proxmox UI previously used `tls: dns` but was changed to proxy without explicit TLS as of 2026-04-17)
- `tls: internal` — Traefik's default self-signed cert, used for internal HTTPS
- No `tls` — plain HTTP on the web entrypoint
- Docker apps declare TLS directly in compose labels (e.g., Gitea and Pocket ID use `tls: true` on websecure)

**Docker provider**: Compose apps with Traefik labels (injected via `compose.override.homelab.yml.j2`) are auto-discovered. No dynamic config needed for these — the labels carry the router rules, service ports, and TLS settings.

**HTTPS backends**: An insecure `ServersTransport` is configured where needed for services that listen on HTTPS internally but don't have trusted certs.

**ACME storage**: `acme.json` in the Traefik data directory, mode 0600, created on first deploy.

**Handler behavior** (`ansible/roles/traefik/handlers/main.yml`): Config changes trigger `docker compose up -d` in `{{ traefik_base_dir }}`, reconciling container runtime state with updated templates.

**Version**: Pinned in `group_vars/all/vars.yml` (`traefik_version: "v3.5.0"` as of 2026-04-17).

## Source References

- [traefik/tasks/main.yml](../../ansible/roles/traefik/tasks/main.yml) — role tasks
- [traefik.yml.j2](../../ansible/roles/traefik/templates/traefik.yml.j2) — static config template
- [dynamic.yml.j2](../../ansible/roles/traefik/templates/dynamic.yml.j2) — dynamic config template

## See Also

- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — provides route data for dynamic config
- [Technitium DNS](../features/technitium-dns.md) — DNS records point to Traefik
- [Docker App Role](../features/docker-app-role.md) — injects Traefik labels via override
- [Homepage Dashboard](../features/homepage-dashboard.md) — one of the proxied apps behind Traefik

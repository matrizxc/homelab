---
title: Docker App Route Lock
type: concept
status: active
updated_at: "2026-04-21"
page_id: concept-docker-app-route-lock
source_paths:
  - ansible/docker_app_routes.py
  - scripts/update_docker_app_route_lock.py
  - generated/docker-app-route-lock.json
related:
  - page: features/docker-app-role.md
    relation: uses
  - page: concepts/infrastructure-helpers.md
    relation: integrates
  - page: features/technitium-dns.md
    relation: feeds
  - page: features/traefik-proxy.md
    relation: feeds
  - page: bugs/normalization-and-hardening.md
    relation: fixed-in
tags: [routes, traefik, docker, lock]
quality_score: "0.9"
---

# Docker App Route Lock

The route lock is a checked-in JSON artifact (`generated/docker-app-route-lock.json`) that captures the Traefik routes exposed by every Docker Compose app. It bridges the gap between compose-time labels and the consumers that need to know about routes (DNS, Traefik dynamic config, Homepage, generated docs).

## Key Details

**Core module** (`ansible/docker_app_routes.py`):
- `parse_compose_routes()` — extracts Traefik router labels from compose YAML, enforcing Host(...) rules, explicit ports, and no middlewares. Services with `traefik.enable=false` are now skipped entirely.
- `build_lock_entry_from_compose()` — builds a lock entry with identity + routes for one app
- `lock_entry_identity()` — uniquely identifies an app by host/name/source/compose details
- `load_docker_app_route_lock()` — reads and validates the lock JSON (version check). Raises `DockerAppRouteError` if the file does not exist — callers must ensure the file is present before use.
- `docker_app_route_entries()`, `route_alias_records()` — helpers consumed by infrastructure_helpers and doc generator

**Lock generation** (`scripts/update_docker_app_route_lock.py`):
Iterates all hosts with `docker_app` entries, renders each compose source (homelab_template via Jinja, compose_url via fetch, git via clone), parses routes, and writes the lock. Run via `make route-lock`.

**Lock structure** (version 2):
```json
{
  "version": 2,
  "apps": [
    {
      "host": "infra",
      "app": "technitium",
      "source": "homelab_template",
      "compose_template": "apps/technitium/docker-compose.yml.j2",
      "compose_services": ["dns-server"],
      "routes": [
        {
          "compose_service": "dns-server",
          "router": "...",
          "service": "...",
          "service_port": 5380,
          "published_port": 5380,
          "hostnames": ["${INTERNAL_DOMAIN}"],
          "entrypoints": ["web"],
          "tls": false
        }
      ]
    }
  ]
}
```

**Validation**: `make validate` checks the lock is current (`--check` mode) and that every docker_app in `infrastructure.yml` has a matching lock entry with valid discovery_service.

## Source References

- [docker_app_routes.py](../../ansible/docker_app_routes.py) — core route parsing and lock I/O
- [update_docker_app_route_lock.py](../../scripts/update_docker_app_route_lock.py) — lock generator
- [docker-app-route-lock.json](../../generated/docker-app-route-lock.json) — the lock artifact

## See Also

- [Docker App Role](../features/docker-app-role.md) — deploys compose projects that define routes
- [Technitium DNS](../features/technitium-dns.md) — creates DNS records from route hostnames
- [Traefik Proxy](../features/traefik-proxy.md) — generates dynamic config from the lock
- [Infrastructure Helpers](../concepts/infrastructure-helpers.md) — integrates route data for URL/DNS resolution

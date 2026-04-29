---
title: Docker App Role
type: feature
status: active
updated_at: "2026-04-29"
page_id: feature-docker-app-role
source_paths:
  - ansible/roles/docker-app/tasks/main.yml
  - ansible/roles/docker-app/tasks/deploy_app.yml
  - ansible/roles/docker-app/handlers/main.yml
  - ansible/roles/docker-app/meta/main.yml
  - ansible/roles/docker-app/templates/compose.override.homelab.yml.j2
  - ansible/roles/docker-app/templates/docker-socket-proxy/docker-compose.yml.j2
  - ansible/roles/docker-app/templates/docker-socket-proxy/firewall.nft.j2
  - ansible/roles/docker-app/templates/docker-socket-proxy/firewall.service.j2
  - ansible/roles/docker-app/defaults/main.yml
  - ansible/roles/docker/defaults/main.yml
  - ansible/roles/docker/meta/main.yml
  - ansible/roles/docker/tasks/main.yml
related:
  - page: concepts/docker-app-route-lock.md
    relation: uses
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: features/ansible-playbook-orchestration.md
    relation: orchestrated-by
  - page: flows/docker-app-onboarding.md
    relation: step-in
  - page: bugs/routed-subnet-deploy-failures.md
    relation: fixed-in
tags: [docker, compose, deployment, role]
quality_score: "0.98"
---

# Docker App Role

The `docker-app` role is a generic Docker Compose deployment engine. For each host with `docker_app` entries in `infrastructure.yml`, it installs Docker Engine, deploys a read-only socket proxy (firewalled to the Homepage host), and then iterates over each app to clone/render its compose file, write env vars, deploy an override file, and start the project.

## Key Details

**Prerequisites** (`ansible/roles/docker/tasks/main.yml`): The `docker` dependency role installs Docker CE + Compose plugin on Debian. Idempotent via `creates` on GPG key and apt repo file.

**Role dependency wiring** (`ansible/roles/docker-app/meta/main.yml`): The role declares `docker` as a dependency so any docker-app host gets Docker installed before compose reconciliation.

**Socket proxy**: Every Docker host gets a read-only Docker socket proxy (`docker-socket-proxy/docker-compose.yml.j2`) for Homepage discovery. Access is firewalled via nftables so only the Homepage host IP can reach it (`docker-socket-proxy/firewall.nft.j2`).

**Handlers** (`ansible/roles/docker-app/handlers/main.yml`): Intentionally no-op for compose lifecycle because reconciliation happens inline in `deploy_app.yml`; service-specific restart handlers live in each service role.

**Per-app deployment** (`ansible/roles/docker-app/tasks/deploy_app.yml`):
1. Create `/opt/<name>/` directory
2. Resolve compose source:
   - `source: git` — clone repo to `/opt/<name>/src/`, checkout ref
   - `source: compose_url` — download with SHA256 verification
   - `source: homelab_template` — render Jinja2 template from `roles/docker-app/templates/`
3. Write `.env` with `PUBLIC_DOMAIN`, `INTERNAL_DOMAIN`, and app-specific env vars
4. Deploy `compose.override.homelab.yml.j2` — adds Traefik labels from the route lock
5. Ensure volume directories exist (with optional `owner`/`group`/`mode` when declared as dicts)
6. Run `docker compose -f <compose> -f compose.override.homelab.yml up -d`

**Override compose** (`compose.override.homelab.yml.j2`): Injects Traefik labels for each route from the lock entry, sets the compose project name, and maps ports. This is how homelab_template and compose_url apps get Traefik routing without modifying the upstream compose.

**Discovery metadata**: `discovery_service` field (or auto-detected when exactly one routed service) tells Homepage which compose service to monitor.

**Routed subnet routes** (`ansible/roles/docker-app/tasks/main.yml`): main-LAN Docker hosts can need explicit routes to routed guest subnets via the Proxmox host. Guests already inside a routed subnet must not add a route to that same subnet through the Proxmox LAN IP; otherwise Linux rejects the route with `Nexthop has invalid gateway`. The role builds a per-host static-route list and removes stale bad `post-up` lines from `/etc/network/interfaces`.

**Volume ownership**: The `volumes` field accepts both plain strings (backward compatible) and dicts with `path`, `owner`, `group`, and `mode`. This is required when a container runs as a non-root UID and needs writable bind mounts:
```yaml
volumes:
  - /data/simple
  - path: /data/owned
    owner: "1000"
    group: "1000"
    mode: "0750"
```
For unprivileged LXCs, the proxmox-host role sets host-side ownership using the LXC's root UID offset so the mapped user inside the container can write to the mount.

## Source References

- [docker-app/tasks/main.yml](../../ansible/roles/docker-app/tasks/main.yml) — role entrypoint
- [deploy_app.yml](../../ansible/roles/docker-app/tasks/deploy_app.yml) — per-app deploy
- [docker/tasks/main.yml](../../ansible/roles/docker/tasks/main.yml) — Docker Engine install

## See Also

- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — how routes are captured
- [Docker App Onboarding Flow](../flows/docker-app-onboarding.md) — adding a new app
- [Traefik Proxy](../features/traefik-proxy.md) — consumes the override labels
- [Homepage Dashboard](../features/homepage-dashboard.md) — consumes docker discovery from the socket proxy
- [Routed Subnet Deploy Failures](../bugs/routed-subnet-deploy-failures.md) — troubleshooting note for invalid gateway and strict secret issues

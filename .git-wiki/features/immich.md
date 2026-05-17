---
title: Immich Photo Management
type: feature
status: active
updated_at: "2026-05-17"
page_id: feature-immich
source_paths:
  - packages/apps/immich/compose.yml.j2
  - packages/apps/immich/package.yml
  - packages/apps/immich/values.yml
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: features/docker-app-role.md
    relation: deployed-by
  - page: features/proxmox-host.md
    relation: depends-on
tags: [immich, media, docker]
quality_score: "0.85"
---

# Immich Photo Management

Immich (Google Photos replacement) runs as a Docker Compose app on LXC 112 (192.168.2.112), a privileged LXC required for Docker-in-LXC. Deployment is handled entirely by the docker-app role.

## Key Details

**Privileged LXC**: The `immich` host has `privileged: true` in `infrastructure.yml` because Docker requires privileged container support. This is why Docker works inside this LXC without nesting features.

**Compose template** (`packages/apps/immich/compose.yml.j2`): Includes the Immich server, PostgreSQL, and Redis. The `discovery_service: immich-server` tells Homepage which service to monitor. Volumes: `/data/immich/upload` (photos), `/data/immich/postgres` (database).

**Shared media**: `tank-nvme/media` is bind-mounted at `/data/media` in the LXC, then exposed to the Immich container as the external library path (`/usr/src/app/external`). This is where phone-synced photos arrive via Syncthing/S3Drive.

**External library setup** (manual post-deploy):
1. Admin → External Libraries → Create Library
2. Add path: `/usr/src/app/external`
3. Scan New Library Files

**RAM budget**: 4GB allocated — covers Docker + PostgreSQL + ML face detection.

**Version**: Pinned in `group_vars/all/vars.yml` (`immich_version: "v2.7.5"` as of 2026-04-17).

## Source References

- [compose.yml.j2](/packages/apps/immich/compose.yml.j2) — compose template
- [package.yml](/packages/apps/immich/package.yml) — package metadata

## See Also

- [Docker App Role](../features/docker-app-role.md) — handles compose deployment
- [Proxmox Host](../features/proxmox-host.md) — shared media ACLs
- [OpenCloud](../features/opencloud.md) — shares media directory (read-only)

---
title: OpenCloud File Sync
type: feature
status: active
updated_at: "2026-04-19"
page_id: feature-opencloud
source_paths:
  - infrastructure.yml
  - ansible/roles/opencloud/tasks/main.yml
  - ansible/roles/opencloud/templates/csp.yaml.j2
  - ansible/roles/opencloud/templates/banned-password-list.txt.j2
  - ansible/roles/opencloud/defaults/main.yml
  - ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2
  - ansible/group_vars/all/vars.yml
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: features/docker-app-role.md
    relation: deployed-by
  - page: features/proxmox-host.md
    relation: depends-on
  - page: concepts/pocket-id-oidc.md
    relation: authenticates-via
tags: [opencloud, ocis, nas, files, oidc]
quality_score: "0.86"
---

# OpenCloud File Sync

OpenCloud (oCIS fork) v4.0.5 runs as a Docker Compose app on LXC 111 (192.168.2.111). The `opencloud` role prepares persistent directories and seed config on mounted storage before the docker-app role deploys the compose stack. Users can authenticate via Pocket ID OIDC with auto-provisioning.

## Key Details

**Pre-Docker role** (`ansible/roles/opencloud/tasks/main.yml`): Runs before the docker-app role in the pre-Docker phase. Resolves storage paths from `infrastructure_config` via `homelab_host_mount_path`, then creates and chowns:
- `/data/opencloud/config` — CSP and banned-password config
- `/data/opencloud/data` — user data
- `/data/opencloud/apps` — app storage

**Seed configuration**:
- `csp.yaml.j2` — Content Security Policy configuration
- `banned-password-list.txt.j2` — Disallowed password list for the admin setup

**Docker Compose**: The compose template (`apps/opencloud/docker-compose.yml.j2`) implements the external-proxy pattern from the official OpenCloud compose docs. Persistent paths live under `/data/opencloud/{config,data,apps}`, backed by the host mount from `infrastructure.yml`.

**OIDC / Pocket ID integration**: The compose template configures OpenCloud to use Pocket ID as its identity provider. Key env vars in the compose template:
- `OCIS_OIDC_ISSUER` / `PROXY_OIDC_ISSUER` — set to `https://auth.${PUBLIC_DOMAIN}`
- `PROXY_AUTOPROVISION_ACCOUNTS=true` — auto-creates OpenCloud accounts from OIDC claims
- `PROXY_AUTOPROVISION_CLAIM_USERNAME=preferred_username` — maps OIDC claim to username
- `WEB_OIDC_CLIENT_ID={{ opencloud_oidc_client_id }}` — from vault (defaults to `REPLACE_AFTER_OIDC_CLIENT_SETUP`)
- `PROXY_OIDC_REWRITE_WELLKNOWN=true` — adjusts well-known URLs for reverse proxy

**Routed URL**: `https://opencloud.<public-domain>` generated through the route-lock path, consumed by Homepage, Traefik, DNS, and generated docs.

**Admin password**: Set via `vault_opencloud_admin_password` (with fallback to legacy `vault_opencloud_jwt_secret` during migration).

**Shared media**: `tank-nvme/media` is mounted read-only. Warning: do NOT rename/move files in OpenCloud that Immich has indexed — Immich tracks by path and metadata is lost on rename.

**Version**: Pinned in `group_vars/all/vars.yml` (`opencloud_version: "4.0.5"` as of 2026-04-17).

## Source References

- [opencloud/tasks/main.yml](../../ansible/roles/opencloud/tasks/main.yml) — pre-Docker role
- [docker-compose.yml.j2](../../ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2) — compose template with OIDC config

## See Also

- [Docker App Role](../features/docker-app-role.md) — handles compose deployment
- [Single Source of Truth](../concepts/single-source-of-truth.md) — mount/metadata source
- [Immich](../features/immich.md) — shares media directory
- [Pocket ID / OIDC](../concepts/pocket-id-oidc.md) — SSO authentication provider

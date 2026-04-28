---
title: Gitea Git Forge
type: feature
status: active
updated_at: "2026-04-19"
page_id: feature-gitea
source_paths:
  - infrastructure.yml
  - ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2
  - ansible/group_vars/all/vars.yml
related:
  - page: features/docker-app-role.md
    relation: deployed-by
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: concepts/pocket-id-oidc.md
    relation: integrates
tags: [gitea, git, docker]
quality_score: "0.82"
---

# Gitea Git Forge

Gitea runs as a Docker Compose app on LXC 115 (192.168.2.115), providing a self-hosted Git forge with PostgreSQL backend and Pocket ID OIDC authentication.

## Key Details

**Compose stack** (`apps/gitea/docker-compose.yml.j2`):
- `db` — PostgreSQL 16 Alpine, credentials from vault (`vault_gitea_db_password`)
- `gitea` — Gitea rootless image, depends on `db`, publishes ports 3000 (web UI) and 2222 (Git SSH)
- `gitea-init` — init container that runs once after Gitea starts to configure Pocket ID OIDC auth source

**Database**: Migrated from SQLite to PostgreSQL. The `gitea` service connects to `db:5432` with vault-sourced credentials. Data stored at `/data/gitea/postgres`.

**OIDC integration**: The `gitea-init` sidecar container (restart: "no") waits for Gitea's API to respond, then runs `gitea admin auth add-oauth` (or `update-oauth` if already exists) to register Pocket ID as an OpenID Connect provider. Uses `vault_gitea_oidc_client_id` and `vault_gitea_oidc_client_secret` from vault. Discovery URL: `https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration`.

**Traefik routing**: Host rule `git.${PUBLIC_DOMAIN}` on websecure entrypoint with TLS. Load balancer port 3000.

**Volumes**: `/data/gitea/data`, `/data/gitea/config`, `/data/gitea/postgres` — all from the `gitea` host's mount in `infrastructure.yml`.

**Version**: Pinned in `group_vars/all/vars.yml` (`gitea_version: "1.26.0-rootless"` as of 2026-04-21).

**Operational state (2026-04-19)**: Git SSH is intentionally exposed on container/host port 2222 to support domain-based repository access once DNS and SSH routing align.

## Source References

- [docker-compose.yml.j2](../../ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2) — compose template
- [vars.yml](../../ansible/group_vars/all/vars.yml) — version and credential mappings

## See Also

- [Docker App Role](../features/docker-app-role.md) — handles compose deployment
- [Pocket ID / OIDC](../concepts/pocket-id-oidc.md) — the SSO provider Gitea authenticates against
- [OpenCloud](../features/opencloud.md) — also integrates with Pocket ID
- [Gitea + Repo Operational State (2026-04-19)](../notes/gitea-repo-operational-state-2026-04-19.md) — runbook note for SSO/SSH state

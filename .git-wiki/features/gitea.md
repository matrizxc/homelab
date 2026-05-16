---
title: Gitea Git Forge
type: feature
status: active
updated_at: "2026-05-16"
page_id: feature-gitea
source_paths:
  - infrastructure.yml
  - packages/gitea/compose.yml.j2
  - packages/gitea/package.yml
  - packages/gitea/post-deploy.yml
  - ansible/group_vars/all/vars.yml
related:
  - page: features/docker-app-role.md
    relation: deployed-by
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: concepts/pocket-id-oidc.md
    relation: integrates
  - page: bugs/gitea-pocket-id-invalid-client-secret.md
    relation: affected-by
tags: [gitea, git, docker]
quality_score: "0.82"
---

# Gitea Git Forge

Gitea runs as a Docker Compose app on LXC 115. The live imported guest is still on `192.168.1.115` / `vmbr0`, while `infrastructure.yml` now stages the target cutover to `192.168.2.115` / `vmbr1` with an added `gitea-mirror` mount.

## Key Details

**Compose stack** (`packages/gitea/compose.yml.j2`):
- `db` — PostgreSQL 16 Alpine, credentials from vault (`vault_gitea_db_password`)
- `gitea` — Gitea rootless image, depends on `db`, publishes ports 3000 (web UI) and 2222 (Git SSH)
- `gitea-init` — init container that runs once after Gitea starts to configure Pocket ID OIDC auth source

**Database**: Migrated from SQLite to PostgreSQL. The `gitea` service connects to `db:5432` with vault-sourced credentials. Data stored at `/data/gitea/postgres`.

**OIDC integration**: `packages/gitea/post-deploy.yml` waits for Gitea's API, then runs `gitea admin auth add-oauth` or `gitea admin auth update-oauth` to register Pocket ID as an OpenID Connect provider. It uses generated Pocket ID client credentials exposed by `ansible/roles/docker-app/tasks/deploy_package.yml`. Discovery URL: `https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration`.

**OAuth source reload**: Gitea can keep OAuth source data cached in memory after `update-oauth`. The post-deploy hook restarts `gitea` when the OAuth source task reports changed so client-secret updates actually take effect.

**Traefik routing**: Host rule `git.${PUBLIC_DOMAIN}` on websecure entrypoint with TLS. Load balancer port 3000.

**Volumes**: the live guest currently serves `/data/gitea/data`, `/data/gitea/config`, and `/data/gitea/postgres` from the existing `/data/gitea` bind mount. The staged target cutover also adds `/data/gitea-mirror` from `/mnt/tank-nvme/gitea-mirror` for the `gitea-mirror` package.

**Version**: Pinned in `group_vars/all/vars.yml` (`gitea_version: "1.26.0-rootless"` as of 2026-04-21).

**Operational state (2026-04-19)**: Git SSH is intentionally exposed on container/host port 2222 to support domain-based repository access once DNS and SSH routing align.

**Migration state (2026-05-16)**: OpenTofu imports confirm the remaining `gitea` plan is a real replacement, not import noise. Operators should treat the `vmbr1` move as a maintenance-window cutover instead of a routine `tofu apply`.

## Source References

- [docker-compose.yml.j2](/packages/gitea/compose.yml.j2) — compose template
- [post-deploy.yml](/packages/gitea/post-deploy.yml) — Pocket ID OAuth source reconciliation and restart
- [vars.yml](/ansible/group_vars/all/vars.yml) — version and credential mappings

## See Also

- [Docker App Role](../features/docker-app-role.md) — handles compose deployment
- [Pocket ID / OIDC](../concepts/pocket-id-oidc.md) — the SSO provider Gitea authenticates against
- [OpenCloud](../features/opencloud.md) — also integrates with Pocket ID
- [Gitea + Repo Operational State (2026-04-19)](../notes/gitea-repo-operational-state-2026-04-19.md) — runbook note for SSO/SSH state
- [Gitea Pocket ID Invalid Client Secret](../bugs/gitea-pocket-id-invalid-client-secret.md) — incident details and remediation

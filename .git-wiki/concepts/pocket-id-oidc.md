---
title: Pocket ID SSO / OIDC
type: concept
status: active
updated_at: "2026-04-19"
page_id: concept-pocket-id-oidc
source_paths:
  - ansible/roles/docker-app/templates/apps/pocket-id/docker-compose.yml.j2
  - ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2
  - ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2
  - ansible/group_vars/all/vars.yml
  - ansible/group_vars/all/vault.yml
related:
  - page: features/gitea.md
    relation: authenticates-via
  - page: features/opencloud.md
    relation: authenticates-via
  - page: features/traefik-proxy.md
    relation: routes-through
tags: [oidc, sso, pocket-id, auth]
---

# Pocket ID SSO / OIDC

Pocket ID is a lightweight OIDC provider running on the `infra` host, serving as the single sign-on backend for Gitea and OpenCloud. Both apps auto-provision accounts from OIDC claims.

## Key Details

**Pocket ID** (`apps/pocket-id/docker-compose.yml.j2`):
- Routes at `auth.${PUBLIC_DOMAIN}` via Traefik on websecure entrypoint with TLS
- Load balancer port 1411
- Encrypted with `vault_pocket_id_encryption_key`
- Healthcheck via `/app/pocket-id healthcheck`
- Data at `/opt/pocket-id/data`

**Integration pattern — Gitea**:
The `gitea-init` sidecar container registers Pocket ID as an OAuth2 auth source via `gitea admin auth add-oauth --provider openidConnect`. It uses the auto-discovery URL at `https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration` and requests `openid profile email` scopes. On subsequent runs, it updates the existing auth source instead of creating a duplicate.

Operational note (as of 2026-04-19): the Pocket ID client secret and `vault_gitea_oidc_client_secret` must remain synchronized; a mismatch causes token exchange failures with `invalid client secret` during `/api/oidc/token`.

**Integration pattern — OpenCloud**:
Environment variables configure OIDC at the proxy level:
- `OCIS_OIDC_ISSUER=https://auth.${PUBLIC_DOMAIN}`
- `PROXY_OIDC_REWRITE_WELLKNOWN=true`
- `PROXY_AUTOPROVISION_ACCOUNTS=true` — auto-creates OpenCloud accounts from OIDC claims
- `WEB_OIDC_CLIENT_ID={{ opencloud_oidc_client_id }}`
- `WEB_OIDC_METADATA_URL=https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration`

**Credentials in vault**:
- `vault_pocket_id_encryption_key`
- `vault_gitea_oidc_client_id` / `vault_gitea_oidc_client_secret`
- `vault_opencloud_oidc_client_id` (defaults to `REPLACE_AFTER_OIDC_CLIENT_SETUP`)

`ansible/group_vars/all/vault.yml` is Ansible-vault encrypted in git; this page documents variable names and integration points only, not raw secret values.

**Version**: Pinned in `group_vars/all/vars.yml` (`pocket_id_version: "v2.5.0"` as of 2026-04-17).

## Source References

- [pocket-id compose](../../ansible/roles/docker-app/templates/apps/pocket-id/docker-compose.yml.j2)
- [gitea compose](../../ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2) — init container for OIDC setup
- [opencloud compose](../../ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2) — OIDC env vars
- [vars.yml](../../ansible/group_vars/all/vars.yml) — credential mappings

## See Also

- [Gitea](../features/gitea.md) — OIDC consumer with init-container setup
- [OpenCloud](../features/opencloud.md) — OIDC consumer with auto-provisioning
- [Traefik Proxy](../features/traefik-proxy.md) — routes `auth.${PUBLIC_DOMAIN}` with TLS
- [Gitea + Repo Operational State (2026-04-19)](../notes/gitea-repo-operational-state-2026-04-19.md) — recent client-secret sync and git SSH notes

---
title: Pocket ID SSO / OIDC
type: concept
status: active
updated_at: "2026-04-29"
page_id: concept-pocket-id-oidc
source_paths:
  - packages/pocket-id/compose.yml.j2
  - packages/pocket-id/files/setup-pocket-id-clients.py
  - packages/pocket-id/files/setup-pocket-id-clients.json.j2
  - packages/gitea/compose.yml.j2
  - packages/gitea/post-deploy.yml
  - packages/opencloud/compose.yml.j2
  - packages/immich/compose.yml.j2
  - ansible/roles/docker-app/tasks/main.yml
  - ansible/group_vars/all/vars.yml
  - ansible/group_vars/all/vault_paths.yml
related:
  - page: features/gitea.md
    relation: authenticates-via
  - page: features/opencloud.md
    relation: authenticates-via
  - page: features/traefik-proxy.md
    relation: routes-through
  - page: bugs/gitea-pocket-id-invalid-client-secret.md
    relation: clarified-by
tags: [oidc, sso, pocket-id, auth]
quality_score: "0.73"
---

# Pocket ID SSO / OIDC

Pocket ID is a lightweight OIDC provider running on the `infra` host, serving as the single sign-on backend for OpenCloud, Gitea, Proxmox, and Immich. All apps auto-provision accounts from OIDC claims.

## Key Details

**Pocket ID** (`packages/pocket-id/compose.yml.j2`):
- Routes at `auth.${PUBLIC_DOMAIN}` via Traefik on websecure entrypoint with TLS
- Load balancer port 1411
- Encrypted with `vault_pocket_id_encryption_key`
- Healthcheck via `/app/pocket-id healthcheck`
- Data at `/data/pocket-id` (ZFS mount, survives LXC recreation)

**OIDC Clients**:

| Service | Client ID | Launch URL | Public? | PKCE? |
|---------|-----------|------------|---------|-------|
| OpenCloud | `e881cd2b-f2f9-4595-83e7-c7bcb3b28c56` | `https://opencloud.1110836.xyz` | Yes | Yes |
| Gitea | `ad022846-a0fb-4b65-a891-ce2cd101aa1d` | `https://git.1110836.xyz` | No | No |
| Proxmox VE | `38060de1-be9d-43c8-9e5f-86a8efbebab4` | `https://pve.1110836.xyz` | No | No |
| Immich | `98901e95-95f3-473c-bf0b-52d7ad320832` | `https://immich.1110836.xyz` | No | Yes |

Client metadata is rendered from `packages/*/package.yml` into `setup-pocket-id-clients.json` and applied via `setup-pocket-id-clients.py` (both live on the infra host under `/opt/pocket-id/scripts/`). The script updates existing clients without sending credential reset payloads. If generated state is missing a private client's secret, it restores from Vault; if neither generated state nor Vault has a secret for an existing private client, it refuses to rotate the provider secret automatically.

**Integration pattern — Gitea**:
The package post-deploy hook registers Pocket ID as an OAuth2 auth source via `gitea admin auth add-oauth --provider openidConnect` or updates the existing source with `update-oauth`. It uses the auto-discovery URL at `https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration` and requests `openid profile email` scopes.

**SSH Access**: Gitea's SSH server runs on port 2222. The `docker-app` role adds an iptables DNAT+MASQUERADE rule on the infra host (`192.168.1.120:2222 -> 192.168.1.115:2222` today; `192.168.2.115:2222` after the planned `vmbr1` cutover) so `git clone ssh://git@git.1110836.xyz:2222/...` works from remote machines. Rules are persisted with `iptables-persistent`.

Operational note (as of 2026-04-29): the Pocket ID provider secret, generated state, Vault, and the app's local OIDC config must remain synchronized. For Gitea, the running `gitea` process must also restart after `update-oauth`; otherwise it can continue using a stale in-memory OAuth source and keep failing `/api/oidc/token` with `invalid client secret`.

**Integration pattern — OpenCloud**:
Environment variables configure OIDC at the proxy level:
- `OCIS_OIDC_ISSUER=https://auth.${PUBLIC_DOMAIN}`
- `PROXY_OIDC_REWRITE_WELLKNOWN=true`
- `PROXY_AUTOPROVISION_ACCOUNTS=true` — auto-creates OpenCloud accounts from OIDC claims
- `WEB_OIDC_CLIENT_ID={{ opencloud_oidc_client_id }}`
- `WEB_OIDC_METADATA_URL=https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration`

**Integration pattern — Proxmox VE**:
The `proxmox-host` role manages the `pocket-id` realm via `pveum realm add pocket-id --type openid`. The Proxmox host must resolve `auth.${PUBLIC_DOMAIN}` via Technitium DNS. See `proxmox-host` role for details.

**Integration pattern — Immich**:
OIDC is configured via a mounted JSON config file (`immich-config.json`) referenced by the `IMMICH_CONFIG_FILE` env var. The config file sets `oauth.enabled=true`, `issuerUrl`, `clientId`, `clientSecret`, `autoRegister`, `buttonText`, and `scope`. It is rendered from `packages/immich/immich-config.json.j2` and mounted read-only into the `immich-server` container.

**Credentials in vault**:
- `vault_pocket_id_encryption_key`
- `vault_gitea_oidc_client_id` / `vault_gitea_oidc_client_secret`
- `vault_opencloud_oidc_client_id` / `vault_opencloud_oidc_client_secret`
- `vault_proxmox_oidc_client_id` / `vault_proxmox_oidc_client_secret`
- `vault_immich_oidc_client_id` / `vault_immich_oidc_client_secret`

`ansible/group_vars/all/vault.yml` is Ansible-vault encrypted in git; this page documents variable names and integration points only, not raw secret values.

**Version**: Pinned in `group_vars/all/vars.yml` (`pocket_id_version: "v2.5.0"` as of 2026-04-17).

## Source References

- [pocket-id compose](/packages/pocket-id/compose.yml.j2)
- [gitea compose](/packages/gitea/compose.yml.j2) — Gitea service and init container
- [gitea post-deploy](/packages/gitea/post-deploy.yml) — OIDC source update and restart
- [opencloud compose](/packages/opencloud/compose.yml.j2) — OIDC env vars
- [immich compose](/packages/immich/compose.yml.j2) — pending OIDC setup
- [setup-pocket-id-clients.py](/packages/pocket-id/files/setup-pocket-id-clients.py) — idempotent client provisioning script
- [setup-pocket-id-clients.json](/packages/pocket-id/files/setup-pocket-id-clients.json.j2) — client metadata including launch URLs
- [vars.yml](/ansible/group_vars/all/vars.yml) — credential mappings

## See Also

- [Gitea](../features/gitea.md) — OIDC consumer with init-container setup
- [OpenCloud](../features/opencloud.md) — OIDC consumer with auto-provisioning
- [Proxmox Host](../features/proxmox-host.md) — OIDC realm management
- [Traefik Proxy](../features/traefik-proxy.md) — routes `auth.${PUBLIC_DOMAIN}` with TLS
- [Gitea + Repo Operational State (2026-04-19)](../notes/gitea-repo-operational-state-2026-04-19.md) — recent client-secret sync and git SSH notes
- [Gitea Pocket ID Invalid Client Secret](../bugs/gitea-pocket-id-invalid-client-secret.md) — incident remediation and validation procedure

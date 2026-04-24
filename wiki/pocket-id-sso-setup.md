# Homelab SSO with Pocket ID

## Overview

Pocket ID is the central OIDC provider for all homelab services. It provides passkey-only authentication (no passwords) and runs as a lightweight single container (~100MB RAM).

- **URL**: `https://auth.1110836.xyz`
- **Host**: infra (192.168.1.120)
- **Image**: `ghcr.io/pocket-id/pocket-id:v2`
- **Database**: SQLite at `/data/pocket-id/pocket-id.db` (persisted on ZFS mount)
- **Compose template**: `packages/pocket-id/compose.yml.j2`
- **Client setup script**: `/opt/pocket-id/scripts/setup-pocket-id-clients.py`
- **Client config**: `/opt/pocket-id/scripts/setup-pocket-id-clients.json`

## Architecture

```
User → Service (e.g. opencloud.1110836.xyz)
         ↓ redirect
      Pocket ID (auth.1110836.xyz) → Passkey prompt
         ↓ callback with auth code
      Service validates token → Login complete
```

Traefik routes `auth.1110836.xyz` to Pocket ID on port 1411. The route is defined in the route lock system and rendered into `dynamic.yml` via the Traefik role.

## OIDC Clients

| Service | Client ID | Callback URL | Launch URL | Public? | PKCE? |
|---------|-----------|--------------|------------|---------|-------|
| OpenCloud | `e881cd2b-f2f9-4595-83e7-c7bcb3b28c56` | `https://opencloud.1110836.xyz/oidc-callback.html` | `https://opencloud.1110836.xyz` | Yes | Yes |
| Immich | `98901e95-95f3-473c-bf0b-52d7ad320832` | `https://immich.1110836.xyz/auth/login` | `https://immich.1110836.xyz` | No | Yes |
| Gitea | `ad022846-a0fb-4b65-a891-ce2cd101aa1d` | `https://git.1110836.xyz/user/oauth2/pocket-id/callback` | `https://git.1110836.xyz` | No | No |
| Proxmox VE | `vault_proxmox_oidc_client_id` | `https://pve.1110836.xyz` | `https://pve.1110836.xyz` | No | No |
| OAuth2 Proxy | `vault_oauth2_proxy_client_id` | `https://oauth.1110836.xyz/oauth2/callback` | `https://oauth.1110836.xyz` | No | No |

### Re-creating clients (e.g. after LXC rebuild)

Client metadata is stored in `/opt/pocket-id/scripts/setup-pocket-id-clients.json` and applied via the companion Python script:

```bash
ssh root@192.168.1.120 'python3 /opt/pocket-id/scripts/setup-pocket-id-clients.py'
```

This is idempotent — it updates existing clients in place and preserves existing secret hashes. If a client is missing, the script generates a new secret and prints it so you can add it to the Ansible vault.

## Service Configuration

### OpenCloud

Compose template: `packages/opencloud/compose.yml.j2`

Key env vars:
```yaml
- IDP_DOMAIN=auth.${PUBLIC_DOMAIN}
- OCIS_OIDC_ISSUER=https://auth.${PUBLIC_DOMAIN}
- PROXY_OIDC_ISSUER=https://auth.${PUBLIC_DOMAIN}
- PROXY_OIDC_REWRITE_WELLKNOWN=true
- PROXY_AUTOPROVISION_ACCOUNTS=true
- WEB_OIDC_CLIENT_ID={{ opencloud_oidc_client_id }}
```

**Gotcha**: OpenCloud uses `/oidc-callback.html` as its redirect URI (hardcoded in the web frontend), NOT `/signin-oidc`. The callback URL in Pocket ID must match exactly.

**CSP Fix**: OpenCloud's Content-Security-Policy defaults to `keycloak.opencloud.test` for the IDP domain. Setting `IDP_DOMAIN=auth.${PUBLIC_DOMAIN}` overrides this to allow connections to Pocket ID.

### Immich

Compose template: `packages/immich/compose.yml.j2`

OIDC is configured via a mounted JSON config file (`immich-config.json`) referenced by `IMMICH_CONFIG_FILE` env var:

```json
{
  "oauth": {
    "enabled": true,
    "issuerUrl": "https://auth.1110836.xyz",
    "clientId": "98901e95-95f3-473c-bf0b-52d7ad320832",
    "autoRegister": true,
    "buttonText": "Login with Pocket ID",
    "scope": "openid email profile",
    "signingAlgorithm": "RS256"
  }
}
```

The config file is rendered from `packages/immich/immich-config.json.j2` by the package pre-deploy hook and mounted read-only into the container.

### Gitea

Compose template: `packages/gitea/compose.yml.j2`

Key env vars:
```yaml
- GITEA__oauth2__ENABLED=true
- GITEA__oauth2__DEFAULT_PROVIDER=pocket-id
- GITEA__oauth2__PROVIDERS=[{"name":"pocket-id","provider":"openidConnect","clientId":"{{ gitea_oidc_client_id }}","clientSecret":"{{ gitea_oidc_client_secret }}","autoDiscoverUrl":"https://auth.${PUBLIC_DOMAIN}/.well-known/openid-configuration"}]
```

Gitea also needs a `custom/conf/app.ini` with the OAuth2 provider config. The env vars above handle this automatically.

**SSH Access**: Gitea's SSH server runs on port 2222 in the container, exposed on the Gitea host (`192.168.2.115:2222`). The infra host (`192.168.1.120`) forwards port 2222 to the Gitea backend so `git clone ssh://git@git.1110836.xyz:2222/...` works from remote machines. This is managed by the `docker-app` role via iptables DNAT + MASQUERADE and persisted with `iptables-persistent`.

### Proxmox VE

See [proxmox-sso-pocket-id.md](proxmox-sso-pocket-id.md) for detailed setup. Key points:
- Callback URL is just the base URL (`https://pve.1110836.xyz`), no path
- PVE must resolve `auth.1110836.xyz` via Technitium DNS (192.168.1.120)
- Set PVE hostname to FQDN: `hostnamectl set-hostname pve.1110836.xyz`
- The `proxmox-host` role manages `pocket-id` realm settings when
  `vault_proxmox_oidc_client_id` and `vault_proxmox_oidc_client_secret` are set

## Vault Variables

All OIDC secrets are stored in `ansible/group_vars/all/vault.yml`:

```yaml
vault_opencloud_oidc_client_id: "e881cd2b-f2f9-4595-83e7-c7bcb3b28c56"
vault_immich_oidc_client_id: "98901e95-95f3-473c-bf0b-52d7ad320832"
vault_immich_oidc_client_secret: "<encrypted>"
vault_gitea_oidc_client_id: "ad022846-a0fb-4b65-a891-ce2cd101aa1d"
vault_gitea_oidc_client_secret: "<encrypted>"
vault_proxmox_oidc_client_id: "<oidc-client-id>"
vault_proxmox_oidc_client_secret: "<encrypted>"
vault_oauth2_proxy_client_id: "<oidc-client-id>"
vault_oauth2_proxy_client_secret: "<encrypted>"
vault_oauth2_proxy_cookie_secret: "<base64-secret>"
```

Mapped in `ansible/group_vars/all/vars.yml`:
```yaml
opencloud_oidc_client_id: "{{ vault_opencloud_oidc_client_id }}"
immich_oidc_client_id: "{{ vault_immich_oidc_client_id }}"
immich_oidc_client_secret: "{{ vault_immich_oidc_client_secret }}"
gitea_oidc_client_id: "{{ vault_gitea_oidc_client_id }}"
gitea_oidc_client_secret: "{{ vault_gitea_oidc_client_secret }}"
proxmox_oidc_client_id: "{{ vault_proxmox_oidc_client_id | default('') }}"
proxmox_oidc_client_secret: "{{ vault_proxmox_oidc_client_secret | default('') }}"
oauth2_proxy_client_id: "{{ vault_oauth2_proxy_client_id | default('') }}"
oauth2_proxy_client_secret: "{{ vault_oauth2_proxy_client_secret | default('') }}"
oauth2_proxy_cookie_secret: "{{ vault_oauth2_proxy_cookie_secret | default('') }}"
```

## Troubleshooting

### "Invalid callback URL"

The callback URL in Pocket ID must exactly match what the service sends. Check Pocket ID logs:

```bash
ssh root@192.168.1.120 'docker logs pocket-id 2>&1 | grep -i "redirect_uri" | tail -5'
```

Look for the `redirect_uri=` parameter in the query string — that's what the service is actually requesting.

### "record not found" in Pocket ID logs

The OIDC client doesn't exist in the database. Verify:

```bash
ssh root@192.168.1.120 "sqlite3 /data/pocket-id/pocket-id.db \"SELECT id, name, callback_urls, launch_url FROM oidc_clients;\""
```

If clients are missing, run the setup script to recreate them:

```bash
ssh root@192.168.1.120 'python3 /opt/pocket-id/scripts/setup-pocket-id-clients.py'
```

### CSP errors (blocked connections to auth domain)

Services like OpenCloud have Content-Security-Policy headers that restrict which domains they can connect to. Set the IDP domain env var to override:

```yaml
- IDP_DOMAIN=auth.${PUBLIC_DOMAIN}
```

### Pocket ID admin access

Generate a one-time access token:

```bash
ssh root@192.168.1.120 'docker exec pocket-id /app/pocket-id one-time-access-token kelvin'
```

Open the returned URL in a browser to log in.

## Adding a New Service

1. Create OIDC client in Pocket ID admin UI (`https://auth.1110836.xyz/settings/admin/oidc-clients`)
2. Note the Client ID and Client Secret
3. Add vault variables to `ansible/group_vars/all/vault.yml`
4. Add var mappings to `ansible/group_vars/all/vars.yml`
5. Update the service's compose template with OIDC env vars
6. Deploy: `cd ansible && ansible-playbook -i inventory.yml site.yml --tags docker-app --limit <host>`
7. Test the login flow

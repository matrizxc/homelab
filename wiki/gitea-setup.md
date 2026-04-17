# Gitea Setup

## Overview

Gitea is the self-hosted Git forge for the homelab. It provides Git repository hosting, issue tracking, CI/CD integration, and package management.

- **URL**: `https://git.1110836.xyz`
- **Host**: gitea (192.168.1.115, VMID 115)
- **Image**: `gitea/gitea:1.25.5-rootless`
- **Database**: PostgreSQL 16 (Alpine) — `gitea-db` container
- **Compose file**: `/data/gitea/docker-compose.yml` on host
- **Compose template**: `ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2`

## Architecture

```
User → Traefik (git.1110836.xyz)
         ↓
      Gitea container (port 3000, HTTP)
         ↓
      PostgreSQL container (db:5432)
```

Traefik terminates TLS and forwards to Gitea on plain HTTP port 3000. Gitea's `ROOT_URL` is set to `https://git.1110836.xyz/` so clone links and notifications use HTTPS.

## Database

PostgreSQL 16 Alpine runs as a sidecar container (`gitea-db`) on the same Docker network. Configuration:

| Setting | Value |
|---------|-------|
| DB Type | `postgres` |
| Host | `db:5432` |
| User | `gitea` |
| Password | `vault_gitea_db_password` (in vault) |
| Database | `gitea` |
| SSL Mode | `disable` |

Data is persisted at `/data/gitea/postgres` on the host.

## Volumes

| Host Path | Container Path | Purpose |
|-----------|---------------|---------|
| `/data/gitea/data` | `/var/lib/gitea` | Repositories, LFS, avatars |
| `/data/gitea/config` | `/etc/gitea` | `app.ini` configuration |
| `/data/gitea/postgres` | `/var/lib/postgresql/data` | PostgreSQL data |

## Secrets

All secrets are in `ansible/group_vars/all/vault.yml`:

| Variable | Purpose |
|----------|---------|
| `vault_gitea_db_password` | PostgreSQL password for Gitea |
| `vault_gitea_oidc_client_id` | Pocket ID OIDC client ID |
| `vault_gitea_oidc_client_secret` | Pocket ID OIDC client secret |

Mapped to role variables in `ansible/group_vars/all/vars.yml`:
```yaml
gitea_db_password: "{{ vault_gitea_db_password }}"
gitea_oidc_client_id: "{{ vault_gitea_oidc_client_id }}"
gitea_oidc_client_secret: "{{ vault_gitea_oidc_client_secret }}"
```

## OIDC / SSO Integration

Gitea is configured with Pocket ID as an OAuth2 provider. See [pocket-id-sso-setup.md](pocket-id-sso-setup.md) for the full OIDC client table.

- **Client ID**: `ad022846-a0fb-4b65-a891-ce2cd101aa1d`
- **Callback URL**: `https://git.1110836.xyz/user/oauth2/pocket-id/callback`

## Deployment

### Via Ansible (preferred)

```bash
cd ~/Documents/ai/homelab/ansible
ansible-playbook site.yml --tags gitea --vault-password-file .vault_password
```

### Manual (emergency)

```bash
scp /path/to/docker-compose.yml root@192.168.1.115:/data/gitea/
ssh root@192.168.1.115 "cd /data/gitea && docker compose up -d"
```

## Initial Setup Notes

- The Gitea web installer runs on first access at `https://git.1110836.xyz/`
- Database settings are pre-filled via environment variables (`GITEA__database__*`)
- The first registered user becomes administrator
- SSH server listens on port **2222** (avoids conflict with host SSH on port 22)

## Troubleshooting

### "dial tcp: lookup db: no such host"

The `gitea-db` container isn't running or isn't on the same Docker network. Check:

```bash
ssh root@192.168.1.115 "docker ps | grep gitea"
```

Both `gitea` and `gitea-db` containers should be running.

### DNS resolution timeout on host

The gitea host's DNS (`/etc/resolv.conf`) uses `192.168.1.120` (Technitium) as primary, which returns "recursion not available" for some queries. Docker falls back to `1.1.1.1` but may timeout. If image pulls fail, retry — it's usually transient.

### Vault file corruption

If `ansible-vault` fails with "Non-hexadecimal digit found", the vault file may be corrupted. Restore from git:

```bash
cd ~/Documents/ai/homelab
git checkout HEAD -- ansible/group_vars/all/vault.yml
```

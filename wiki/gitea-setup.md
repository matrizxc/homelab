# Gitea Setup

## Overview

Gitea is the self-hosted Git forge for the homelab. It provides Git repository hosting, issue tracking, CI/CD integration, and package management.

- **URL**: `https://git.1110836.xyz`
- **Host**: gitea (live: `192.168.1.115`, target spec: `192.168.2.115` on `vmbr1`, VMID 115)
- **Image**: `gitea/gitea:1.25.5-rootless`
- **Database**: PostgreSQL 16 (Alpine) — `gitea-db` container
- **Compose file**: `/data/gitea/docker-compose.yml` on host
- **Compose template**: `packages/gitea/compose.yml.j2`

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

Mapped to role variables in `ansible/group_vars/all/vars.yml`. Pocket ID OIDC client credentials are generated from `packages/gitea/package.yml` and persisted in `/data/pocket-id/generated-clients.json`:
```yaml
gitea_db_password: "{{ vault_gitea_db_password }}"
```

## OIDC / SSO Integration

Gitea is configured with Pocket ID as an OAuth2 provider. See [pocket-id-sso-setup.md](pocket-id-sso-setup.md) for the full OIDC client table.

- **Client ID**: `ad022846-a0fb-4b65-a891-ce2cd101aa1d`
- **Callback URL**: `https://git.1110836.xyz/user/oauth2/pocket-id/callback`
- **Incident runbook**: [gitea-pocket-id-invalid-client-secret.md](gitea-pocket-id-invalid-client-secret.md)

Gitea stores the Pocket ID OAuth source in its PostgreSQL `login_source` table. The deployment updates that source with `gitea admin auth update-oauth` in `packages/gitea/post-deploy.yml`.

Important operational detail: Gitea can keep the previous OAuth source in memory after the database row is updated. If the Pocket ID client secret changes, restart the `gitea` container after updating the OAuth source. The post-deploy hook now does this automatically.

## Deployment

### Via Ansible (preferred)

```bash
cd ~/Documents/ai/homelab/ansible
ansible-playbook site.yml --tags gitea --vault-password-file .vault_password
```

### Manual (emergency)

Use `192.168.1.115` until the planned `vmbr1` cutover is executed, then switch to `192.168.2.115` afterwards.

```bash
scp /path/to/docker-compose.yml root@<gitea-ip>:/data/gitea/
ssh root@<gitea-ip> "cd /data/gitea && docker compose up -d"
```

## Planned `vmbr1` Cutover (not yet applied)

`infrastructure.yml` already stages the target `gitea` host shape: `192.168.2.115` on `vmbr1`, the existing `/data/gitea` mount, and a new `/data/gitea-mirror` mount for the `gitea-mirror` package. The imported live LXC is still the pre-cutover guest on `192.168.1.115` / `vmbr0`, so the next targeted OpenTofu apply for `gitea` will be a real replacement.

### Preflight checklist

1. Confirm you have a maintenance window for Git web and SSH traffic.
2. Verify current ZFS snapshots or another backup of `/mnt/tank-nvme/gitea`.
3. Create or verify the future mirror path at `/mnt/tank-nvme/gitea-mirror`.
4. Confirm `gitea_mirror_auth_secret` exists in Vault or encrypted fallback storage.
5. Review the targeted replacement only:

```bash
cd ~/projs/homelab/terraform
export TF_VAR_proxmox_password="<proxmox-root-password>"
tofu plan -target='proxmox_virtual_environment_container.lxc["gitea"]' -no-color
```

### Future cutover sequence

1. Freeze pushes and announce maintenance.
2. Apply only the `gitea` LXC replacement from `terraform/`.
3. Reconfigure the new guest from `ansible/` with `ansible-playbook -i inventory.yml site.yml --limit gitea`.
4. Verify `docker compose ps` under `/opt/gitea` and `/opt/gitea-mirror` on the new host.
5. Update any local SSH overrides from `192.168.1.115` to `192.168.2.115`.
6. Rerun `tofu plan -no-color` and confirm `gitea` is no longer a replacement.

## Initial Setup Notes

- The Gitea web installer runs on first access at `https://git.1110836.xyz/`
- Database settings are pre-filled via environment variables (`GITEA__database__*`)
- The first registered user becomes administrator
- SSH server listens on port **2222** (avoids conflict with host SSH on port 22)

## Git Usage Guide (Current Setup)

- **Gitea URL**: `https://git.1110836.xyz`
- **SSH remote format**: `git@git.1110836.xyz:coder/<repo>.git`

If your network path does not resolve `git.1110836.xyz` directly to the Gitea host, keep this in `~/.ssh/config`:

```sshconfig
Host git.1110836.xyz
  HostName 192.168.1.115
  Port 2222
  User git
  IdentityFile ~/.ssh/id_ed25519
  IdentitiesOnly yes
```

Update `HostName` to `192.168.2.115` after the planned `vmbr1` cutover completes.

### 1) One-time local setup

```bash
git config --global user.name "coder"
git config --global user.email "your-email@example.com"
ssh-add ~/.ssh/id_ed25519
ssh -T git@git.1110836.xyz
```

If Gitea prompts with "You must provide a signature for the below token", sign the provided token:

```bash
echo -n '<token-from-gitea>' | ssh-keygen -Y sign -n gitea -f ~/.ssh/id_ed25519
```

Paste the full `-----BEGIN SSH SIGNATURE-----` block back into Gitea.

### 2) Create repo + clone

- In Gitea UI: **+ → New Repository**
- Clone:

```bash
git clone git@git.1110836.xyz:coder/<repo>.git
cd <repo>
```

### 3) Create a new branch (recommended)

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/my-new-feature
git push -u origin feat/my-new-feature
```

### 4) Daily workflow

```bash
git add .
git commit -m "feat: add <what/why>"
git push
```

Then open PR in Gitea: **repo → Pull Requests → New Pull Request**.

### 5) Keep your branch updated

Rebase path:

```bash
git fetch origin
git rebase origin/main
git push --force-with-lease
```

Merge path:

```bash
git fetch origin
git merge origin/main
git push
```

### 6) Useful branch commands

```bash
git branch
git branch -r
git switch <branch>
git branch -d <branch>
git push origin --delete <branch>
```

### 7) Useful Gitea repo settings

- Enable branch protection on `main`
- Require PRs before merge
- Add labels/milestones
- Add deploy keys or access tokens for CI/CD
- Create releases with tags:

```bash
git tag v1.0.0
git push origin v1.0.0
```

## Troubleshooting

### `The requested URL returned error: 521`

From certain internal paths (for example, the NixOS dev VM), HTTPS to `git.1110836.xyz` can route through Cloudflare and return `521`. Use SSH remotes and the host override shown above.

### `You must provide a signature for the below token`

Use the token-signing command from the prompt:

```bash
echo -n '<token-from-gitea>' | ssh-keygen -Y sign -n gitea -f ~/.ssh/id_ed25519
```

Paste the full SSH signature block into the Gitea verification dialog.

### `Permission denied (publickey)`

The key is missing in Gitea, not loaded, or wrong key path. Check:

```bash
ssh-add ~/.ssh/id_ed25519
ssh -T git@git.1110836.xyz
```

### "dial tcp: lookup db: no such host"

The `gitea-db` container isn't running or isn't on the same Docker network. Check:

```bash
ssh root@<gitea-ip> "docker ps | grep gitea"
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

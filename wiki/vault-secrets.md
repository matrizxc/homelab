# Vault Secrets Operations

*Last updated: 2026-05-17*

HashiCorp Vault is the primary runtime secret store for the homelab. It runs on `infra` at `http://192.168.1.120:8200` and stores application/bootstrap secrets in KV v2 under the `homelab/` mount.

## Bootstrap And Recovery

- Vault data is persisted on `tank-nvme/vault`, mounted into the LXC at `/opt/vault/data`.
- Bootstrap files live on `infra` under `/opt/vault/bootstrap/`.
- `/opt/vault/bootstrap/tokens.json` stores scoped `ansible_token`, `terraform_token`, and `nixos_token` values.
- `/opt/vault/bootstrap/root-token.recovery` is the root/admin recovery token. Keep it root-only and copy it into a password manager.
- `/opt/vault/bootstrap/unseal.key` is used by `vault-unseal.service` after container restarts. Keep the same key in a password manager.
- Local working copies are ignored by git as `vault-unseal-key.txt` and `vault-root-token.txt`.

## Secret Lookup Flow

Ansible public variables in `ansible/group_vars/all/vars.yml` call the local `homelab_vault` lookup plugin. It reads Vault via HTTP first and returns the legacy encrypted Ansible Vault fallback when Vault is unavailable, unconfigured, or missing a value.

This keeps normal deployments Vault-backed while preserving a bootstrap/DR path from `ansible/group_vars/all/vault.yml`.

Fallback is silent by design, so operators must verify migration state explicitly. A missing token, unreachable Vault, missing KV path, or empty `value` field all cause the Ansible variable to resolve from the fallback value.

## Human Access (OIDC)

Vault is configured with Pocket ID OIDC (`auth/oidc/role/homelab`). The role grants two policies:

- **`default`** — standard Vault permissions
- **`homelab-operator`** — `read`/`list` on all `homelab/data/*` and `homelab/metadata/*`; `create`/`update`/`read`/`list` on `homelab/data/apps/*`

This means `vault login -method=oidc` gives you a token that can read all secrets and write app secrets without needing the root token. Infrastructure-level secrets (e.g. `data/bootstrap/*`) remain read-only for humans.

If you need full root access, retrieve the recovery token from `/opt/vault/bootstrap/root-token.recovery` on the `infra` host.

## Migration

Use `scripts/migrate_secrets_to_vault.py` to copy encrypted Ansible Vault values and `terraform/terraform.tfvars` values into Vault. The migration token created by bootstrap is short-lived and should be revoked/removed after a successful migration.

```bash
# Plan only. This reads current Vault state and prints actions, not secret values.
python3 scripts/migrate_secrets_to_vault.py

# Apply create operations. Existing differing Vault values are not overwritten.
VAULT_TOKEN="<migration-or-root-token>" python3 scripts/migrate_secrets_to_vault.py --apply

# Overwrite existing differing Vault values from local fallback values.
VAULT_TOKEN="<migration-or-root-token>" python3 scripts/migrate_secrets_to_vault.py --apply --force

# Apply a single variable/path.
VAULT_TOKEN="<migration-or-root-token>" \
  python3 scripts/migrate_secrets_to_vault.py --apply --only vault_openchamber_ui_password
```

The migration script writes each secret as field `value` under the KV v2 path listed in `ansible/group_vars/all/vault_paths.yml`. For example, `vault_immich_db_password` maps to `homelab/data/apps/immich/db_password`.

Default migration routing matches the checker:

- SSH to `coder@192.168.2.130`
- ProxyJump through `root@192.168.1.234`
- Read/write Vault at `http://192.168.1.120:8200`

Use `--direct` from a host that can reach Vault directly. `--apply` requires `VAULT_TOKEN` to be set explicitly so writes are intentional; without `VAULT_TOKEN`, the script can still do dry-run reads using `vault_ansible_token` from the encrypted fallback file.

Migration actions:

| Action | Meaning |
|---|---|
| `unchanged` | Source and Vault already match |
| `create` | Source has a value and Vault is missing it; `--apply` writes it |
| `drift` | Source and Vault differ; no write unless `--force` is used |
| `overwrite` | `--force` is set and `--apply` will replace the Vault value |
| `skip_source_missing` | Local source has no usable value, so the script cannot migrate it |

## Verification

Use `scripts/check_vault_secrets.py` for read-only verification. It decrypts the local Ansible Vault fallback file, reads the matching Vault KV v2 entries, hashes both values, and prints only status labels. It does not print token or secret values.

Default verification uses the NixOS VM path because the operator workstation may not be directly routed to Vault:

```bash
python3 scripts/check_vault_secrets.py
```

Default route:

- SSH to `coder@192.168.2.130`
- ProxyJump through `root@192.168.1.234`
- Read Vault at `http://192.168.1.120:8200`
- Use `vault_ansible_token` from encrypted `ansible/group_vars/all/vault.yml`

Useful modes:

```bash
# Direct check from a host that can reach Vault.
python3 scripts/check_vault_secrets.py --direct

# Fail if anything is not a strict match.
python3 scripts/check_vault_secrets.py --fail-on any

# Fail on mismatches and missing Vault values, but allow vault_only values.
python3 scripts/check_vault_secrets.py --fail-on missing
```

Status meanings:

| Status | Meaning | Action |
|---|---|---|
| `match` | Vault and encrypted fallback both exist and hash to the same value | Healthy |
| `mismatch` | Both exist but differ | Investigate before deploying |
| `vault_only` | Vault has the value and the fallback is absent | Acceptable after migration |
| `fallback_only` | Only encrypted fallback exists | Migrate/write the Vault key |
| `missing_both` | Neither Vault nor fallback has a usable value | Create or remove the configured secret |

The 2026-05-16 verification showed:

- `match=28`
- `vault_only=8`
- `missing_both=1`
- `mismatch=0`

The eight `vault_only` values are expected in a Vault-first setup when secrets were created after the original fallback file was populated. They are:

- `vault_gitea_mirror_auth_secret`
- `vault_vault_oidc_client_id`
- `vault_vault_oidc_client_secret`
- `vault_sure_oidc_client_id`
- `vault_sure_oidc_client_secret`
- `vault_actual_budget_oidc_client_id`
- `vault_actual_budget_oidc_client_secret`
- `vault_open_webui_db_password`

Most of these are generated by Pocket ID reconciliation or post-migration app onboarding and then written to Vault so package deploys can consume them. They are not automatically written back into `ansible/group_vars/all/vault.yml`. This is acceptable for normal Vault-backed deployments. If the encrypted fallback file must remain a complete disaster-recovery source, manually add those values to `ansible/group_vars/all/vault.yml` using `ansible-vault edit`, then re-run `scripts/check_vault_secrets.py`.

The missing configured path was:

- `homelab/data/apps/openchamber/ui_password`

OpenChamber is already edge-protected by Pocket ID forward-auth, but the service still reads `UI_PASSWORD` from Vault for direct/local access and defense in depth.

### 2026-05-17 update

Windsurf API secrets were rotated and written to Vault:

- `homelab/data/apps/windsurf-api/dashboard_password`
- `homelab/data/apps/windsurf-api/api_key`

These were previously hardcoded in `nixos/modules/services/windsurf-api.nix` (removed in commit `91eec0e`) and are now managed via `scripts/setup_windsurf_api_env.sh`, which fetches from Vault and writes `/etc/windsurf-api.env` on the NixOS host. The `vault_paths.yml` mapping was added as `windsurf_api_dashboard_password` and `windsurf_api_key`.

Write the missing app secret with an operator/root token:

```bash
VAULT_ADDR="http://192.168.1.120:8200" VAULT_TOKEN="<operator-or-root-token>" \
  vault kv put homelab/apps/openchamber/ui_password value="<secret>"
```

Optional Circles Proxy `verify_url` and `refresh_url` overrides can still be stored in Vault if needed, but they are no longer treated as required deployment secrets by the package contract or audit scripts.

Re-run `scripts/check_vault_secrets.py` after every write or rotation.

## Remote OIDC Login

`vault login -method=oidc` defaults to a browser-launched flow with a `localhost:8250` callback. This fails when the Vault CLI runs on a remote host (e.g., the NixOS VM) and the browser is on your local workstation.

### Fix: bind the callback listener to the host IP

On the remote host:

```bash
vault login -method=oidc \
  listenaddress=0.0.0.0 \
  callbackhost=192.168.2.130 \
  skip_browser=true
```

Then open the printed URL on your local browser. The Pocket ID redirect will hit `http://192.168.2.130:8250/oidc/callback`, which reaches the Vault CLI listener.

### Prerequisites

1. **Firewall**: port 8250 must be reachable from your workstation.
2. **OIDC role whitelist**: the Vault OIDC role (`auth/oidc/role/homelab`) must list `http://192.168.2.130:8250/oidc/callback` in `allowed_redirect_uris`. If it does not, the Vault server rejects the authorization code exchange and the CLI prints:
   ```
   Error authenticating: Unable to authorize role "" with redirect uri "http://192.168.2.130:8250/oidc/callback"
   ```

   Update the role with the root token (from `/opt/vault/bootstrap/root-token.recovery` on `infra`):
   ```bash
   vault write auth/oidc/role/homelab \
     bound_audiences="<client-id>" \
     allowed_redirect_uris="https://vault.1110836.xyz/ui/vault/auth/oidc/oidc/callback" \
     allowed_redirect_uris="http://localhost:8250/oidc/callback" \
     allowed_redirect_uris="http://127.0.0.1:8250/oidc/callback" \
     allowed_redirect_uris="http://192.168.2.130:8250/oidc/callback" \
     user_claim=sub \
     token_policies="default,homelab-operator" \
     ttl=1h
   ```

### Alternative: Web UI copy-token

If updating `allowed_redirect_uris` is inconvenient, log in via the Vault Web UI (`https://vault.1110836.xyz`), click your username → **Copy token**, and paste it into the remote CLI:

```bash
vault login
# paste token
```

## KV v2 Path Syntax

The Vault CLI `kv` command uses a **logical path** that omits the KV v2 `data/` prefix. The CLI translates it automatically.

| What you type | API path used | Policy path checked |
|---|---|---|
| `vault kv get homelab/apps/foo` | `homelab/data/apps/foo` | `homelab/data/apps/foo` |
| `vault kv put homelab/apps/foo` | `homelab/data/apps/foo` | `homelab/data/apps/foo` |

**Common mistake:**
```bash
# WRONG — double /data/ prefix
vault kv put homelab/data/apps/foo bar=baz
# Actually writes to homelab/data/data/apps/foo (policy mismatch → 403)
```

```bash
# CORRECT — logical path
vault kv put homelab/apps/foo bar=baz
# Writes to homelab/data/apps/foo
```

The `ansible/group_vars/all/vault_paths.yml` entries list the **logical path** (without `data/`). For example:
```yaml
windsurf_api_dashboard_password: "data/apps/windsurf-api/dashboard_password"
```
This resolves to `homelab/data/apps/windsurf-api/dashboard_password` at the API level.

## Policy Boundaries

The `homelab-operator` policy (granted to OIDC-authenticated humans) covers:

- `read` / `list` on all `homelab/data/*` and `homelab/metadata/*`
- `create` / `update` / `read` / `list` on `homelab/data/apps/*`

It does **NOT** cover:
- `auth/oidc/role/*` — Vault auth method configuration (requires root or a custom policy)
- `sys/*` — mount tuning, seal status, policy management
- `homelab/data/bootstrap/*` — write access is denied; read-only for safety

If you need to modify the OIDC role, manage policies, or seal Vault, use the **root token** from `/opt/vault/bootstrap/root-token.recovery` on `infra`.

## Local Secret Files

Local working copies of bootstrap material are ignored by git, but still need restrictive permissions:

```bash
chmod 600 vault-root-token.txt vault-unseal-key.txt ansible/.vault_password
```

Expected state:

- `ansible/.vault_password` exists locally and is `0600`
- `vault-root-token.txt` exists only when needed for recovery and is `0600`
- `vault-unseal-key.txt` exists only as a local password-manager copy and is `0600`

Do not commit raw Vault tokens, root tokens, unseal keys, or decrypted secrets.

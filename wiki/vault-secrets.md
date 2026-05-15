# Vault Secrets Operations

*Last updated: 2026-05-15*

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

## Human Access (OIDC)

Vault is configured with Pocket ID OIDC (`auth/oidc/role/homelab`). The role grants two policies:

- **`default`** — standard Vault permissions
- **`homelab-operator`** — `read`/`list` on all `homelab/data/*` and `homelab/metadata/*`; `create`/`update`/`read`/`list` on `homelab/data/apps/*`

This means `vault login -method=oidc` gives you a token that can read all secrets and write app secrets without needing the root token. Infrastructure-level secrets (e.g. `data/bootstrap/*`) remain read-only for humans.

If you need full root access, retrieve the recovery token from `/opt/vault/bootstrap/root-token.recovery` on the `infra` host.

## Migration

Use `scripts/migrate_secrets_to_vault.py` to copy encrypted Ansible Vault values and `terraform/terraform.tfvars` values into Vault. The migration token created by bootstrap is short-lived and should be revoked/removed after a successful migration.

Do not commit raw Vault tokens, root tokens, unseal keys, or decrypted secrets.

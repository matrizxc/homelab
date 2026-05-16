---
title: Vault Secrets Management
type: feature
status: active
updated_at: "2026-05-16"
page_id: feature-vault-secrets-management
source_paths:
  - packages/vault/package.yml
  - packages/vault/compose.yml.j2
  - packages/vault/pre-deploy.yml
  - packages/vault/post-deploy.yml
  - packages/vault/files/vault-unseal.service
  - packages/vault/vault.hcl
  - scripts/setup_vault_bootstrap.py
  - scripts/migrate_secrets_to_vault.py
  - scripts/check_vault_secrets.py
  - ansible/plugins/lookup/homelab_vault.py
  - ansible/group_vars/all/vars.yml
  - ansible/group_vars/all/vault_paths.yml
related:
  - page: features/ansible-playbook-orchestration.md
    relation: uses
  - page: flows/deploy-flow.md
    relation: step-in
  - page: concepts/pocket-id-oidc.md
    relation: supports
tags: [vault, secrets, bootstrap, ansible]
quality_score: "1.0"
---

# Vault Secrets Management

HashiCorp Vault runs as a package-backed Docker Compose app on `infra` and is the primary runtime secret store for the homelab. Ansible keeps encrypted fallback values for bootstrap and disaster recovery, but normal secret reads go through Vault KV v2.

## Key Details

`packages/vault/compose.yml.j2` deploys `hashicorp/vault:latest` with Raft storage at `/vault/file`, mapped from `/opt/vault/data`. The LXC cannot use `IPC_LOCK`/setcap safely, so the compose template sets `SKIP_SETCAP` and starts `/bin/vault server -config=/vault/config/vault.hcl` directly.

`packages/vault/pre-deploy.yml` copies `vault.hcl` before `docker compose up`, while `packages/vault/post-deploy.yml` installs `scripts/setup_vault_bootstrap.py`, waits for the health endpoint, runs bootstrap, and installs `vault-unseal.service`.

`scripts/setup_vault_bootstrap.py` initializes Vault with one Shamir unseal share, enables KV v2 at `homelab/`, creates read-scoped Ansible/OpenTofu/NixOS tokens, and retains a root-only recovery token at `/opt/vault/bootstrap/root-token.recovery`. It creates a temporary migration token only on first bootstrap; operators revoke/remove it after migration.

Ansible secret variables in `ansible/group_vars/all/vars.yml` use the local `homelab_vault` lookup plugin. The plugin calls Vault's HTTP API and returns encrypted Ansible Vault fallback values when Vault is unavailable, unset, or missing a secret.

`scripts/check_vault_secrets.py` is the read-only audit path for proving whether runtime secrets are truly Vault-backed. It decrypts the local Ansible Vault fallback file, reads Vault KV v2 through the NixOS VM by default, hashes both sides, and prints only statuses such as `match`, `vault_only`, `fallback_only`, `missing_both`, or `mismatch`. This is necessary because fallback is intentionally silent during deployments.

`scripts/migrate_secrets_to_vault.py` is the write-side companion. It plans migrations by default, uses the same VM/ProxyJump path as the checker, and writes only when `--apply` is passed with an explicit `VAULT_TOKEN`. Existing Vault values are not overwritten unless operators also pass `--force`.

**Policies and access levels**:
- `ansible-read` / `terraform-read` / `nixos-read` — scoped service tokens used by automation
- `migration-write` — temporary token for one-time secret migration (revoke after use)
- `homelab-operator` — human OIDC policy: `read`/`list` on all `homelab/data/*` and `homelab/metadata/*`; `create`/`update`/`read`/`list` on `homelab/data/apps/*`
- `default` — base policy attached to all tokens

The OIDC role (`auth/oidc/role/homelab`) grants `default,homelab-operator`, so `vault login -method=oidc` gives human operators read access to all secrets and write access to app secrets without needing a root token. Infrastructure-level paths (e.g. `data/bootstrap/*`) remain read-only for humans. Root token recovery lives on `infra` at `/opt/vault/bootstrap/root-token.recovery`.

## Verification Contract

Run the checker after bootstrapping, migration, or secret rotation:

```bash
python3 scripts/check_vault_secrets.py
```

Default route:

- SSH to `coder@192.168.2.130`
- ProxyJump through `root@192.168.1.234`
- Read Vault at `http://192.168.1.120:8200`
- Use `vault_ansible_token` from encrypted `ansible/group_vars/all/vault.yml`

Status meanings:

- `match` — Vault and encrypted fallback both exist and hash to the same value
- `mismatch` — both exist but differ; investigate before deploying
- `vault_only` — Vault has the value and fallback is absent; acceptable after migration
- `fallback_only` — only encrypted fallback exists; runtime will silently use fallback
- `missing_both` — neither Vault nor fallback has a usable value

The 2026-05-16 audit found no mismatches. It reported `match=28`, `vault_only=8`, and `missing_both=3` for `apps/openchamber/ui_password`, `apps/circles-proxy/verify_url`, and `apps/circles-proxy/refresh_url`.

The 2026-05-16 audit found no mismatches. It reported `match=28`, `vault_only=8`, and `missing_both=1` for `apps/openchamber/ui_password`.

The `vault_only` values are expected for secrets created after the original fallback file was populated: Gitea Mirror auth, Open WebUI database password, plus generated Pocket ID OIDC/client credentials for Vault, Sure, and Actual Budget. They are available to normal deployments because Vault has them, but they are not available if Vault is down and Ansible must rely only on `ansible/group_vars/all/vault.yml`. Operators can either accept this as part of retiring full fallback coverage or manually add the values to the encrypted fallback file for disaster recovery.

OpenChamber is already edge-protected by Pocket ID forward-auth, but the service still reads `UI_PASSWORD` from Vault for direct/local access and defense in depth. Optional Circles Proxy `verify_url` and `refresh_url` overrides can still be stored in Vault if needed, but they are no longer treated as required deployment secrets by the package contract or audit scripts.

The migration script reports actions rather than raw values:

- `unchanged` — source and Vault already match
- `create` — source has a value and Vault is missing it
- `drift` — source and Vault differ; no write unless `--force` is used
- `overwrite` — `--force` is set and `--apply` will replace the Vault value
- `skip_source_missing` — local source has no usable value, so migration cannot write it

## Source References

- [packages/vault/compose.yml.j2](/packages/vault/compose.yml.j2) — Vault container runtime contract
- [packages/vault/post-deploy.yml](/packages/vault/post-deploy.yml) — bootstrap and auto-unseal installation
- [scripts/setup_vault_bootstrap.py](/scripts/setup_vault_bootstrap.py) — initialization, policies, tokens, root recovery
- [scripts/migrate_secrets_to_vault.py](/scripts/migrate_secrets_to_vault.py) — one-time migration into KV v2
- [scripts/check_vault_secrets.py](/scripts/check_vault_secrets.py) — read-only Vault/fallback parity check without printing secrets
- [homelab_vault.py](/ansible/plugins/lookup/homelab_vault.py) — safe Vault-first/fallback lookup for Ansible vars

## See Also

- [Ansible Playbook Orchestration](ansible-playbook-orchestration.md) — where package post-deploy hooks run
- [End-to-End Deploy Flow](../flows/deploy-flow.md) — full provision/configure workflow
- [Pocket ID SSO / OIDC](../concepts/pocket-id-oidc.md) — generated OIDC secrets sync into Vault

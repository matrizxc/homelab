---
title: Vault Secrets Management
type: feature
status: active
updated_at: "2026-05-15"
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

**Policies and access levels**:
- `ansible-read` / `terraform-read` / `nixos-read` — scoped service tokens used by automation
- `migration-write` — temporary token for one-time secret migration (revoke after use)
- `homelab-operator` — human OIDC policy: `read`/`list` on all `homelab/data/*` and `homelab/metadata/*`; `create`/`update`/`read`/`list` on `homelab/data/apps/*`
- `default` — base policy attached to all tokens

The OIDC role (`auth/oidc/role/homelab`) grants `default,homelab-operator`, so `vault login -method=oidc` gives human operators read access to all secrets and write access to app secrets without needing a root token. Infrastructure-level paths (e.g. `data/bootstrap/*`) remain read-only for humans. Root token recovery lives on `infra` at `/opt/vault/bootstrap/root-token.recovery`.

## Source References

- [packages/vault/compose.yml.j2](/packages/vault/compose.yml.j2) — Vault container runtime contract
- [packages/vault/post-deploy.yml](/packages/vault/post-deploy.yml) — bootstrap and auto-unseal installation
- [scripts/setup_vault_bootstrap.py](/scripts/setup_vault_bootstrap.py) — initialization, policies, tokens, root recovery
- [scripts/migrate_secrets_to_vault.py](/scripts/migrate_secrets_to_vault.py) — one-time migration into KV v2
- [homelab_vault.py](/ansible/plugins/lookup/homelab_vault.py) — safe Vault-first/fallback lookup for Ansible vars

## See Also

- [Ansible Playbook Orchestration](ansible-playbook-orchestration.md) — where package post-deploy hooks run
- [End-to-End Deploy Flow](../flows/deploy-flow.md) — full provision/configure workflow
- [Pocket ID SSO / OIDC](../concepts/pocket-id-oidc.md) — generated OIDC secrets sync into Vault

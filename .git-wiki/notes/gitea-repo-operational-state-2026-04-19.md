---
title: "Gitea + Repo Operational State (2026-04-19)"
type: "note"
status: "active"
updated_at: "2026-04-19"
page_id: "note-gitea-repo-operational-state-2026-04-19"
source_paths:
  - ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2
  - ansible/group_vars/all/vars.yml
  - ansible/group_vars/all/vault.yml
related:
  - page: features/gitea.md
    relation: clarifies
  - page: concepts/pocket-id-oidc.md
    relation: operationalizes
  - page: features/technitium-dns.md
    relation: depends-on
tags: [gitea, operations, oidc, ssh, git]
quality_score: "0.82"
---

# Gitea + Repo Operational State (2026-04-19)

This note captures the post-remediation runtime state for Gitea SSO and this repository's Git remote setup so future agents can avoid repeating the same bootstrap/debug cycle.

## Key Details

- Gitea Pocket ID login is healthy after synchronizing the OIDC client secret between Pocket ID and `vault_gitea_oidc_client_secret`, then re-running the Gitea deployment.
- Gitea compose now publishes both HTTP and Git SSH service ports (`3000:3000` and `2222:2222`) from `ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2`.
- The `gitea-init` sidecar remains the source of truth for idempotent auth-source reconciliation (`add-oauth` on first run, `update-oauth` on later runs).
- Repository bootstrap completed: `coder/homelab` exists remotely, `main` tracks `origin/main`, and branch history was pushed from local.
- Domain-level Git SSH currently depends on local SSH host override because DNS for `git.1110836.xyz` may still resolve to `infra` (`192.168.1.120`) while Gitea SSH runs on `192.168.2.115:2222`.

## Source References

- [gitea compose template](../../ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2) — published ports, OIDC init behavior
- [public var mappings](../../ansible/group_vars/all/vars.yml) — vault to runtime variable mapping
- [vault secrets](../../ansible/group_vars/all/vault.yml) — encrypted secret storage for Gitea OIDC values

## See Also

- [Gitea Git Forge](../features/gitea.md) — service architecture and deployment model
- [Pocket ID SSO / OIDC](../concepts/pocket-id-oidc.md) — cross-service OIDC integration pattern
- [Technitium DNS](../features/technitium-dns.md) — internal DNS control plane

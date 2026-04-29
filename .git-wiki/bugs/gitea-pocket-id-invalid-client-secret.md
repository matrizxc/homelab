---
title: "Gitea Pocket ID Invalid Client Secret"
type: "bug"
status: "active"
updated_at: "2026-04-29"
page_id: "bug-gitea-pocket-id-invalid-client-secret"
source_paths:
  - packages/pocket-id/files/setup-pocket-id-clients.py
  - packages/gitea/post-deploy.yml
  - wiki/gitea-pocket-id-invalid-client-secret.md
related:
  - page: ../features/gitea.md
    relation: affects
  - page: ../concepts/pocket-id-oidc.md
    relation: clarifies
  - page: ../notes/gitea-repo-operational-state-2026-04-19.md
    relation: updates
tags: [gitea, pocket-id, oidc, incident]
quality_score: "0.86"
---

# Gitea Pocket ID Invalid Client Secret

Gitea SSO can fail with `oauth2: "Invalid client secret"` even after a successful full redeploy if Pocket ID's provider-side secret has drifted from generated/app-side state. The 2026-04-29 incident also showed that Gitea must restart after its OAuth source is updated, because the running process can keep stale auth-source data in memory.

## Cause

The private Gitea OIDC secret must match across four places: Pocket ID's provider-side client secret, `/data/pocket-id/generated-clients.json`, Vault path `homelab/data/apps/gitea/oidc_client_secret`, and Gitea's PostgreSQL `login_source` OAuth config. A redeploy only re-pushes generated state to Gitea; it does not prove the Pocket ID provider secret matches.

Pocket ID stores the provider secret hashed, so comparing Gitea and generated-state fingerprints is insufficient. The reliable validation is a fake-code token request that should return HTTP 400 after secret validation, not an `invalid client secret` error.

## Fix

The live incident was fixed by rotating the Gitea client secret through Pocket ID's API, writing the returned plaintext to generated state and Vault, redeploying the Gitea Docker app, then restarting `gitea`. The operator runbook is documented in `wiki/gitea-pocket-id-invalid-client-secret.md`.

## Prevention

`packages/pocket-id/files/setup-pocket-id-clients.py` now restores missing generated secrets from Vault and refuses implicit rotation for existing private clients when neither generated state nor Vault has a secret. `packages/gitea/post-deploy.yml` now restarts `gitea` after `gitea admin auth update-oauth`, ensuring runtime config reloads after a secret change.

## Source References

- [setup-pocket-id-clients.py](/packages/pocket-id/files/setup-pocket-id-clients.py) — secret restore/refuse-rotation guard
- [gitea post-deploy.yml](/packages/gitea/post-deploy.yml) — OAuth source reconciliation and restart
- [incident runbook](/wiki/gitea-pocket-id-invalid-client-secret.md) — detailed remediation and validation steps

## See Also

- [Gitea Git Forge](../features/gitea.md) — Gitea deployment and OIDC integration
- [Pocket ID SSO / OIDC](../concepts/pocket-id-oidc.md) — cross-service OIDC client model
- [Gitea + Repo Operational State](../notes/gitea-repo-operational-state-2026-04-19.md) — earlier SSO/SSH operational note

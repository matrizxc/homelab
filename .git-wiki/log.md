---
title: Wiki Operation Log
type: log
status: active
updated_at: "2026-04-17"
---

# Wiki Operation Log

## 2026-04-17 — First ingest

- **Commit**: `f3d7d128`
- **Scope**: full
- **Pages created**: 21 content pages + 3 infrastructure pages
- **Coverage estimate**: ~85% of source files
- **Notes**: First ingest from scratch. Prioritized SSOT pattern, core helpers, all service roles, key flows, and entity schemas. Tests covered by pattern-only reference. Redaction: none needed (vault.yml is encrypted, no raw secrets in tracked files).

## 2026-04-17 — Delta ingest

- **Commit**: `f3d7d128` (uncommitted working tree changes)
- **Scope**: delta
- **Pages created**: 2 (Gitea feature, Pocket ID / OIDC concept)
- **Pages updated**: 2 (OpenCloud — added OIDC section, Traefik — updated TLS description)
- **Changes detected**: Gitea migrated from SQLite to Postgres + OIDC; OpenCloud added Pocket ID OIDC env vars; Proxmox UI removed `tls: dns`; `infrastructure_spec.py` fixed `resolved_function` typo → `resolved_roles`; deleted AGENTS.md, PASS_PLAN.md, context.md, hardware.md, nas-setup.md
- **Notes**: Gitea and Pocket ID were present in infrastructure.yml but missed in first ingest. OIDC integration is a new cross-cutting pattern. Redaction: none needed.

## 2026-04-17 — Coverage and orphan remediation pass

- **Commit**: `f3d7d128` (uncommitted working tree changes)
- **Scope**: delta
- **Pages created**: 2 (`features/common-base-role.md`, `features/operator-documentation-artifacts.md`)
- **Pages updated**: 16 (coverage expansion, cross-link improvements, and source updates)
- **Lint outcome**: links valid, frontmatter valid, coverage raised from 54% to 100%, orphans reduced from 3 to 0
- **Notes**: Updated index catalog and expanded source attribution for role handlers/meta/defaults, generated docs artifacts, tests, and Terraform validation scaffolding. Coverage scripts now ignore tracked files deleted in the current working tree to avoid false gaps during delete/refactor passes.

## [2026-04-17] ingest | expand coverage and finalize wiki for OIDC + infra delta (commit: f2493ee)
- Diff: 10 source file(s) changed since last_commit (f3d7d12)
  - D AGENTS.md
  - D PASS_PLAN.md
  - M ansible/group_vars/all/vars.yml
  - M ansible/group_vars/all/vault.yml
  - M ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2
  - D context.md
  - D hardware.md
  - M infrastructure.yml
  - D nas-setup.md
- Affected: `.git-wiki/concepts/pocket-id-oidc.md`, `.git-wiki/concepts/single-source-of-truth.md`, `.git-wiki/entities/infrastructure-spec.md`, `.git-wiki/features/gitea.md`, `.git-wiki/features/homepage-dashboard.md`, `.git-wiki/features/opencloud.md`, `.git-wiki/flows/docker-app-onboarding.md`
- Added two new feature pages (`common-base-role`, `operator-documentation-artifacts`), expanded `source_paths` attribution across role defaults/handlers/meta/templates/tests/generated docs, and fixed cross-links to eliminate orphans.
- Lint: ✅ workspace lint passes after ingest (`links`, `frontmatter`, `coverage`, `orphans`, `stale`, `aliases`, `quality`)

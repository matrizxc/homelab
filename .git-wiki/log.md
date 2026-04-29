---
title: Wiki Operation Log
type: log
status: active
updated_at: "2026-04-28"
---

# Wiki Operation Log

## 2026-04-29 — Gitea Pocket ID invalid-client-secret incident

- **Scope**: targeted incident documentation after live Gitea SSO remediation
- **Pages created**: 1 (`bugs/gitea-pocket-id-invalid-client-secret.md`)
- **Pages updated**: 3 (`features/gitea.md`, `concepts/pocket-id-oidc.md`, `index.md`)
- **Changes covered**: Pocket ID provider-side client secret drift can survive full redeploys; Gitea can keep a stale OAuth source in memory after `update-oauth`; definitive validation is a fake-code token request that passes client-secret validation and fails later; prevention now lives in `packages/pocket-id/files/setup-pocket-id-clients.py` and `packages/gitea/post-deploy.yml`.
- **Operator docs**: Detailed runbook added at `wiki/gitea-pocket-id-invalid-client-secret.md`.

## 2026-04-28 — Open WebUI PostgreSQL migration and SQLite data loss incident

- **Scope**: targeted operational note from incident response session
- **Pages created**: 2 (`features/open-webui.md`, `bugs/open-webui-sqlite-data-loss.md`)
- **Changes covered**: OpenWebUI migrated from SQLite to PostgreSQL 16 (pgvector) after an application-level DB reset caused chat/message loss, daily `pg_dump` backups (3-day retention) added via `pre-deploy.yml`/`post-deploy.yml`, ZFS snapshot recovery procedure documented, boolean type coercion handled during SQLite→Postgres migration, `SERIAL` sequences reset after bulk insert
- **Validation**: `git diff --check` passed

## 2026-04-26 — Crystallized Tailscale-safe Ansible runbook

- **Scope**: targeted operational note from troubleshooting session
- **Pages updated**: 2 (`features/tailscale.md`, `flows/deploy-flow.md`)
- **Changes covered**: routine Ansible runs should use `--limit 'all:!tailscale'` to preserve the Tailscale access path, Tailscale should be targeted explicitly only when intended, and `terraform/tailscale-tun.tf` can reboot VMID 100 when the TUN passthrough resource is created or replaced.
- **Validation**: `git diff --check` passed; wiki link validation still reports 11 pre-existing broken links in unrelated pages.

## 2026-04-21 — Bug fix: normalization, hardening, dynamic Proxmox resolution

- **Scope**: delta — follow-up to code fixes across 11 source files
- **Pages created**: 1 (`bugs/normalization-and-hardening.md`)
- **Pages updated**: 8 (spec-validation, infrastructure-helpers, docker-app-route-lock, inventory-plugin, homepage-dashboard, traefik-proxy, operator-documentation-artifacts, infrastructure-spec-entity)
- **Changes covered**: validator in-place normalization, `normalized_host_roles()` helper, dynamic Proxmox host resolution via filters, `proxmoxType` respects `guest_type`, `traefik.enable=false` respected in route discovery, missing route lock is hard error, no silent ProxyJump fallback, `proxmox_host` requires static IP, generated docs match runtime defaults
- **Test coverage**: 217 tests pass (was 197 before fixes; 20 new regression tests added)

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

## [2026-04-19] ingest | <!-- SUMMARY --> (commit: f5a9289)
- Diff: 57 source file(s) changed since last_commit (f2493ee)
  - M Makefile
  - M README.md
  - M ansible/group_vars/all/vars.yml
  - M ansible/group_vars/all/vault.yml
  - M ansible/infrastructure_spec.py
  - M ansible/plugins/inventory/homelab_infrastructure.py
  - M ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/homepage/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/immich/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/pocket-id/docker-compose.yml.j2
  - M ansible/roles/docker-app/templates/apps/technitium/docker-compose.yml.j2
  - M ansible/roles/proxmox-host/defaults/main.yml
  - M ansible/roles/proxmox-host/templates/lxc-static-arp.sh.j2
  - M ansible/roles/technitium/tasks/main.yml
  - M ansible/roles/traefik/defaults/main.yml
  - M ansible/roles/traefik/tasks/main.yml
  - M ansible/roles/traefik/templates/dynamic.yml.j2
  - M ansible/site.yml
  - M generated/dns-proxy-map.json
  - M generated/docker-app-route-lock.json
  - M generated/host-inventory.json
  - M generated/operator-runbook.md
  - M generated/service-catalog.json
  - M generated/service-catalog.md
  - M infrastructure.yml
  - A nixos/flake.lock
  - A nixos/flake.nix
  - A nixos/home/coder.nix
  - A nixos/hosts/nixos/default.nix
  - A nixos/modules/dev/apps.nix
  - A nixos/modules/dev/base.nix
  - A nixos/modules/dev/gui.nix
  - A nixos/modules/dev/playwright.nix
  - A nixos/modules/proxmox-image.nix
  - A scripts/import_nixos_proxmox_template.sh
  - M services.md
  - A temp/proxmox-nixos-vm/README.md
  - A temp/proxmox-nixos-vm/checklist.md
  - A temp/proxmox-nixos-vm/commands.md
  - M terraform/lxc.tf
  - M terraform/main.tf
  - M terraform/outputs.tf
  - M terraform/terraform.tfvars.example
  - M terraform/variables.tf
  - A terraform/vm.tf
  - M tests/test_infrastructure_spec.py
  - A tests/test_inventory_contract.py
  - A wiki/AGENTS.md
  - A wiki/PASS_PLAN.md
  - A wiki/context.md
  - A wiki/gitea-setup.md
  - A wiki/hardware.md
  - A wiki/internal-ca-trust.md
  - A wiki/nas-setup.md
  - A wiki/pocket-id-sso-setup.md
  - A wiki/proxmox-sso-pocket-id.md
- Affected: .git-wiki/.txn/txn-1776582212-18707/concepts/docker-app-route-lock.md,.git-wiki/.txn/txn-1776582212-18707/concepts/pocket-id-oidc.md .git-wiki/.txn/txn-1776582212-18707/concepts/single-source-of-truth.md,.git-wiki/.txn/txn-1776582212-18707/concepts/spec-validation.md .git-wiki/.txn/txn-1776582212-18707/concepts/validation-contract.md,.git-wiki/.txn/txn-1776582212-18707/entities/infrastructure-spec.md .git-wiki/.txn/txn-1776582212-18707/features/ansible-playbook-orchestration.md,.git-wiki/.txn/txn-1776582212-18707/features/gitea.md .git-wiki/.txn/txn-1776582212-18707/features/homepage-dashboard.md,.git-wiki/.txn/txn-1776582212-18707/features/immich.md .git-wiki/.txn/txn-1776582212-18707/features/inventory-plugin.md,.git-wiki/.txn/txn-1776582212-18707/features/opencloud.md .git-wiki/.txn/txn-1776582212-18707/features/opentofu-provisioning.md,.git-wiki/.txn/txn-1776582212-18707/features/operator-documentation-artifacts.md .git-wiki/.txn/txn-1776582212-18707/features/proxmox-host.md,.git-wiki/.txn/txn-1776582212-18707/features/technitium-dns.md .git-wiki/.txn/txn-1776582212-18707/features/traefik-proxy.md,.git-wiki/.txn/txn-1776582212-18707/flows/deploy-flow.md .git-wiki/.txn/txn-1776582212-18707/flows/docker-app-onboarding.md
- Auto-ingest via --commit
- Lint: ⚠ lint issues found — review output above

## [2026-04-19] crystallize | gitea + repo operational state after SSO/SSH remediation (commit: c97541d)

- Scope: targeted crystallization
- Pages created: 1 (`notes/gitea-repo-operational-state-2026-04-19.md`)
- Pages updated: 1 (`index.md` regenerated)
- Notes: Captures working runtime state after Pocket ID client-secret sync, Gitea SSH port publication, and repository bootstrap to `coder/homelab` so future agents can reuse known-good assumptions.

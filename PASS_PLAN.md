# Homelab Pass Plan

This file tracks the phased cleanup/refactor plan for the homelab repo so future passes can resume from a stable checkpoint instead of reconstructing intent from diffs.

## Status

| Pass | Status | Scope |
|---|---|---|
| 1 | Completed | Canonical validation ownership and repo entrypoint |
| 2 | Completed | Shared route/DNS helper layer and spec-driven Homepage bookmarks |
| 3 | Completed | Host-local role resolution and stricter bookmark contract |
| 4 | Completed | CI enforcement for the repo validation contract |
| 5 | Completed | Broader helper adoption and service-role data-shape cleanup |
| 6 | Completed | Targeted regression tests for spec validation and helper semantics |
| 7 | Completed | Residual cleanup and hardening |
| 8 | Completed | GitHub project onboarding: route lock v2, compose-source pipeline, OpenCloud Docker migration, Gitea, socket proxy firewall |
| 9 | Pending | Operational closure for agent usability, zero-touch bootstrap, and backup reliability |

## Completed Passes

### Pass 1

- Made `ansible/validate_infrastructure.py` the canonical infrastructure validator.
- Added repo-level `make validate` as the single validation entrypoint.
- Reduced `terraform/validation.tf` to documentation of the ownership boundary instead of duplicating validation logic.
- Standardized validation on canonical infrastructure validation, docs freshness, `tofu validate`, inventory rendering, and playbook syntax checks.

### Pass 2

- Added `ansible/infrastructure_helpers.py` as the shared interpreter for service URLs, proxy hostnames, DNS alias targets, and bookmark URLs.
- Added spec-driven `homepage.bookmarks` declarations in `infrastructure.yml`.
- Rewired Homepage, OpenCloud, Technitium DNS alias rendering, Caddy route hostname resolution, and generated docs to use the shared helper layer.
- Removed the original Homepage bookmark drift caused by hardcoded Proxmox and Technitium URLs.

### Pass 3

- Removed fixed host-name assumptions from service-specific roles and Docker Compose templates by resolving the current host from `inventory_hostname`.
- Tightened `homepage.bookmarks` validation so bookmarks must point at HTTP(S) or proxied services that actually resolve to URLs.
- Updated generated DNS docs to derive the wildcard record source host from the configured DNS server IP rather than assuming `infra`.
- Synced repo docs and operator memory to the current contract.

### Pass 4

- Added [.github/workflows/validate.yml](/Users/kelvin/Documents/ai/homelab/.github/workflows/validate.yml) to enforce the repo validation contract on pushes and pull requests.
- Bootstrapped CI-safe placeholder vault inputs so Ansible inventory rendering and playbook syntax checks can run without production secrets.
- Added `tofu init -backend=false` to CI bootstrap so `make validate` can run `tofu validate` with provider schemas available.
- Synced repo docs and operator memory to the new CI-enforced validation contract.

### Pass 5

- Added generic current-host helpers in [ansible/infrastructure_helpers.py](/Users/kelvin/Documents/ai/homelab/ansible/infrastructure_helpers.py) for host, service, mount list, and mount path access.
- Exposed those helpers to Ansible/Jinja via [ansible/filter_plugins/homelab.py](/Users/kelvin/Documents/ai/homelab/ansible/filter_plugins/homelab.py).
- Replaced the repetitive current-host lookup chains in OpenCloud, Garage, Samba, Technitium, and Docker app templates where the helper layer made the role intent clearer.
- Kept service-specific behavior explicit rather than introducing broader generic role abstraction.
- Synced repo docs and operator memory to the helper-expanded contract.

## Completed Passes (Continued)

### Pass 6

Goal: add regression coverage for the declarative model.

- Added `tests/conftest.py` with shared fixtures (`minimal_config`, `available_roles`, `full_config`) for all test files.
- Added `tests/test_infrastructure_spec.py` with ~60 tests across 9 classes covering top-level, host, service, mount, docker_app, bookmark, role, DNS servers, and tags validation — both negative cases and positive acceptance cases.
- Added `tests/test_infrastructure_helpers.py` with ~35 tests across 8 classes covering `service_hostname()`, host accessors, `service_hostnames()`, `service_urls()`, `primary_service_url()`, `host_dns_target_ip()`, `service_alias_records()`, `hostname_for_ip()`, and `homepage_bookmarks()`.
- Added `tests/test_host_rename_scenarios.py` with ~11 tests confirming that host renames propagate through URLs, DNS targets, alias records, bookmarks, and that no hardcoded host lookups remain.
- Wired `make test` into the Makefile (using `uv run pytest`) and added `test` as a dependency of `make validate`.
- Added `pytest` to CI dependencies in `.github/workflows/validate.yml`.
- All 154 tests pass.

### Pass 7

Goal: residual cleanup and hardening that the original multi-pass plan identified but was already partially addressed in earlier passes.

**Audit of original plan items vs. current state:**

Most items from the original 5-pass remediation plan are already complete:
- Pass 1 (validation entrypoint): ✅ Done in Pass 1
- Pass 2 (docker_app contract): ✅ `compose_url`/`compose_template` already enforced; `compose_source`, `compose_patch`, `pre_deploy_commands` already removed
- Pass 3 (infrastructure.yml as SSOT): ✅ Gateway already read from infra spec; Python is canonical validator; Caddy role owns its build assets
- Pass 4 (runtime correctness): ✅ Technitium aliases resolve to proxy IP; `no_log: true` on all credential tasks; versions pinned; targeted restarts
- Pass 5 (operator/agent layer): ✅ `AGENTS.md` exists; generated docs exist; no `llmwiki`

**Changes made in this pass:**

1. **Removed stale `gateway` from `terraform.tfvars`**: The file contained `gateway = "192.168.1.254"` but no `gateway` variable exists in `variables.tf`. Terraform already reads the gateway from `infrastructure.yml` via `local.infrastructure.gateway`. Removed the dead config line.

2. **Pinned floating Redis tag in Immich compose**: Changed `redis:6.2-alpine` (floating minor) to `redis:6.2.14-alpine` (explicit patch) via a new `immich_redis_version` variable in `group_vars/all/vars.yml`, consistent with the existing version-pinning pattern.

3. **Derived Caddy build path from variable**: The Caddy compose template hardcoded `/opt/caddy/build` and other paths instead of using the `caddy_build_dir`, `caddy_caddyfile_path`, `caddy_data_dir`, and `caddy_config_dir` variables. Updated the template to use variables so path changes in defaults propagate automatically.

4. **Added `changed_when` to Technitium DNS tasks**: Zone-creation tasks now report `changed=false` when the zone already exists. DNS record tasks use `changed_when: false` since the Technitium `overwrite=true` API always returns `ok` and cannot distinguish new records from unchanged ones.

5. **Fixed `.gitignore` coverage for `.tfstate.bak`**: Added `terraform/*.tfstate.bak` to `.gitignore` and removed the tracked `.bak` file from git index. Verified all sensitive files (`.tfstate*`, `.tfvars`, `.vault_password`) are properly gitignored.

6. **Validated `compose_url` code path**: Reviewed the `deploy_app.yml` URL download logic and confirmed it is correct and consistent with the spec validator's `compose_url` enforcement.

### Pass 8

Goal: enable GitHub project onboarding — clone a repo, deploy its compose file, and have routing/dashboard/DNS propagate automatically.

**Architecture changes:**

1. **Route lock v2 pipeline**: Replaced `scripts/check_docker_app_route_lock.py` with `scripts/update_docker_app_route_lock.py` which generates the lock from infrastructure.yml by cloning git repos, fetching compose URLs, or rendering Jinja2 templates. Lock v2 format adds `compose_services` arrays tracking all services in each compose file. `make route-lock` generates it; `make validate` checks staleness.

2. **Three compose source modes**: `docker_app` entries support `source: git` (clone repo, auto-detect compose file), `source: compose_url` (download pinned file with sha256 verification), and `source: homelab_template` (render Jinja2 template). All three get `.env` generation and override compose deployment.

3. **Auto-detection**: `compose_path` is optional for `source: git` — the pipeline auto-detects from `compose.yml`, `compose.yaml`, `docker-compose.yml`, `docker-compose.yaml`. `discovery_service` defaults to the only routed service when unambiguous.

4. **OpenCloud Docker migration**: Migrated OpenCloud from a Go binary + systemd service to a Docker Compose app. The `opencloud` Ansible role now only prepares persistent directories and seeds CSP + banned-password config files. The compose template runs `opencloud init || true; opencloud server` to preserve the existing init-on-first-run behavior.

5. **Gitea host**: Added a new `gitea` host (192.168.1.115, VMID 115) with a homelab_template compose deploying Gitea with SQLite, Traefik labels, and persistent storage.

6. **Docker socket proxy firewall**: Added nftables rules restricting Docker API access to the Homepage host IP only. Firewall is deployed as a systemd oneshot service.

7. **Technitium port from route lock**: Changed `_technitium_web_port` to derive from the route lock's `published_port` instead of the removed `dns-ui` service.

8. **Homepage host uniqueness validation**: Infrastructure spec now validates that exactly one Homepage host exists when any Docker apps are declared, since Docker discovery requires a single Homepage instance.

9. **Vault migration**: `opencloud_jwt_secret` → `opencloud_admin_password` with a temporary fallback to the legacy vault key during migration.

**Preservation audit (end-user impact):**

| Service | Change | User-visible? |
|---------|--------|--------------|
| OpenCloud | Binary → Docker, same port/path/URL | No (same URL, same data) |
| OpenCloud | Config path `/home/opencloud/.opencloud/` → `/data/opencloud/config/` | No (new init creates fresh config) |
| OpenCloud | `jwt_secret` → `IDM_ADMIN_PASSWORD` | No (init generates its own JWT) |
| Immich | Port binding `{{ web_port }}:2283` → `2283:2283` | No (web_port was already 2283) |
| Technitium | Port binding `{{ dns_ui_svc.port }}:5380` → `5380:5380` | No (dns-ui port was already 5380) |
| Homepage/Traefik | Added volume declarations | No |
| Gitea | New service | N/A |

**Deployment results (playbook run 10, commit `c43b207`):**

All 7 hosts deployed successfully with zero failures:

| Host | ok | changed | failed | Notes |
|------|-----|---------|--------|-------|
| garage | 21 | 1 | 0 | ✅ |
| gitea | 35 | 2 | 0 | ✅ (DNS workaround required) |
| immich | 37 | 2 | 0 | ✅ |
| infra | 82 | 3 | 0 | ✅ (Technitium, Homepage, Traefik, etc.) |
| opencloud | 42 | 3 | 0 | ✅ |
| pve | 27 | 2 | 0 | ✅ (bind mounts, nftables) |
| samba | 16 | 0 | 0 | ✅ |

**Bugs fixed during deployment (across 10 playbook attempts):**

1. `set_fact` self-reference: Ansible finalizes ALL args before evaluating. Split into separate tasks for opencloud and technitium roles.
2. `dict.key` on missing keys: Changed `_app.compose_path` to `_app.get('compose_path')` — `| default()` doesn't help with Jinja2 dict attribute errors.
3. `template` module requires `src`: Changed .env deployment to `copy` module.
4. Unprivileged LXC bind mounts: Created `homelab_unprivileged_mount_hosts` Python filter — `rejectattr('value.privileged', 'defined')` was rejecting hosts with `privileged: false`.
5. Traefik template undefined vars: Hardcoded `/opt/traefik/{config,data}` (role-scoped vars not accessible from docker-app role).
6. Image tags: `docker-socket-proxy` → `v0.4.2`, `opencloud` → `4.0.5`, `gitea` → Docker Hub mirror.
7. Vault defaults: Added `| default('')` for `homepage_proxmox_token`/`homepage_proxmox_secret`.
8. Caddy port conflict: Manually stopped old Caddy container to free 80/443 for Traefik.

**Post-deploy operational gaps (require manual action or future pass):**

1. **Technitium recursive DNS**: Technitium at `192.168.1.120` refuses recursive queries for external domains. Other LXCs using it as primary DNS can't resolve external hostnames. Fix: configure Technitium to allow recursion for `192.168.1.0/24`. Until then, each LXC needs a working secondary DNS in `/etc/resolv.conf`.

2. **Docker daemon DNS not managed by Ansible**: Manually added `/etc/docker/daemon.json` with `{"dns": ["8.8.8.8", "1.1.1.1"]}` on the gitea LXC to work around Technitium refusing recursion. This should be codified in the `docker` role for all Docker hosts.

3. **OpenCloud data ownership**: If existing data at `/data/opencloud` is owned by the old `opencloud` system user, it may need `chown -R 1000:1000 /data/opencloud` before the Docker container can write.

4. **Homepage Proxmox integration**: `vault_homepage_proxmox_token` and `vault_homepage_proxmox_secret` are undefined. Add them to vault to enable Proxmox stats in the Homepage dashboard.

5. **Caddy fully removed**: The old Caddy container was stopped/removed from infra (192.168.1.120). Traefik now owns ports 80/443. The Caddy role/tasks still exist in the repo but are no longer used by any host in infrastructure.yml. Consider removing or archiving in a future pass.

6. **Gitea volume ownership**: Gitea rootless container (UID 1000) can't create dirs in volume mounts owned by root. Fixed manually with `chown -R 1000:1000 /data/gitea`. Should be codified in the docker-app role (ensure volume dirs are owned by the container user).

7. **Immich database migration corruption**: Pre-existing DB has `migration 1768336661963-AddAssetWidthHeight` recorded as executed but missing from the current v2.4.1 codebase. This causes immich_server to crash loop. Fix: either (a) delete the migration record from the DB, (b) start fresh, or (c) follow the official immich upgrade path from the version that created the migration.

8. **No production `source: git` app**: All 7 apps use `homelab_template`. The git-source pipeline is untested in production.

**Known gaps (documented for future passes):**

1. **No per-service override mechanism**: There's no way to override a specific service's env var or volume from infrastructure.yml for upstream compose files. You'd need to fork the repo or use `homelab_template`.

2. **Override compose only injects Homepage labels**: For `source: git`/`compose_url` apps, the upstream compose must already contain Traefik labels.

3. **OpenCloud existing data migration**: If the old OpenCloud instance had data at `/data/opencloud` owned by the `opencloud` system user, the Docker container runs as UID 1000. Existing files may need `chown -R 1000:1000 /data/opencloud` before the container can write to them. The `opencloud init || true` entrypoint will create a fresh config at the new path if one doesn't exist.

4. **OpenCloud old config not auto-migrated**: The old config at `/home/opencloud/.opencloud/config/opencloud.yaml` is not automatically moved to the new path. The new compose will run `opencloud init` fresh. If preserving the old config is important, it must be manually copied to `/data/opencloud/config/` before deployment.

## Next Pass Candidates

### Pass 9

Goal: close the remaining gaps between the current declarative repo and the desired end-state of easy, reliable, agent-manageable homelab operations.

- Add a canonical agent-facing knowledge layer for the live homelab contract, preferably from generated artifacts or a `llmwiki`-style index that is derived from `infrastructure.yml` rather than maintained separately.
- Reduce or eliminate the remaining manual post-deploy steps by codifying Garage first-start layout/bootstrap, capturing OpenCloud first-run/admin state safely, and defining how Immich external library state is represented or re-applied.
- Add repo-owned backup/reliability planning for the remaining protection gaps: codify Backblaze B2 offsite backup inputs/workflow, document the hardware-dependent local replication boundary, and keep the backup contract aligned with the declarative model.
- Extend validation/tests/docs for any new agent-memory, bootstrap, or backup contract so `make validate` continues to gate drift instead of relying on operator memory.
- Sync `README.md`, `context.md`, `AGENTS.md`, and generated docs once the new operational contract lands.

## Usage

- When a user asks to continue from a given pass, use this file as the source of truth.
- Start from the first `Pending` pass unless the user explicitly asks for a different one.
- Update this file whenever a pass is completed or re-scoped.


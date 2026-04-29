---
title: "Project Wiki"
type: "index"
status: "active"
last_commit: "4e89a0814a3206dd5e6d514d75e15370c12b7dae"
updated_at: "2026-04-29"
page_count: 36
coverage_percent: 59
---

# Project Wiki — git-llm-wiki

Self-hosted wiki: the wiki skill documents its own source code.

## concepts/ (6 pages)

| Page | Status | Source |
|---|---|---|
| [Docker App Route Lock](concepts/docker-app-route-lock.md) | active | ansible/docker_app_routes.py, scripts/update_docker_app_route_lock.py, generated/docker-app-route-lock.json |
| [Infrastructure Helpers](concepts/infrastructure-helpers.md) | active | ansible/infrastructure_helpers.py, ansible/filter_plugins/homelab.py |
| [Pocket ID SSO / OIDC](concepts/pocket-id-oidc.md) | active | ansible/roles/docker-app/templates/apps/pocket-id/docker-compose.yml.j2, ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2, ansible/roles/docker-app/templates/apps/immich/docker-compose.yml.j2, ansible/roles/docker-app/tasks/main.yml, ansible/roles/docker-app/files/setup-pocket-id-clients.py, ansible/roles/docker-app/files/setup-pocket-id-clients.json, ansible/group_vars/all/vars.yml, ansible/group_vars/all/vault.yml |
| [Single Source of Truth](concepts/single-source-of-truth.md) | active | infrastructure.yml |
| [Spec Validation](concepts/spec-validation.md) | active | ansible/infrastructure_spec.py, ansible/validate_infrastructure.py, Makefile, .github/workflows/validate.yml |
| [Validation and CI Contract](concepts/validation-contract.md) | active | Makefile, .github/workflows/validate.yml, ansible/validate_infrastructure.py, scripts/render_homelab_docs.py, tests/__init__.py, tests/conftest.py, tests/test_docker_app_routes.py, tests/test_host_rename_scenarios.py, tests/test_infrastructure_helpers.py, tests/test_infrastructure_spec.py, tests/test_update_docker_app_route_lock.py |

## features/ (20 pages)

| Page | Status | Source |
|---|---|---|
| [Ansible Playbook Orchestration](features/ansible-playbook-orchestration.md) | active | ansible/site.yml, ansible/ansible.cfg, ansible/inventory.yml, ansible/requirements.yml, ansible/plugins/lookup/homelab_vault.py |
| [Common Base Role](features/common-base-role.md) | active | ansible/roles/common/tasks/main.yml |
| [Docker App Role](features/docker-app-role.md) | active | ansible/roles/docker-app/tasks/main.yml, ansible/roles/docker-app/tasks/deploy_app.yml, ansible/roles/docker-app/handlers/main.yml, ansible/roles/docker-app/meta/main.yml, ansible/roles/docker-app/templates/compose.override.homelab.yml.j2, ansible/roles/docker-app/templates/docker-socket-proxy/docker-compose.yml.j2, ansible/roles/docker-app/templates/docker-socket-proxy/firewall.nft.j2, ansible/roles/docker-app/templates/docker-socket-proxy/firewall.service.j2, ansible/roles/docker-app/defaults/main.yml, ansible/roles/docker/defaults/main.yml, ansible/roles/docker/meta/main.yml, ansible/roles/docker/tasks/main.yml |
| [Garage S3 Storage](features/garage.md) | active | ansible/roles/garage/tasks/main.yml, ansible/roles/garage/handlers/main.yml, ansible/roles/garage/templates/garage.toml.j2, ansible/roles/garage/templates/garage.service.j2, ansible/roles/garage/defaults/main.yml |
| [Gitea Git Forge](features/gitea.md) | active | infrastructure.yml, ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/group_vars/all/vars.yml |
| [Homepage Dashboard](features/homepage-dashboard.md) | active | infrastructure.yml, ansible/roles/homepage/tasks/main.yml, ansible/roles/homepage/defaults/main.yml, ansible/roles/homepage/handlers/main.yml, ansible/roles/homepage/meta/main.yml, ansible/roles/homepage/templates/services.yaml.j2, ansible/roles/homepage/templates/docker.yaml.j2, ansible/roles/homepage/templates/bookmarks.yaml.j2, ansible/roles/homepage/templates/settings.yaml.j2, ansible/roles/homepage/templates/widgets.yaml.j2, ansible/roles/homepage/templates/proxmox.yaml.j2, ansible/roles/docker-app/templates/apps/homepage/docker-compose.yml.j2 |
| [Immich Photo Management](features/immich.md) | active | ansible/roles/immich/tasks/main.yml, ansible/roles/immich/defaults/main.yml, ansible/roles/immich/handlers/main.yml, ansible/roles/immich/meta/main.yml, ansible/roles/docker-app/templates/apps/immich/docker-compose.yml.j2 |
| [Inventory Plugin](features/inventory-plugin.md) | active | ansible/plugins/inventory/homelab_infrastructure.py, ansible/inventory.yml |
| [Open WebUI](features/open-webui.md) | active | packages/open-webui/package.yml, packages/open-webui/compose.yml.j2, packages/open-webui/values.yml, packages/open-webui/pre-deploy.yml, packages/open-webui/post-deploy.yml |
| [OpenCloud File Sync](features/opencloud.md) | active | infrastructure.yml, ansible/roles/opencloud/tasks/main.yml, ansible/roles/opencloud/templates/csp.yaml.j2, ansible/roles/opencloud/templates/banned-password-list.txt.j2, ansible/roles/opencloud/defaults/main.yml, ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2, ansible/group_vars/all/vars.yml |
| [Opencode Update Automation](features/opencode-update-automation.md) | active | Makefile, scripts/update_opencode_release.sh, nixos/flake.nix |
| [OpenTofu LXC Provisioning](features/opentofu-provisioning.md) | active | terraform/main.tf, terraform/lxc.tf, terraform/variables.tf, terraform/outputs.tf, terraform/validation.tf, terraform/terraform.tfvars.example |
| [Operator Documentation Artifacts](features/operator-documentation-artifacts.md) | active | README.md, services.md, storage.md, wiki/vault-secrets.md, scripts/render_homelab_docs.py, generated/dns-proxy-map.json, generated/host-inventory.json, generated/mount-storage-map.json, generated/operator-runbook.md, generated/service-catalog.json, generated/service-catalog.md |
| [Proxmox Host Configuration](features/proxmox-host.md) | active | ansible/roles/proxmox-host/tasks/main.yml, ansible/roles/proxmox-host/handlers/main.yml, ansible/roles/proxmox-host/defaults/main.yml, ansible/roles/proxmox-host/templates/lxc-static-arp.sh.j2, ansible/roles/proxmox-host/templates/lxc-static-arp.service.j2 |
| [Samba File Server](features/samba.md) | active | ansible/roles/samba/tasks/main.yml, ansible/roles/samba/handlers/main.yml, ansible/roles/samba/templates/smb.conf.j2, ansible/roles/samba/defaults/main.yml |
| [Sanoid ZFS Snapshots](features/sanoid.md) | active | ansible/roles/sanoid/tasks/main.yml, ansible/roles/sanoid/handlers/main.yml, ansible/roles/sanoid/templates/sanoid.conf.j2, ansible/roles/sanoid/defaults/main.yml |
| [Tailscale Subnet Router](features/tailscale.md) | active | ansible/roles/tailscale/tasks/main.yml, ansible/roles/tailscale/defaults/main.yml, ansible/roles/tailscale/handlers/main.yml, ansible/roles/tailscale/meta/main.yml, ansible/roles/tailscale/templates/ethtool-gro.j2, ansible/requirements.yml, terraform/tailscale-tun.tf, infrastructure.yml |
| [Technitium DNS](features/technitium-dns.md) | active | ansible/roles/technitium/tasks/main.yml, ansible/roles/technitium/defaults/main.yml, ansible/roles/technitium/handlers/main.yml, ansible/roles/technitium/meta/main.yml, ansible/roles/technitium/templates/proxy_aliases.j2, ansible/roles/docker-app/templates/apps/technitium/docker-compose.yml.j2 |
| [Traefik Reverse Proxy](features/traefik-proxy.md) | active | ansible/roles/traefik/tasks/main.yml, ansible/roles/traefik/handlers/main.yml, ansible/roles/traefik/meta/main.yml, ansible/roles/traefik/templates/traefik.yml.j2, ansible/roles/traefik/templates/dynamic.yml.j2, ansible/roles/traefik/templates/homelab-routed-guest-route.service.j2, ansible/roles/traefik/defaults/main.yml, ansible/roles/docker-app/templates/apps/traefik/docker-compose.yml.j2 |
| [Vault Secrets Management](features/vault-secrets.md) | active | packages/vault/package.yml, packages/vault/compose.yml.j2, packages/vault/pre-deploy.yml, packages/vault/post-deploy.yml, packages/vault/files/vault-unseal.service, packages/vault/vault.hcl, scripts/setup_vault_bootstrap.py, scripts/migrate_secrets_to_vault.py, ansible/plugins/lookup/homelab_vault.py, ansible/group_vars/all/vars.yml, ansible/group_vars/all/vault_paths.yml |

## flows/ (2 pages)

| Page | Status | Source |
|---|---|---|
| [End-to-End Deploy Flow](flows/deploy-flow.md) | active | Makefile, ansible/site.yml, terraform/main.tf, terraform/lxc.tf, packages/vault/post-deploy.yml |
| [Docker App Onboarding Flow](flows/docker-app-onboarding.md) | active | infrastructure.yml, ansible/roles/docker-app/tasks/deploy_app.yml, ansible/roles/docker-app/tasks/main.yml, ansible/roles/proxmox-host/tasks/main.yml, ansible/package_apps.py, scripts/update_docker_app_route_lock.py, Makefile |

## entities/ (1 pages)

| Page | Status | Source |
|---|---|---|
| [Infrastructure Spec Entity](entities/infrastructure-spec.md) | active | infrastructure.yml, ansible/infrastructure_spec.py |

## bugs/ (6 pages)

| Page | Status | Source |
|---|---|---|
| [Homepage OpenChamber Card Name and Proxmox Stats](bugs/homepage-openchamber-card-stats.md) | active | infrastructure.yml, ansible/roles/homepage/templates/services.yaml.j2, tests/test_rendered_templates.py |
| [Validation Normalization, Dynamic Proxmox Resolution, and Route Discovery Hardening](bugs/normalization-and-hardening.md) | active | ansible/infrastructure_spec.py, ansible/infrastructure_helpers.py, ansible/filter_plugins/homelab.py, ansible/docker_app_routes.py, ansible/plugins/inventory/homelab_infrastructure.py, ansible/roles/homepage/templates/services.yaml.j2, ansible/roles/homepage/templates/proxmox.yaml.j2, ansible/roles/traefik/tasks/main.yml, ansible/roles/traefik/templates/homelab-routed-guest-route.service.j2, scripts/render_homelab_docs.py, scripts/update_docker_app_route_lock.py |
| [Open WebUI SQLite Data Loss](bugs/open-webui-sqlite-data-loss.md) | active | packages/open-webui/compose.yml.j2, packages/open-webui/pre-deploy.yml, packages/open-webui/post-deploy.yml |
| [Proxmox OIDC Auth Failure Troubleshooting Guide](bugs/proxmox-oidc-auth-troubleshooting.md) | active | ansible/roles/proxmox-host/tasks/main.yml |
| [Routed Subnet Deploy Failures During Package Rollout](bugs/routed-subnet-deploy-failures.md) | active | ansible/roles/docker-app/tasks/main.yml, ansible/roles/proxmox-host/tasks/main.yml, packages/circles-proxy/package.yml |
| [Traefik 500 Error When Proxying to Proxmox HTTPS Backend After IP Change](bugs/traefik-proxmox-tls-backend.md) | archived | ansible/roles/traefik/templates/dynamic.yml.j2, ansible/roles/traefik/tasks/main.yml, ansible/roles/traefik/files/proxmox-ca.crt |

## notes/ (1 pages)

| Page | Status | Source |
|---|---|---|
| [Gitea + Repo Operational State (2026-04-19)](notes/gitea-repo-operational-state-2026-04-19.md) | active | ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/group_vars/all/vars.yml, ansible/group_vars/all/vault.yml |

## Not Yet Covered

- `ansible/roles/docker-app/tasks/deploy_package.yml` (52 lines)
- `ansible/roles/gitea/tasks/main.yml` (24 lines)
- `ansible/roles/nixos/handlers/main.yml` (9 lines)
- `ansible/roles/nixos/tasks/main.yml` (48 lines)
- `ansible/roles/nixos/templates/configuration.nix.j2` (31 lines)
- `ansible/roles/proxmox-host/templates/pocket-id-backup.service.j2` (9 lines)
- `ansible/roles/proxmox-host/templates/pocket-id-backup.sh.j2` (21 lines)
- `ansible/roles/proxmox-host/templates/pocket-id-backup.timer.j2` (9 lines)
- `generated/network.json` (14 lines)
- `generated/package-catalog.json` (400 lines)
- `generated/package-catalog.md` (20 lines)
- `justfile` (22 lines)
- `nixos/flake.lock` (246 lines)
- `nixos/home/coder.nix` (44 lines)
- `nixos/hosts/nixos/default.nix` (103 lines)
- `nixos/modules/dev/apps.nix` (12 lines)
- `nixos/modules/dev/base.nix` (42 lines)
- `nixos/modules/dev/gui.nix` (20 lines)
- `nixos/modules/dev/playwright.nix` (15 lines)
- `nixos/modules/proxmox-image.nix` (26 lines)
- `nixos/modules/services/openchamber.nix` (33 lines)
- `nixos/modules/services/windsurf-api.nix` (48 lines)
- `packages/actual-budget/compose.yml.j2` (29 lines)
- `packages/actual-budget/package.yml` (29 lines)
- `packages/actual-budget/values.yml` (1 lines)
- `packages/bifrost/compose.yml.j2` (35 lines)
- `packages/bifrost/package.yml` (23 lines)
- `packages/bifrost/pre-deploy.yml` (20 lines)
- `packages/bifrost/values.yml` (1 lines)
- `packages/circles-proxy/pre-deploy.yml` (20 lines)
- `packages/circles-proxy/values.yml` (1 lines)
- `packages/gitea/compose.yml.j2` (102 lines)
- `packages/gitea/package.yml` (35 lines)
- `packages/gitea/post-deploy.yml` (42 lines)
- `packages/gitea/values.yml` (1 lines)
- `packages/homepage/compose.yml.j2` (41 lines)
- `packages/homepage/package.yml` (25 lines)
- `packages/homepage/values.yml` (1 lines)
- `packages/immich/compose.yml.j2` (77 lines)
- `packages/immich/immich-config.json.j2` (15 lines)
- `packages/immich/package.yml` (34 lines)
- `packages/immich/pre-deploy.yml` (12 lines)
- `packages/immich/values.yml` (2 lines)
- `packages/oauth2-proxy/compose.yml.j2` (42 lines)
- `packages/oauth2-proxy/package.yml` (27 lines)
- `packages/oauth2-proxy/pre-deploy.yml` (10 lines)
- `packages/oauth2-proxy/values.yml` (1 lines)
- `packages/opencloud/compose.yml.j2` (52 lines)
- `packages/opencloud/package.yml` (36 lines)
- `packages/opencloud/values.yml` (1 lines)
- `packages/pocket-id/compose.yml.j2` (26 lines)
- `packages/pocket-id/files/setup-pocket-id-clients.json.j2` (3 lines)
- `packages/pocket-id/files/setup-pocket-id-clients.py` (233 lines)
- `packages/pocket-id/package.yml` (22 lines)
- `packages/pocket-id/post-deploy.yml` (109 lines)
- `packages/pocket-id/values.yml` (1 lines)
- `packages/sure/compose.yml.j2` (96 lines)
- `packages/sure/package.yml` (38 lines)
- `packages/sure/values.yml` (3 lines)
- `packages/technitium/compose.yml.j2` (27 lines)
- `packages/technitium/package.yml` (23 lines)
- `packages/technitium/values.yml` (1 lines)
- `packages/traefik/compose.yml.j2` (17 lines)
- `packages/traefik/package.yml` (21 lines)
- `packages/traefik/values.yml` (1 lines)
- `packages/vault/values.yml` (1 lines)
- `pyproject.toml` (24 lines)
- `scripts/generate_network_config.py` (58 lines)
- `scripts/import_nixos_proxmox_template.sh` (138 lines)
- `temp/proxmox-nixos-vm/checklist.md` (202 lines)
- `temp/proxmox-nixos-vm/commands.md` (76 lines)
- `temp/proxmox-nixos-vm/README.md` (38 lines)
- `terraform/vm.tf` (117 lines)
- `tests/test_docker_app_role.py` (23 lines)
- `tests/test_inventory_contract.py` (69 lines)
- `tests/test_render_homelab_docs.py` (118 lines)
- `uv.lock` (227 lines)
- `wiki/AGENTS.md` (66 lines)
- `wiki/context.md` (136 lines)
- `wiki/gitea-setup.md` (241 lines)
- `wiki/hardware.md` (43 lines)
- `wiki/internal-ca-trust.md` (96 lines)
- `wiki/nas-setup.md` (211 lines)
- `wiki/PASS_PLAN.md` (195 lines)
- `wiki/pocket-id-sso-setup.md` (181 lines)
- `wiki/proxmox-sso-pocket-id.md` (148 lines)

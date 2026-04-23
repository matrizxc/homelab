---
title: "Project Wiki"
type: "index"
status: "active"
last_commit: "f9796233f7f9337fe90f6c27c6785f463c2eb238"
updated_at: "2026-04-21"
page_count: 28
coverage_percent: 82
---

# Project Wiki — git-llm-wiki

Self-hosted wiki: the wiki skill documents its own source code.

## bugs/ (1 page)

| Page | Status | Source |
|---|---|---|
| [Validation Normalization and Hardening](bugs/normalization-and-hardening.md) | active | ansible/infrastructure_spec.py, ansible/infrastructure_helpers.py, ansible/filter_plugins/homelab.py, ansible/docker_app_routes.py, ansible/plugins/inventory/homelab_infrastructure.py, ansible/roles/homepage/templates/services.yaml.j2, ansible/roles/homepage/templates/proxmox.yaml.j2, ansible/roles/traefik/tasks/main.yml, ansible/roles/traefik/templates/homelab-routed-guest-route.service.j2, scripts/render_homelab_docs.py, scripts/update_docker_app_route_lock.py |

## concepts/ (6 pages)

| Page | Status | Source |
|---|---|---|
| [Docker App Route Lock](concepts/docker-app-route-lock.md) | active | ansible/docker_app_routes.py, scripts/update_docker_app_route_lock.py, generated/docker-app-route-lock.json |
| [Infrastructure Helpers](concepts/infrastructure-helpers.md) | active | ansible/infrastructure_helpers.py, ansible/filter_plugins/homelab.py |
| [Pocket ID SSO / OIDC](concepts/pocket-id-oidc.md) | active | ansible/roles/docker-app/templates/apps/pocket-id/docker-compose.yml.j2, ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2, ansible/group_vars/all/vars.yml, ansible/group_vars/all/vault.yml |
| [Single Source of Truth](concepts/single-source-of-truth.md) | active | infrastructure.yml |
| [Spec Validation](concepts/spec-validation.md) | active | ansible/infrastructure_spec.py, ansible/validate_infrastructure.py, Makefile, .github/workflows/validate.yml |
| [Validation and CI Contract](concepts/validation-contract.md) | active | Makefile, .github/workflows/validate.yml, ansible/validate_infrastructure.py, scripts/render_homelab_docs.py, tests/__init__.py, tests/conftest.py, tests/test_docker_app_routes.py, tests/test_host_rename_scenarios.py, tests/test_infrastructure_helpers.py, tests/test_infrastructure_spec.py, tests/test_update_docker_app_route_lock.py |

## features/ (16 pages)

| Page | Status | Source |
|---|---|---|
| [Ansible Playbook Orchestration](features/ansible-playbook-orchestration.md) | active | ansible/site.yml, ansible/ansible.cfg, ansible/inventory.yml, ansible/requirements.yml |
| [Common Base Role](features/common-base-role.md) | active | ansible/roles/common/tasks/main.yml |
| [Docker App Role](features/docker-app-role.md) | active | ansible/roles/docker-app/tasks/main.yml, ansible/roles/docker-app/tasks/deploy_app.yml, ansible/roles/docker-app/handlers/main.yml, ansible/roles/docker-app/meta/main.yml, ansible/roles/docker-app/templates/compose.override.homelab.yml.j2, ansible/roles/docker-app/templates/docker-socket-proxy/docker-compose.yml.j2, ansible/roles/docker-app/templates/docker-socket-proxy/firewall.nft.j2, ansible/roles/docker-app/templates/docker-socket-proxy/firewall.service.j2, ansible/roles/docker-app/defaults/main.yml, ansible/roles/docker/defaults/main.yml, ansible/roles/docker/meta/main.yml, ansible/roles/docker/tasks/main.yml |
| [Garage S3 Storage](features/garage.md) | active | ansible/roles/garage/tasks/main.yml, ansible/roles/garage/handlers/main.yml, ansible/roles/garage/templates/garage.toml.j2, ansible/roles/garage/templates/garage.service.j2, ansible/roles/garage/defaults/main.yml |
| [Gitea Git Forge](features/gitea.md) | active | infrastructure.yml, ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/group_vars/all/vars.yml |
| [Homepage Dashboard](features/homepage-dashboard.md) | active | infrastructure.yml, ansible/roles/homepage/tasks/main.yml, ansible/roles/homepage/defaults/main.yml, ansible/roles/homepage/handlers/main.yml, ansible/roles/homepage/meta/main.yml, ansible/roles/homepage/templates/services.yaml.j2, ansible/roles/homepage/templates/docker.yaml.j2, ansible/roles/homepage/templates/bookmarks.yaml.j2, ansible/roles/homepage/templates/settings.yaml.j2, ansible/roles/homepage/templates/widgets.yaml.j2, ansible/roles/homepage/templates/proxmox.yaml.j2, ansible/roles/docker-app/templates/apps/homepage/docker-compose.yml.j2 |
| [Immich Photo Management](features/immich.md) | active | ansible/roles/immich/tasks/main.yml, ansible/roles/immich/defaults/main.yml, ansible/roles/immich/handlers/main.yml, ansible/roles/immich/meta/main.yml, ansible/roles/docker-app/templates/apps/immich/docker-compose.yml.j2 |
| [Inventory Plugin](features/inventory-plugin.md) | active | ansible/plugins/inventory/homelab_infrastructure.py, ansible/inventory.yml |
| [OpenCloud File Sync](features/opencloud.md) | active | infrastructure.yml, ansible/roles/opencloud/tasks/main.yml, ansible/roles/opencloud/templates/csp.yaml.j2, ansible/roles/opencloud/templates/banned-password-list.txt.j2, ansible/roles/opencloud/defaults/main.yml, ansible/roles/docker-app/templates/apps/opencloud/docker-compose.yml.j2, ansible/group_vars/all/vars.yml |
| [OpenTofu LXC Provisioning](features/opentofu-provisioning.md) | active | terraform/main.tf, terraform/lxc.tf, terraform/variables.tf, terraform/outputs.tf, terraform/validation.tf, terraform/terraform.tfvars.example |
| [Operator Documentation Artifacts](features/operator-documentation-artifacts.md) | active | README.md, services.md, storage.md, scripts/render_homelab_docs.py, generated/dns-proxy-map.json, generated/host-inventory.json, generated/mount-storage-map.json, generated/operator-runbook.md, generated/service-catalog.json, generated/service-catalog.md |
| [Proxmox Host Configuration](features/proxmox-host.md) | active | ansible/roles/proxmox-host/tasks/main.yml, ansible/roles/proxmox-host/handlers/main.yml, ansible/roles/proxmox-host/defaults/main.yml, ansible/roles/proxmox-host/templates/lxc-static-arp.sh.j2, ansible/roles/proxmox-host/templates/lxc-static-arp.service.j2 |
| [Samba File Server](features/samba.md) | active | ansible/roles/samba/tasks/main.yml, ansible/roles/samba/handlers/main.yml, ansible/roles/samba/templates/smb.conf.j2, ansible/roles/samba/defaults/main.yml |
| [Sanoid ZFS Snapshots](features/sanoid.md) | active | ansible/roles/sanoid/tasks/main.yml, ansible/roles/sanoid/handlers/main.yml, ansible/roles/sanoid/templates/sanoid.conf.j2, ansible/roles/sanoid/defaults/main.yml |
| [Tailscale Subnet Router](features/tailscale.md) | active | ansible/roles/tailscale/tasks/main.yml, ansible/roles/tailscale/defaults/main.yml, ansible/roles/tailscale/handlers/main.yml, ansible/roles/tailscale/meta/main.yml, ansible/roles/tailscale/templates/ethtool-gro.j2, ansible/requirements.yml |
| [Technitium DNS](features/technitium-dns.md) | active | ansible/roles/technitium/tasks/main.yml, ansible/roles/technitium/defaults/main.yml, ansible/roles/technitium/handlers/main.yml, ansible/roles/technitium/meta/main.yml, ansible/roles/technitium/templates/proxy_aliases.j2, ansible/roles/docker-app/templates/apps/technitium/docker-compose.yml.j2 |
| [Traefik Reverse Proxy](features/traefik-proxy.md) | active | ansible/roles/traefik/tasks/main.yml, ansible/roles/traefik/handlers/main.yml, ansible/roles/traefik/meta/main.yml, ansible/roles/traefik/templates/traefik.yml.j2, ansible/roles/traefik/templates/dynamic.yml.j2, ansible/roles/traefik/defaults/main.yml, ansible/roles/docker-app/templates/apps/traefik/docker-compose.yml.j2 |

## flows/ (2 pages)

| Page | Status | Source |
|---|---|---|
| [End-to-End Deploy Flow](flows/deploy-flow.md) | active | Makefile, ansible/site.yml, terraform/main.tf, terraform/lxc.tf |
| [Docker App Onboarding Flow](flows/docker-app-onboarding.md) | active | infrastructure.yml, ansible/roles/docker-app/tasks/deploy_app.yml, scripts/update_docker_app_route_lock.py, Makefile |

## entities/ (1 pages)

| Page | Status | Source |
|---|---|---|
| [Infrastructure Spec Entity](entities/infrastructure-spec.md) | active | infrastructure.yml, ansible/infrastructure_spec.py |

## notes/ (1 pages)

| Page | Status | Source |
|---|---|---|
| [Gitea + Repo Operational State (2026-04-19)](notes/gitea-repo-operational-state-2026-04-19.md) | active | ansible/roles/docker-app/templates/apps/gitea/docker-compose.yml.j2, ansible/group_vars/all/vars.yml, ansible/group_vars/all/vault.yml |

## Not Yet Covered

- `nixos/flake.lock` (227 lines)
- `nixos/flake.nix` (50 lines)
- `nixos/home/coder.nix` (27 lines)
- `nixos/hosts/nixos/default.nix` (56 lines)
- `nixos/modules/dev/apps.nix` (11 lines)
- `nixos/modules/dev/base.nix` (42 lines)
- `nixos/modules/dev/gui.nix` (15 lines)
- `nixos/modules/dev/playwright.nix` (15 lines)
- `nixos/modules/proxmox-image.nix` (26 lines)
- `scripts/import_nixos_proxmox_template.sh` (122 lines)
- `temp/proxmox-nixos-vm/checklist.md` (202 lines)
- `temp/proxmox-nixos-vm/commands.md` (76 lines)
- `temp/proxmox-nixos-vm/README.md` (38 lines)
- `terraform/vm.tf` (113 lines)
- `tests/test_inventory_contract.py` (69 lines)
- `wiki/AGENTS.md` (56 lines)
- `wiki/context.md` (122 lines)
- `wiki/gitea-setup.md` (119 lines)
- `wiki/hardware.md` (43 lines)
- `wiki/internal-ca-trust.md` (96 lines)
- `wiki/nas-setup.md` (211 lines)
- `wiki/PASS_PLAN.md` (203 lines)
- `wiki/pocket-id-sso-setup.md` (158 lines)
- `wiki/proxmox-sso-pocket-id.md` (117 lines)

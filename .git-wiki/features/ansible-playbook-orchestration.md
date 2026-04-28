---
title: Ansible Playbook Orchestration
type: feature
status: active
updated_at: "2026-04-19"
page_id: feature-ansible-playbook-orchestration
source_paths:
  - ansible/site.yml
  - ansible/ansible.cfg
  - ansible/inventory.yml
  - ansible/requirements.yml
related:
  - page: features/inventory-plugin.md
    relation: uses
  - page: features/docker-app-role.md
    relation: orchestrates
  - page: flows/deploy-flow.md
    relation: step-in
tags: [ansible, playbook, orchestration]
quality_score: "0.9"
---

# Ansible Playbook Orchestration

The master playbook `site.yml` orchestrates all role execution in a two-phase structure: pre-Docker roles (samba, garage, opencloud, common, etc.) run first, then the docker-app role deploys compose projects, then post-Docker roles (technitium) run after containers are live.

## Key Details

**Play structure** (`ansible/site.yml`):
1. **Proxmox host play** — targets `proxmox_host` group, applies `homelab_roles` (proxmox-host, sanoid)
2. **LXC play** — targets `lxc` group, runs:
   - `common` role (if `homelab_common` is true)
   - Pre-docker roles (all roles NOT in `docker_app_post_roles`)
   - `docker-app` role (if host has `docker_app` entries)
   - Post-docker roles (roles listed in `docker_app_post_roles`)

**Tag-based targeting**: Each host gets `homelab_host_tag` (hostname for LXCs, `host` for proxmox_host). Roles add their own tag. Selective runs: `--tags samba`, `--tags infra`, `--tags docker-app`, `--tags tailscale`.

**Post-docker roles**: `docker_app_post_roles` in `group_vars/all/vars.yml:19` lists `[technitium]` — the DNS role must run after containers are up so it can query their published ports.

**Inventory source** (`ansible/inventory.yml`): Points to the `homelab_infrastructure` plugin, which builds inventory from `infrastructure.yml`.

**Ansible config** (`ansible/ansible.cfg`): Vault password file configured, callback plugins.

**Dependencies** (`ansible/requirements.yml`): Ansible Galaxy collections (e.g., `community.general`).

## Source References

- [site.yml](../../ansible/site.yml) — master playbook
- [inventory.yml](../../ansible/inventory.yml) — inventory source
- [ansible.cfg](../../ansible/ansible.cfg) — Ansible configuration
- [requirements.yml](../../ansible/requirements.yml) — Galaxy collections

## See Also

- [Inventory Plugin](../features/inventory-plugin.md) — how hosts are discovered
- [Docker App Role](../features/docker-app-role.md) — Docker Compose deployment
- [Deploy Flow](../flows/deploy-flow.md) — full deployment sequence
- [Homepage Dashboard](../features/homepage-dashboard.md) — post-Docker role that renders infra UI config
- [Common Base Role](../features/common-base-role.md) — base package hardening for LXC hosts
- [Tailscale Subnet Router](../features/tailscale.md) — network VPN role

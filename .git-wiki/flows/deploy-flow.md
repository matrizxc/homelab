---
title: End-to-End Deploy Flow
type: flow
status: active
updated_at: "2026-04-29"
page_id: flow-deploy-flow
source_paths:
  - Makefile
  - ansible/site.yml
  - terraform/main.tf
  - terraform/lxc.tf
  - packages/vault/post-deploy.yml
related:
  - page: concepts/spec-validation.md
    relation: precedes
  - page: features/opentofu-provisioning.md
    relation: step
  - page: features/ansible-playbook-orchestration.md
    relation: step
  - page: concepts/validation-contract.md
    relation: validates
tags: [flow, deploy, operations]
quality_score: "0.98"
---

# End-to-End Deploy Flow

The deploy flow takes changes from `infrastructure.yml` to running services in two stages: provision (OpenTofu) then configure (Ansible). Validation runs before both.

## Steps

1. **Validate** — `make validate`
   - Python tests, spec validator, route-lock freshness, generated-docs freshness, `tofu validate`, Ansible inventory graph, playbook syntax check
   - This is the gate: nothing should deploy if validation fails

2. **Refresh generated artifacts** (if spec changed)
   - `make route-lock` — regenerate `generated/docker-app-route-lock.json`
   - `make docs` — regenerate JSON/Markdown operator docs

3. **Provision LXCs** — `cd terraform && tofu apply`
   - OpenTofu reads `infrastructure.yml` via `yamldecode`
   - Creates/updates LXC containers with correct IPs, VMIDs, mounts, tags
   - Outputs IP and VMID maps

4. **Configure services** — `cd ansible && ansible-playbook -i inventory.yml site.yml`
   - Inventory plugin builds hosts from `infrastructure.yml` + route lock
   - Proxmox host play: ZFS datasets, bind mounts, ACLs, ARP, SSH keys
   - LXC play (pre-Docker): [Common Base Role](../features/common-base-role.md), samba, [Garage](../features/garage.md), opencloud roles
    - LXC play (docker-app): Docker Engine + socket proxy + compose projects
    - LXC play (post-Docker): technitium DNS records
   - The Vault package bootstraps KV v2, writes scoped tokens, and enables local auto-unseal as part of its post-deploy hook.

5. **Verify** — check Homepage dashboard, DNS resolution, service URLs

## Selective Deployment

```
ansible-playbook site.yml --tags host       # Proxmox only
ansible-playbook site.yml --tags samba      # Samba only
ansible-playbook site.yml --tags infra      # DNS + Homepage + Traefik
ansible-playbook site.yml --tags docker-app # All compose projects
```

When remote access depends on the Tailscale subnet router, prefer an Ansible configure run that excludes the Tailscale LXC:

```bash
cd ansible && ansible-playbook -i inventory.yml site.yml --limit 'all:!tailscale'
```

Run Tailscale only when intentionally changing that node:

```bash
cd ansible && ansible-playbook -i inventory.yml site.yml --limit tailscale --tags tailscale
```

The `--limit` guard is stronger than tags alone because it prevents targeting and fact gathering for the Tailscale host.

## Source References

- [Makefile](../../Makefile) — validation and doc generation targets
- [site.yml](../../ansible/site.yml) — Ansible playbook
- [lxc.tf](../../terraform/lxc.tf) — LXC definitions

## See Also

- [Spec Validation](../concepts/spec-validation.md) — step 1 details
- [Validation and CI Contract](../concepts/validation-contract.md) — full gate breakdown and test suite scope
- [OpenTofu Provisioning](../features/opentofu-provisioning.md) — step 3
- [Playbook Orchestration](../features/ansible-playbook-orchestration.md) — step 4
- [Docker App Onboarding](../flows/docker-app-onboarding.md) — adding new services
- [Homepage Dashboard](../features/homepage-dashboard.md) — primary post-deploy verification target
- [Garage](../features/garage.md) — one of the pre-Docker role workloads
- [Vault Secrets Management](../features/vault-secrets.md) — secret store bootstrap during the docker-app phase

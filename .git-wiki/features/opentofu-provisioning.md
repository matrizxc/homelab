---
title: OpenTofu LXC Provisioning
type: feature
status: active
updated_at: "2026-05-16"
page_id: feature-opentofu-provisioning
source_paths:
  - terraform/main.tf
  - terraform/lxc.tf
  - terraform/variables.tf
  - terraform/outputs.tf
  - terraform/validation.tf
  - terraform/terraform.tfvars.example
related:
  - page: concepts/single-source-of-truth.md
    relation: consumes
  - page: entities/infrastructure-spec.md
    relation: reads
  - page: flows/deploy-flow.md
    relation: step-in
tags: [terraform, opentofu, lxc, provisioning]
quality_score: "0.9"
---

# OpenTofu LXC Provisioning

OpenTofu provisions Debian 13 LXCs on Proxmox VE, driven entirely by `infrastructure.yml`. Every LXC's VMID, IP, RAM, cores, disk, mounts, and tags come from the spec — no Terraform variables are used for host configuration.

## Key Details

**Provider** (`terraform/main.tf`): Uses `bpg/proxmox` provider, authenticates via `root@pam` with password. SSH agent enabled for Proxmox host access. TLS validation is dynamic: disabled when the endpoint is an IP address (bootstrap-safe), enabled when using a Traefik-routed domain.

**Endpoint resolution** (`terraform/main.tf`): The Proxmox API endpoint is resolved in priority order:
1. `var.proxmox_endpoint` — explicit override
2. `var.public_domain` — Traefik-routed domain with valid TLS (`https://pve.<public_domain>`)
3. `local.proxmox_ip` from `infrastructure.yml` — direct IP connection (`https://<hosts.pve.ip>:8006`), used when DNS/infra is down

**Single source of truth**: `locals { infrastructure = yamldecode(file("${path.module}/../infrastructure.yml")) }` at `main.tf:29`. All LXC resources read from this local, including the Proxmox host IP for fallback endpoint resolution.

**LXC resource** (`terraform/lxc.tf`): Single `proxmox_virtual_environment_container.lxc` resource with `for_each = local.lxc_hosts`. Filters to hosts with a `vmid` and static IP. Each container gets:
- Debian 13 template (auto-downloaded via `proxmox_download_file.debian_13`)
- Static IP from spec with subnet prefix and gateway
- DNS servers: infra host gets `1.1.1.1, 8.8.8.8` (no loop to itself); others get `dns_server + 1.1.1.1`
- Mount points from spec's `mounts` list (host path → LXC path)
- Unprivileged flag from `privileged` (inverted: `unprivileged = !privileged`)
- Swap defaults to `min(1024, max(256, ram/2))`

**State preservation** (`terraform/lxc.tf`): `moved` blocks preserve older resource addresses during refactors, including the `bifrost` → `ai` host rename.

**State reconciliation workflow**: If a declared static-IP guest already exists in Proxmox but is missing from OpenTofu state, import it before planning. The current reconciliation set is:
- `proxmox_virtual_environment_container.lxc["tailscale"]` ← `pve/100`
- `proxmox_virtual_environment_container.lxc["ai"]` ← `pve/116`
- `proxmox_virtual_environment_container.lxc["sure"]` ← `pve/118`

Guests removed from `infrastructure.yml` (e.g. `actual-budget`, `proxmox-tailscale`) should first be removed from Terraform state with `tofu state rm` before being retired in Proxmox. See the README for the full decommissioning pattern.

Run `tofu apply` after those imports so derived resources such as the Tailscale TUN passthrough converge cleanly.

**Inputs** (`terraform/variables.tf`): `proxmox_endpoint` (optional override), `public_domain` (optional, for Traefik-routed TLS), `proxmox_password` (sensitive), and `node_name`. All host data comes from `infrastructure.yml`.

**Validation note** (`terraform/validation.tf`): Terraform intentionally delegates canonical model validation to `ansible/validate_infrastructure.py`; Terraform consumes the already-validated model.

**Operator input template** (`terraform/terraform.tfvars.example`): Documents the endpoint priority order and reminds operators not to commit real `terraform.tfvars`.

**Outputs** (`terraform/outputs.tf`): Maps of LXC IPs and VMIDs keyed by hostname, plus backward-compatible individual outputs.

## Source References

- [main.tf](../../terraform/main.tf) — provider and locals
- [lxc.tf](../../terraform/lxc.tf) — LXC resource definitions
- [variables.tf](../../terraform/variables.tf) — input variables
- [outputs.tf](../../terraform/outputs.tf) — output values

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — the spec that drives provisioning
- [Infrastructure Spec Entity](../entities/infrastructure-spec.md) — host data schema
- [Deploy Flow](../flows/deploy-flow.md) — `tofu apply` is step 1

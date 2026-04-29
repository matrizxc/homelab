# Homelab Operator Notes

This repo is designed so an agent can manage the homelab from one canonical model.

## Authoritative Inputs

- `infrastructure.yml` is the infrastructure source of truth for hosts, services, ports, mounts, package assignments, and Homepage bookmarks.
- `packages/` is the app package catalog. Each package declares source, SSO mode, secrets, persistence, values, and Compose templates.
- `PASS_PLAN.md` is the canonical phased roadmap; when a user says “continue from pass N”, start there instead of re-deriving the plan.
- `ansible/infrastructure_spec.py` is the canonical validator for that model.
- `ansible/infrastructure_helpers.py` is the canonical helper layer for service URLs, proxy hostnames, DNS alias targets, Homepage bookmark resolution, and current-host service/mount access.
- Service-specific roles and package Compose templates resolve host-local spec data from `inventory_hostname`; do not reintroduce fixed host-name lookups like `hosts.infra` into those consumers.
- Role-specific templates and runtime logic live under `ansible/roles/`; Compose definitions for packaged apps live under `packages/<name>/`.

## Validation Workflow

Run `make validate` before `tofu plan`, `tofu apply`, or `ansible-playbook`.

`make validate` performs:
- canonical infrastructure validation
- generated-doc freshness checks
- `tofu validate`
- Ansible inventory rendering
- Ansible playbook syntax validation

GitHub Actions enforces the same contract via [.github/workflows/validate.yml](../.github/workflows/validate.yml). The workflow prepares CI-safe placeholder vault inputs, runs `tofu init -backend=false`, and then executes `make validate`.

If only docs changed, run `make docs` to regenerate `generated/`.

## Deploy Workflow

- Provision/update infrastructure: `cd terraform && tofu plan && tofu apply`
- Configure services: `cd ansible && ansible-playbook -i inventory.yml site.yml`
- Keep the Tailscale access path up during routine Ansible runs: `cd ansible && ansible-playbook -i inventory.yml site.yml --limit 'all:!tailscale'`
- Only target the Tailscale LXC intentionally, for example: `cd ansible && ansible-playbook -i inventory.yml site.yml --limit tailscale --tags tailscale`
- Target a subset with tags when needed, for example `--tags samba`, `--tags infra`, or `--tags docker-app`
- Prefer `--limit 'all:!tailscale'` over tags alone when avoiding Tailscale disruption, because `--limit` keeps Ansible from targeting or gathering facts on that LXC.

## Rollback And Debug

- Render the inventory graph: `cd ansible && ansible-inventory -i inventory.yml --graph`
- Re-run only post-Docker API roles with tags, for example `cd ansible && ansible-playbook -i inventory.yml site.yml --tags technitium`
- Inspect package apps on a host with `docker compose ps` from `/opt/<app-name>`
- Inspect service state with `systemctl status <service>` for non-Docker services
- If Docker hosts on `192.168.2.0/24` fail with `Error: Nexthop has invalid gateway` while applying static routes, the role is trying to route a subnet through an off-link gateway. Hosts already inside a routed subnet must not add a route to that same subnet via the Proxmox LAN IP.
- If the Proxmox host role reports `nodes/pve/lxc/<vmid>.conf does not exist`, the spec contains an LXC that has not been provisioned yet. Run `tofu apply` to create it, or let SSH key injection skip unprovisioned VMIDs during bootstrap runs.
- Package `secrets:` entries are strict non-empty requirements. Do not list derived or auto-discovered optional env vars there; keep them in `env`/host overrides only if the application can run with an empty value.
- Avoid printing remote `.env` files or secret-bearing grep output. If cookies or tokens are exposed during troubleshooting, rotate them in Vault/Ansible Vault before relying on the service.
- If route or bookmark output looks wrong, inspect `ansible/infrastructure_helpers.py` before patching individual templates
- Prefer the current-host helper filters before adding new `infrastructure_config.hosts[inventory_hostname]...` chains in roles or templates
- If a service-specific role breaks after a host rename, check for a remaining hardcoded `infrastructure_config.hosts.<name>` lookup before changing the spec
- Rebuild docs after spec changes with `make docs`

## Generated State

Generated operator and agent artifacts live under `generated/`:
- `service-catalog.json`
- `host-inventory.json`
- `dns-proxy-map.json`
- `mount-storage-map.json`
- `package-catalog.json`
- `service-catalog.md`
- `package-catalog.md`
- `operator-runbook.md`

These files are derived from `infrastructure.yml` and `packages/` and should not be edited manually.

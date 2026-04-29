---
title: Routed Subnet Deploy Failures During Package Rollout
type: bug
status: active
updated_at: "2026-04-29"
page_id: bug-routed-subnet-deploy-failures
source_paths:
  - ansible/roles/docker-app/tasks/main.yml
  - ansible/roles/proxmox-host/tasks/main.yml
  - packages/circles-proxy/package.yml
related:
  - page: features/docker-app-role.md
    relation: fixed-in
  - page: flows/docker-app-onboarding.md
    relation: prevents
tags: [ansible, routing, docker-app, bootstrap]
quality_score: "0.98"
---

# Routed Subnet Deploy Failures During Package Rollout

During the Vault/finance package rollout, several Ansible tasks failed because deployment logic assumed all package hosts needed the same main-LAN-to-routed-subnet handling. The failures exposed three separate bootstrap/validation pitfalls.

## Cause

`docker-app` tried to run `ip route replace 192.168.2.0/24 via 192.168.1.234` on hosts already inside `192.168.2.0/24`. Linux rejected that with `Nexthop has invalid gateway` because `192.168.1.234` is off-link for those guests.

`proxmox-host` also attempted SSH key injection into VMIDs declared in `infrastructure.yml` before OpenTofu had created their LXC config files, producing `nodes/pve/lxc/<vmid>.conf does not exist`.

Finally, `packages/circles-proxy/package.yml` listed `vault_circles_verify_url` and `vault_circles_refresh_url` as required secrets even though the app can derive or auto-discover those values. Empty optional values then blocked deployment.

## Fix

`ansible/roles/docker-app/tasks/main.yml` now builds a per-host static route list: main-LAN hosts can receive routes to routed guest subnets, while hosts already inside a routed subnet skip those routes and remove stale bad `/etc/network/interfaces` `post-up` lines.

`ansible/roles/proxmox-host/tasks/main.yml` probes `pct config <vmid>` and injects SSH keys only into provisioned LXCs, reporting unprovisioned VMIDs instead of failing.

`packages/circles-proxy/package.yml` no longer treats refresh/verify URLs as required secrets; only the API key and cookie values remain required.

## Prevention

When adding hosts on a routed subnet, verify that route injection logic compares the current host subnet before adding static routes. When declaring new LXC VMIDs, expect Proxmox host tasks to run before `tofu apply` creates every guest and keep guest-local tasks tolerant of missing `pct config` entries.

Treat `package.yml` `secrets:` as a strict non-empty contract. Optional env vars should be host `env` overrides or default-empty app config, not required secrets. Avoid printing remote `.env` content while debugging; rotate any cookies or tokens that appear in logs.

## Source References

- [docker-app tasks](/ansible/roles/docker-app/tasks/main.yml) — per-host static route filtering
- [proxmox-host tasks](/ansible/roles/proxmox-host/tasks/main.yml) — skip missing LXC configs during SSH key injection
- [circles-proxy package](/packages/circles-proxy/package.yml) — required secret contract

## See Also

- [Docker App Role](../features/docker-app-role.md) — runtime deployment behavior
- [Docker App Onboarding Flow](../flows/docker-app-onboarding.md) — package authoring constraints

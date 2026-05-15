---
title: Technitium DNS
type: feature
status: active
updated_at: "2026-05-15"
page_id: feature-technitium-dns
source_paths:
  - ansible/roles/technitium/tasks/main.yml
  - ansible/roles/technitium/defaults/main.yml
  - ansible/roles/technitium/handlers/main.yml
  - ansible/roles/technitium/meta/main.yml
  - ansible/roles/technitium/templates/proxy_aliases.j2
  - ansible/roles/docker-app/templates/apps/technitium/docker-compose.yml.j2
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: concepts/docker-app-route-lock.md
    relation: reads
  - page: features/traefik-proxy.md
    relation: cooperates
tags: [dns, technitium, infra]
quality_score: "0.86"
---

# Technitium DNS

Technitium DNS runs as a Docker Compose app on the `infra` host (LXC 120, 192.168.1.120). It is the authoritative DNS server for the `.internal` zone and the public domain override zone, with all records managed via HTTP API from Ansible.

## Key Details

**Post-Docker role**: Technitium runs as a post-Docker role (`docker_app_post_roles: [technitium]`) because it needs the container running to query the API port from the route lock.

**Record management** (`ansible/roles/technitium/tasks/main.yml`):
1. Resolve web UI port from route lock entry
2. Login to API with admin credentials (from vault)
3. Create `.internal` primary zone
4. Add A records for every host — IP is `dns_server` for proxied hosts (trafficked through Traefik), direct IP otherwise (`homelab_host_dns_target_ip` filter)
5. Add alias A records for proxy_hostname overrides and Docker app routes (`homelab_proxy_alias_records` filter)
6. Configure upstream forwarders (Cloudflare DoH + Google DoH)
7. Create public domain override zone with wildcard A record pointing to `dns_server` (split-horizon DNS)
8. Logout

**Split-horizon DNS**: `infrastructure.yml` declares `public_domain` as a top-level key. Technitium creates a primary override zone for the public domain with a wildcard A record pointing to `dns_server` (the ingress IP). Internal clients resolve both `*.internal` and `*.<public-domain>` to `192.168.1.120`.

**NixOS dnsmasq**: The `nixos` VM runs `dnsmasq` with `no-resolv`. Its upstream config forwards `*.internal` and `*.<public_domain>` to the Technitium DNS server (`192.168.1.120`), while all other queries go to public resolvers (`1.1.1.1`, `8.8.8.8`). This is driven by `nixos/hosts/nixos/default.nix` reading `public_domain` from `generated/network.json`, which is produced by `scripts/generate_network_config.py` from `infrastructure.yml`.

**Tailscale split DNS**: Tailscale advertises `192.168.1.120` as the DNS server for both `internal` and the public domain, so remote clients get the same split-horizon resolution.

**Alias rendering template** (`ansible/roles/technitium/templates/proxy_aliases.j2`): Emits helper-derived alias records as JSON for API payload generation, ensuring aliases stay in sync with proxy hostnames and route-lock entries.

**Version**: Pinned in `group_vars/all/vars.yml` (`technitium_version: "14.0.0"` as of 2026-04-17).

## Source References

- [technitium/tasks/main.yml](../../ansible/roles/technitium/tasks/main.yml) — DNS record management
- [docker-compose.yml.j2](/packages/technitium/compose.yml.j2) — compose template

## See Also

- [Traefik Proxy](../features/traefik-proxy.md) — the reverse proxy that records point to
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — provides route hostnames for DNS
- [Single Source of Truth](../concepts/single-source-of-truth.md) — host/service data source
- [Homepage Dashboard](../features/homepage-dashboard.md) — DNS-backed UI consumer on the same infra host

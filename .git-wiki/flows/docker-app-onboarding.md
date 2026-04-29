---
title: Docker App Onboarding Flow
type: flow
status: active
updated_at: "2026-04-29"
page_id: flow-docker-app-onboarding
source_paths:
  - infrastructure.yml
  - ansible/roles/docker-app/tasks/deploy_app.yml
  - ansible/roles/docker-app/tasks/main.yml
  - ansible/roles/proxmox-host/tasks/main.yml
  - ansible/package_apps.py
  - scripts/update_docker_app_route_lock.py
  - Makefile
related:
  - page: features/docker-app-role.md
    relation: executes
  - page: concepts/docker-app-route-lock.md
    relation: generates
  - page: concepts/single-source-of-truth.md
    relation: modifies
  - page: flows/deploy-flow.md
    relation: follows
tags: [flow, docker, onboarding]
quality_score: "0.95"
---

# Docker App Onboarding Flow

This flow describes how to add a new Docker-based service to the homelab. All changes start in the `packages/` directory and `infrastructure.yml` and propagate through validation, route lock generation, and deployment.

## Steps

1. **Create the package directory**: `mkdir packages/<name>`

2. **Define package metadata** (`packages/<name>/package.yml`):
   ```yaml
   name: myapp
   runtime: docker-compose
   description: My new application
   source:
     type: git # homelab_template | git | compose_url
     repo_url: https://github.com/org/repo
     ref: v1.2.3
   sso:
     mode: forward_auth # native_oidc | forward_auth | none
   secrets: [] # Required field, even if empty
   persistence:
     - path: /data/myapp
       required: true # Note: This mandates a matching host mount in infrastructure.yml
   volumes: [] # Or use dict format: [{path: /data, owner: "1000"}]
   ```
   *Note: `sso`, `secrets`, and `persistence` are **strictly required** keys by the validation contract, even if empty.*

   **SSO Token Tip**: For `native_oidc` clients, use `${PUBLIC_DOMAIN}` and `${INTERNAL_DOMAIN}` tokens in your `callback_urls` instead of hardcoding your domain.

3. **Create values file** (`packages/<name>/values.yml`):
   - A `values.yml` file is strictly required by the Python validation contract.
   - It can be empty, but it must exist: `touch packages/<name>/values.yml`

4. **Choose compose source strategy**:
   - **Prefer `source: git`** — use upstream repo directly if its compose file has Traefik labels
   - **Otherwise** — create a pinned fork or thin wrapper repo with the final compose + Traefik labels
   - **Alternative** — `source: homelab_template` for compose templates managed in-repo (add `packages/<name>/compose.yml.j2`)
   - **Alternative** — `source: compose_url` for pinned upstream compose URLs with SHA256

5. **Add package to `infrastructure.yml`** under the target host:
   ```yaml
   hostname:
     packages:
       - name: myapp
         env: # Overrides package-level envs
           MY_SECRET: "{{ vault_my_secret }}"
         # volumes: [/data/myapp] # Optional host-level override
   ```

6. **Generate docs and route lock**: `make generate`
   - Renders compose, parses Traefik labels, writes `generated/docker-app-route-lock.json` and updates `generated/` docs.

7. **Validate**: `make validate`
   - Checks spec, package contract, route lock freshness, doc freshness, Terraform, Ansible.
   - *If validation fails on missing mounts, ensure your `persistence: required: true` paths have a corresponding mount on the host in `infrastructure.yml`.*

8. **Deploy**: `tofu apply` then `ansible-playbook -i inventory.yml site.yml`
   - DNS records, Traefik config, Homepage discovery, and generated docs all update automatically.

## Hooks & Discovery

**Ansible Hooks**: You can optionally create `packages/<name>/pre-deploy.yml` and `post-deploy.yml`. The `docker-app` role will automatically include and run these tasks before/after `docker compose up`. This is useful for API setups, database seeding, or creating OIDC clients.

**Homepage Discovery**: If your compose file exposes exactly one Traefik-routed service, Homepage will auto-discover it. If there are multiple routed services, you must explicitly declare `discovery_service: <service-name>` in `package.yml`. Additionally, if you declare custom `networks` in `package.yml`, automatic discovery is completely disabled and `discovery_service` becomes mandatory.

**Compose Tweaks**: You can set `compose_flags: "--profile worker"` in your package or host config to alter how `docker compose up` is invoked. If your `git` repository uses a non-standard file for compose, specify `compose_path: path/to/docker-compose.yml` under the `source` block.

## Adding Custom Proxy Repos (e.g. AI Gateways)

Custom proxy repos (like `circles-universal-proxy`) follow the same `source: git` pattern:

1. **Ensure the repo has a `docker-compose.yml`** (and `Dockerfile` if building from source)
2. **Create the package** (`packages/my-proxy/package.yml`) with required fields.
3. **Add the package** to the `ai` host in `infrastructure.yml`:
   ```yaml
   ai:
     packages:
       - name: my-proxy
         env:
           API_KEY: "{{ vault_my_proxy_api_key }}"
   ```
4. **Run `make generate && make validate`**
5. **Deploy**: `ansible-playbook -i inventory.yml site.yml --limit ai`

Proxies on the `ai` host share the same Docker network and reach each other by service name (e.g. `http://circles-proxy:4141`).

## Data Persistence Contract

If the app stores state that must survive LXC recreation, declare `required: true` under `persistence` in `package.yml`. **This creates a strict validation contract**: you must define a host-level mount in `infrastructure.yml` that matches this path:
```yaml
mounts:
  - host: /mnt/tank-nvme/myapp
    lxc: /data/myapp
```
The `proxmox-host` role creates the ZFS dataset, the `sanoid` role snapshots it, and the `docker-app` role ensures the directory exists.

## Key Constraints

- App names must be unique per host
- Traefik labels must use `Host(...)` rule format (no middlewares)
- Explicit load balancer port label is required
- Published port must map to the container port in the compose file
- Exactly one Homepage host must exist when any package is defined
- `repo_url` must be `https://`, `ssh://`, or `git@` (no `file://` URLs)
- `secrets:` means strict non-empty values. Do not list optional values that the app derives or auto-discovers at runtime.
- Hosts already on a routed subnet must not add static routes to that same subnet via the Proxmox LAN IP.
- Proxmox host tasks may see newly declared LXC VMIDs before OpenTofu creates them; guest-local setup must skip missing `pct config` entries during bootstrap.

## See Also

- [Docker App Role](../features/docker-app-role.md) — deployment implementation
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — how routes are captured
- [Deploy Flow](../flows/deploy-flow.md) — the full deployment sequence
- [Routed Subnet Deploy Failures](../bugs/routed-subnet-deploy-failures.md) — deployment pitfalls found during finance/Vault rollout

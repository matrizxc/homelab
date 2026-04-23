---
title: Docker App Onboarding Flow
type: flow
status: active
updated_at: "2026-04-24"
page_id: flow-docker-app-onboarding
source_paths:
  - infrastructure.yml
  - ansible/roles/docker-app/tasks/deploy_app.yml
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
---

# Docker App Onboarding Flow

This flow describes how to add a new Docker-based service to the homelab. All changes start in `infrastructure.yml` and propagate through validation, route lock generation, and deployment.

## Steps

1. **Choose compose source strategy**:
   - **Prefer `source: git`** — use upstream repo directly if its compose file has Traefik labels
   - **Otherwise** — create a pinned fork or thin wrapper repo with the final compose + Traefik labels
   - **Alternative** — `source: homelab_template` for compose templates managed in-repo
   - **Alternative** — `source: compose_url` for pinned upstream compose URLs with SHA256

2. **Add `docker_app` entry to `infrastructure.yml`** under the target host:
   ```yaml
   docker_app:
     - name: myapp
       source: git
       repo_url: https://github.com/org/repo
       ref: v1.2.3
       # Optional: compose_path, discovery_service
       env:
         MY_SECRET: "{{ vault_my_secret }}"
        volumes:
          - /data/myapp
          # Or use a dict when the container needs non-root ownership:
          # - path: /data/myapp
          #   owner: "1000"
          #   group: "1000"
    ```

3. **Create compose template** (only for `homelab_template`):
   - Add template to `ansible/roles/docker-app/templates/apps/<name>/docker-compose.yml.j2`
   - Include Traefik labels with `Host(...)` rules and load balancer port

4. **Generate route lock**: `make route-lock`
   - Renders compose, parses Traefik labels, writes `generated/docker-app-route-lock.json`

5. **Validate**: `make validate`
   - Checks spec, route lock freshness, doc freshness, Terraform, Ansible

6. **Deploy**: `tofu apply` then `ansible-playbook -i inventory.yml site.yml`
   - DNS records, Traefik config, Homepage discovery, and generated docs all update automatically

## Adding Custom Proxy Repos (e.g. AI Gateways)

Custom proxy repos (like `circles-universal-proxy`) follow the same `source: git` pattern:

1. **Ensure the repo has a `docker-compose.yml`** (and `Dockerfile` if building from source)
2. **Add the `docker_app` entry** under the target host (e.g. `ai`):
   ```yaml
   docker_app:
     - name: my-proxy
       source: git
       repo_url: https://git.1110836.xyz/coder/my-proxy
       ref: main
       discovery_service: my-proxy
       homepage:
         name: My Proxy
         group: AI
         icon: my-proxy.png
       env:
         API_KEY: "{{ vault_my_proxy_api_key }}"
       volumes:
         - /opt/my-proxy/state
   ```
3. **Run `make route-lock && make validate`**
4. **Deploy**: `ansible-playbook -i inventory.yml site.yml --limit ai`

Proxies on the `ai` host share the same Docker network and reach each other by service name (e.g. `http://circles-proxy:4141`). Bifrost routes to them as custom OpenAI-compatible providers via their internal service names.

**Data persistence**: If the app stores state that must survive LXC recreation, declare a host-level mount in `infrastructure.yml` and point the volume to the mounted path:
```yaml
mounts:
  - host: /mnt/tank-nvme/myapp
    lxc: /data/myapp
volumes:
  - path: /data/myapp
    owner: "1000"
    group: "1000"
```
The proxmox-host role creates the ZFS dataset, the sanoid role snapshots it, and the docker-app role ensures the directory exists with the correct ownership.

## Key Constraints

- App names must be unique per host
- Traefik labels must use `Host(...)` rule format (no middlewares)
- Explicit load balancer port label is required
- Published port must map to the container port in the compose file
- Exactly one Homepage host must exist when any docker_app is defined
- `repo_url` must be `https://`, `ssh://`, or `git@` (no `file://` URLs in `infrastructure.yml`)

## Source References

- [infrastructure.yml](../../infrastructure.yml) — where entries are added
- [deploy_app.yml](../../ansible/roles/docker-app/tasks/deploy_app.yml) — per-app deployment logic
- [update_docker_app_route_lock.py](../../scripts/update_docker_app_route_lock.py) — lock generator

## See Also

- [Docker App Role](../features/docker-app-role.md) — deployment implementation
- [Docker App Route Lock](../concepts/docker-app-route-lock.md) — how routes are captured
- [Deploy Flow](../flows/deploy-flow.md) — the full deployment sequence

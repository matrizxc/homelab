# Homelab Infrastructure as Code

Proxmox VE homelab managed with **OpenTofu** (provisioning) + **Ansible** (configuration).
Services run on a mixed guest estate: **Debian 13 (Trixie) LXCs** + **NixOS VMs**.

## Architecture

```
OpenTofu (creates guests)  →  Ansible (configures LXC services)
         ↓                               ↓
   Proxmox API                  SSH via ProxyJump (Proxmox bastion)
```

Remote Android access to homelab web apps currently uses a cloud DNS rewrite path instead of Tailscale DNS on the handset:

```text
Android Private DNS -> AdGuard DNS (cloud) -> wildcard dnsrewrite for *.1110836.xyz -> 192.168.1.120
                                                                                      ↓
                                                                         Tailscale subnet router
                                                                                      ↓
                                                                         Traefik on infra (192.168.1.120)
```

This avoids Android's tendency to bypass tailnet DNS behavior when Private DNS is enabled. The public hostnames still terminate on the normal Traefik ingress and remain subject to explicit host routing and Pocket ID forward-auth where configured.

| Guest | IP | Service | Storage |
|---|---|---|---|
| tailscale (100) | 192.168.1.100 | Primary Tailscale subnet router | — |
| samba (110) | 192.168.1.110 | Samba + shadow_copy2 | tank-nvme/files, tank-nvme/media |
| opencloud (111) | 192.168.2.111 | OpenCloud v4.0.5 file sync (Docker) | tank-nvme/opencloud, tank-nvme/media |
| immich (112) | 192.168.2.112 | Immich photo mgmt (Docker) | tank-nvme/immich, tank-nvme/media |
| gitea (115) | 192.168.2.115 | Gitea self-hosted Git forge (Docker) | tank-nvme/gitea, tank-nvme/gitea-mirror |
| garage (113) | 192.168.2.113 | Garage S3 storage | tank-nvme/garage |
| ai (116) | 192.168.2.116 | Bifrost AI gateway + Open WebUI + custom proxies (Docker) | tank-nvme/bifrost, tank-nvme/open-webui |
| sure (118) | 192.168.2.118 | Sure + Actual Budget personal finance (Docker) | tank-nvme/sure, tank-nvme/actual-budget |
| infra (120) | 192.168.1.120 | Technitium DNS + Homepage + Traefik + Vault (Docker) | tank-nvme/vault |
| nixos (130) | 192.168.2.130 | OpenChamber + NixOS utility VM | tank-fast (128GB) |

`proxmox-tailscale` (VMID 101, `192.168.1.235`) is maintained as a break-glass fallback access path to Proxmox and is not part of the normal active service inventory declared in `infrastructure.yml`.

### Single Source of Truth

`infrastructure.yml` at repo root defines all hosts, IPs, VMIDs, ports, services, Homepage bookmarks, package assignments, and host-level Ansible metadata. It also declares `domain` (`.internal`) and `public_domain` (e.g. `1110836.xyz`) as top-level keys so non-Ansible consumers such as NixOS can read them without Vault access. App implementation details live in `packages/<name>/`. These inputs are consumed by:
- **OpenTofu** — `local.infrastructure` in `main.tf`
- **Ansible inventory plugin** — hosts/groups + `ansible_ssh_common_args` + validated per-host role stacks
- **docker-app role** — deploys package-backed Docker Compose projects from `packages/<name>/`, upstream git repos, or pinned compose URLs, with env/override generation. Auto-installs Docker Engine and a read-only Docker socket proxy on package hosts, firewalled so only the Homepage host can reach it.
- **Shared helper layer** — `ansible/infrastructure_helpers.py` canonicalizes service URLs, proxy hostnames, DNS alias targets, Homepage bookmarks, and current-host service/mount lookups for templates and generated docs
- **Host-local role resolution** — service-specific roles and compose templates resolve the current host from `inventory_hostname` instead of hardcoding names like `infra` or `opencloud`
- **Generated operator docs** — `scripts/render_homelab_docs.py` turns the infrastructure/package model into machine-readable JSON, package catalogs, and operator runbooks under `generated/`
- **Vault-backed secrets** — Ansible public secret variables read HashiCorp Vault first through `homelab_vault`, then fall back to encrypted `ansible/group_vars/all/vault.yml` for bootstrap and disaster recovery
- **All Ansible roles** — ports, paths, and mounts are derived from `infrastructure_config` at runtime:
  - **Technitium DNS** — A records created via HTTP API, web UI port from the package route lock
  - **Homepage** — Static tiles for non-Docker services, Docker discovery via `docker.yaml`, and management bookmarks from `homepage.bookmarks`
  - **Traefik** — Dynamic proxy config for non-Docker services plus package routes derived from the checked-in route lock
  - **Immich** — Docker port binding, labels, and volume mounts from `packages/immich/compose.yml.j2` and `immich.mounts`
  - **Samba** — Share definitions from `samba.mounts` (each mount → one share)
  - **OpenCloud** — Docker Compose template derived from the official OpenCloud Compose docs/repo, with persistent config/data/apps paths from `opencloud.mounts`
  - **Garage** — S3/RPC/Admin ports from `garage.services.*.port`, data path from `garage.mounts`
  - **proxmox-host** — ZFS datasets from all hosts' `mounts[*].host`, bind mount ownership from unprivileged hosts
  - **sanoid** — Snapshot dataset list from all hosts' `mounts[*].host`

Host-level Ansible behavior can be declared in `infrastructure.yml`:
- `ansible_roles: [role1, role2]` — explicit role stack for that host (service-specific config like DNS records, Traefik config, etc.)
- `ansible_common: true|false` — whether to run the `common` role for that host
- `cpu_type: host|x86-64-v3|...` — optional Proxmox CPU model override for VM hosts (useful when software requires AVX/AVX2 in nested virtualization)
- `packages: [{name: app}]` — list of app packages from `packages/<name>/`; package metadata declares source, SSO mode, secrets, persistence, Homepage discovery, and volumes

Top-level spec behavior can also be declared in `infrastructure.yml`:
- `homepage.bookmarks: [...]` — declarative Homepage management bookmarks, resolved through the same route helper logic used by DNS/proxy/docs consumers
- `homepage.bookmarks` entries must target an `http`/`https` service or a proxied service so Homepage always gets a real URL

To add a new Docker-based service, create `packages/<name>/package.yml` with source, SSO, secrets, persistence, and Homepage metadata, add `compose.yml.j2` when using a repo-managed Compose template, add `{name: <name>}` to the target host's `packages:` list, run `make generate` and `make validate`, then deploy. DNS, dashboard discovery, generated docs, and proxy config all update from the same source of truth.
Pull requests are gated by [.github/workflows/validate.yml](.github/workflows/validate.yml), which bootstraps CI-safe placeholder inputs and runs the same `make validate` contract used locally.

## Prerequisites

- [OpenTofu](https://opentofu.org/docs/intro/install/) >= 1.6
- [Nix](https://nixos.org/download/) with flakes enabled (`nix-command flakes`)
- [Ansible](https://docs.ansible.com/ansible/latest/installation_guide/) >= 9.0 (ansible-core >= 2.16)
- SSH key access to Proxmox host (`ssh-copy-id root@192.168.1.234`)

If Nix is not installed yet on macOS, install with the official installer:

```bash
curl -L https://install.determinate.systems/nix | sh -s -- install
```

Then open a new shell and verify:

```bash
nix --version
```

## Remote Access Pattern

- `1110836.xyz` is reserved for homelab service names; it does not host unrelated public sites
- Android phones use **Private DNS** with an AdGuard DNS server profile rather than Tailscale DNS
- AdGuard DNS applies a wildcard rewrite for `*.1110836.xyz` to `192.168.1.120`
- Tailscale subnet routing carries traffic from the phone to `192.168.1.120` when the VPN is connected
- Traefik on `infra` decides whether the requested hostname is a valid route; unknown names fail closed with `404`
- Public management hostnames such as `home.1110836.xyz` and `dns.1110836.xyz` are protected by Pocket ID forward-auth
- Internal `.internal` hostnames use the private `homelab-internal-ca` certificate chain and currently remain useful for trusted LAN/tailnet clients

Validated behavior on 2026-05-16:

- `home.1110836.xyz` -> `401` auth challenge via `auth.1110836.xyz`
- `dns.1110836.xyz` -> `401` auth challenge via `auth.1110836.xyz`
- `idontexist.1110836.xyz` -> `404` from Traefik
- `home.internal` -> `200`
- `dns.internal` -> `200`

## Quick Start

### 1. Provision LXCs

Build and import NixOS VM template (only needed for VM hosts):

```bash
make nixos-template-build
./scripts/import_nixos_proxmox_template.sh --node pve --template-vmid 9000 --artifact "result/vzdump-qemu-*.vma.zst"
```

Then provision guests with OpenTofu:

```bash
make validate

cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your Proxmox password

tofu init
tofu plan
tofu apply
```

### Reconciling Existing Guests Into OpenTofu State

If a declared static-IP guest already exists in Proxmox, import it before planning so OpenTofu adopts the live guest instead of proposing a replacement. The current reconciliation set for this repo is:

```bash
cd terraform
export TF_VAR_proxmox_password="<proxmox-root-password>"

tofu import 'proxmox_virtual_environment_container.lxc["tailscale"]' pve/100
tofu import 'proxmox_virtual_environment_container.lxc["ai"]' pve/116
tofu import 'proxmox_virtual_environment_container.lxc["sure"]' pve/118

tofu plan
tofu apply
```

The follow-up apply lets derived resources such as the Tailscale TUN passthrough converge after the container imports. Older states that still track the AI host as `bifrost` are preserved by a `moved` block in `terraform/lxc.tf`.

If your environment still maintains `proxmox-tailscale` as break-glass fallback infrastructure, treat it as an explicitly managed exception: keep it out of routine app-topology drift decisions and operate it via the emergency access runbook.

Gitea (115) is intentionally not in that import-only reconciliation set because the target declaration is `192.168.2.115` on `vmbr1` with both `/data/gitea` and `/data/gitea-mirror`. If live state is still on legacy placement, treat convergence as an operator-driven migration window, not routine drift.

When intentionally decommissioning guests that were removed from `infrastructure.yml`, keep `prevent_destroy` protection for declared hosts and explicitly remove only the legacy address from Terraform state first:

```bash
cd terraform
export TF_VAR_proxmox_password="<proxmox-root-password>"

# Example: stop managing legacy LXC entries still tracked in state.
tofu state rm 'proxmox_virtual_environment_container.lxc["actual-budget"]'
tofu state rm 'proxmox_virtual_environment_container.lxc["tailscale-migrate"]'

# Re-check remaining managed drift.
tofu plan
```

Use `tofu state rm` the same way for removed VMs. After state removal, decide separately whether to keep the guest as an unmanaged fallback or retire it directly in Proxmox during a maintenance window.

**Proxmox endpoint priority** (set in `terraform.tfvars` or via `TF_VAR_*`):
1. `proxmox_endpoint` — explicit override (e.g. `https://pve.1110836.xyz`)
2. `public_domain` — Traefik-routed domain with valid TLS (e.g. `1110836.xyz` → `https://pve.1110836.xyz`)
3. `hosts.pve.ip` from `infrastructure.yml` — direct IP connection, bootstrap-safe when DNS/infra is down (e.g. `https://192.168.1.234:8006`)

TLS validation is automatically disabled when connecting by IP (cert won't match), and enabled when using a domain.

### 2. Configure Bootstrap Secrets

```bash
cd ansible

# Create vault password file (used automatically via ansible.cfg)
echo 'your-vault-password' > .vault_password
chmod 600 .vault_password

# Edit vault with your real passwords/secrets
ansible-vault edit group_vars/all/vault.yml
# Secrets: vault_samba_password, vault_immich_db_password, vault_gitea_db_password, vault_proxmox_oidc_client_id (optional), vault_proxmox_oidc_client_secret (optional), vault_opencloud_admin_password (or legacy vault_opencloud_jwt_secret fallback), vault_technitium_admin_password, vault_pocket_id_encryption_key, vault_pocket_id_api_key, vault_public_domain, vault_cloudflare_api_token, vault_homepage_proxmox_token, vault_homepage_proxmox_secret, vault_circles_local_api_keys, vault_circles_session_cookie, vault_circles_refresh_cookie
```

HashiCorp Vault is deployed as the long-term secret store on `infra` (`http://192.168.1.120:8200`). The Vault package bootstraps KV v2 at `homelab/`, stores scoped Ansible/OpenTofu/NixOS tokens under `/opt/vault/bootstrap/tokens.json`, and enables `vault-unseal.service` for local file-backed unseal after reboot. The OIDC role grants `default,homelab-operator`, so `vault login -method=oidc` gives human operators read access to all secrets and write access to app secrets without needing a root token.

Keep the unseal key and root recovery token in a password manager. Local working copies are ignored by git as `vault-unseal-key.txt` and `vault-root-token.txt`.

#### Vault Migration And Verification

Vault-backed secret reads are intentionally bootstrap-safe: `ansible/group_vars/all/vars.yml` reads Vault first through the `homelab_vault` lookup plugin, then falls back to encrypted values in `ansible/group_vars/all/vault.yml` when Vault is unavailable, unconfigured, missing a key, or returning an empty value. Because fallback is silent, use the checker script after bootstrapping, after rotating tokens, and before removing any legacy fallback value.

```bash
# Plan migration from legacy Ansible Vault + terraform.tfvars into Vault KV v2.
# This is read-only by default and prints only actions, not secret values.
python3 scripts/migrate_secrets_to_vault.py

# Apply planned create operations. Set VAULT_TOKEN explicitly for write authority.
VAULT_TOKEN="<migration-or-root-token>" python3 scripts/migrate_secrets_to_vault.py --apply

# Overwrite Vault values that differ from local fallback values.
VAULT_TOKEN="<migration-or-root-token>" python3 scripts/migrate_secrets_to_vault.py --apply --force

# Limit migration to one fallback variable or Vault path.
VAULT_TOKEN="<migration-or-root-token>" \
  python3 scripts/migrate_secrets_to_vault.py --apply --only vault_openchamber_ui_password

# Check Vault health and compare Vault values against Ansible Vault fallbacks.
# The default path reaches Vault through the nixos VM via the Proxmox jump host.
python3 scripts/check_vault_secrets.py

# Use this stricter mode before deleting fallback values.
python3 scripts/check_vault_secrets.py --fail-on any

# If running from a host that can reach Vault directly:
python3 scripts/check_vault_secrets.py --direct
```

Checker status meanings:

| Status | Meaning |
|---|---|
| `match` | Vault and encrypted fallback both exist and hash to the same value |
| `mismatch` | Both exist but differ; investigate before deploying |
| `vault_only` | Vault has the value and the fallback is absent; acceptable after migration |
| `fallback_only` | Runtime will silently use the encrypted fallback; migrate or write the Vault key |
| `missing_both` | Neither Vault nor fallback has a usable value |

The 2026-05-16 audit found no mismatches. It found eight `vault_only` values: generated Pocket ID OIDC/client credentials for Vault, Sure, and Actual Budget, plus the Gitea Mirror auth secret and Open WebUI database password. These are available to normal deployments because Vault has them, but they are not present in the legacy encrypted fallback file. That is acceptable for post-migration Vault-first operation; copy them into `ansible/group_vars/all/vault.yml` only if the encrypted fallback must remain a complete disaster-recovery source. The remaining missing required app secret was `apps/openchamber/ui_password`. Optional Circles Proxy verify/refresh URLs can still live in Vault for explicit overrides, but they are no longer treated as required by the package contract or audit scripts.

### 3. Configure Services

```bash
# Install required Ansible collections
cd ansible && ansible-galaxy collection install -r requirements.yml
cd ..

# Validate the full repo contract
make validate

# Refresh generated route metadata and operator docs after spec/package changes
make generate

# Deploy everything (vault password file is configured in ansible.cfg)
cd ansible && ansible-playbook -i inventory.yml site.yml

# Individual services
ansible-playbook -i inventory.yml site.yml --tags host        # Proxmox host config
ansible-playbook -i inventory.yml site.yml --tags samba
ansible-playbook -i inventory.yml site.yml --tags opencloud
ansible-playbook -i inventory.yml site.yml --tags immich
ansible-playbook -i inventory.yml site.yml --tags garage
ansible-playbook -i inventory.yml site.yml --tags infra       # Technitium DNS + Homepage + Traefik
ansible-playbook -i inventory.yml site.yml --tags docker-app  # All Docker Compose deployments
```

### 4. Adding a Package

Create `packages/myapp/package.yml` (and an empty `packages/myapp/values.yml`, which is required by the validation contract):

```yaml
name: myapp
runtime: docker-compose
description: My packaged app
source:
  type: homelab_template # homelab_template | git | compose_url
  repo_url: https://github.com/org/repo
compose_template: compose.yml.j2
sso:
  mode: forward_auth # native_oidc | forward_auth | none
  provider: pocket-id
secrets:
  - vault_my_secret
persistence:
  - path: /data/myapp
    required: true
volumes:
  - /data/myapp
```

Then add the package to the desired host in `infrastructure.yml`:

```yaml
myhost:
  # ...existing host config...
  packages:
    - name: myapp
```

| `package.yml` Key | Required | Description |
|---|---|---|
| `name` | ✅ | Unique package name, matching `packages/<name>/` |
| `runtime` | ✅ | Currently `docker-compose` |
| `source.type` | ✅ | `git`, `compose_url`, or `homelab_template` |
| `source.repo_url` | ❌ | Upstream project reference; required for `git` |
| `source.ref` | ✅* | Required git ref for `git` |
| `source.compose_url` | ✅* | Pinned upstream compose URL for `compose_url` |
| `source.compose_path` | ❌ | Explicit override for compose path in `git` repos |
| `source.sha256` | ✅* | Required SHA256 digest for `compose_url` |
| `compose_template` | ✅* | Package-local template, usually `compose.yml.j2`, for `homelab_template` |
| `compose_flags` | ❌ | Optional flags passed to `docker compose up` (e.g., `--profile worker`) |
| `networks` | ❌ | Optional external networks to join (requires `discovery_service`) |
| `sso.mode` | ✅ | `native_oidc`, `forward_auth`, or `none` (sso block is strictly required) |
| `secrets` | ✅ | Vault variables required by the package (can be empty list `[]`) |
| `persistence` | ✅ | Important paths and whether they must survive LXC rebuilds (can be empty list `[]`) |
| `volumes` | ❌ | Host paths to pre-create as directories (supports dicts with `owner`, `group`, `mode`) |

\* Source-specific field depends on the chosen `source`.

**Note on SSO `native_oidc`**: When using `native_oidc`, you must also include an `sso.client` block containing `id`, `name`, and `callback_urls` to automatically provision an OIDC client during deployment. You can use `${PUBLIC_DOMAIN}` and `${INTERNAL_DOMAIN}` tokens in URLs to avoid hardcoding your domains.
**Note on Env Precedence**: Host-level `env` overrides specified in `infrastructure.yml` will take precedence over package-level `env` defaults.
**Note on Hooks**: Optional `pre-deploy.yml` and `post-deploy.yml` Ansible task files can be placed in the package directory to run before/after `docker compose up`.

Packages deploy to `/opt/<name>/`. The `docker-app` role auto-installs Docker Engine via the shared `docker` role dependency. Role stacks are split into pre-Docker and post-Docker phases so build assets/config files exist before `docker compose up`, while API-driven roles such as Technitium still run after the container is live.

The intended operator workflow for GitHub apps is:
1. Use the upstream repo directly when its Compose file already publishes the routed port and carries supported Traefik `Host(...)` labels.
2. Otherwise create a pinned fork or wrapper package with the final Compose file for your homelab.
3. Add or update `packages/<name>/`, add it to `infrastructure.yml`, run `make generate`, validate, then deploy.

### OpenChamber Updates

OpenChamber on the `nixos` VM is pinned by `nixos/modules/services/openchamber-version.txt`.

```bash
make openchamber-update         # pin to the previous stable npm release
make openchamber-update-latest  # pin to the latest stable npm release
cd nixos && sudo nixos-rebuild switch --flake .#nixos
```

### OpenChamber UI Password (Vault-backed)

OpenChamber reads `UI_PASSWORD` from `/etc/openchamber.env`, which is managed by Ansible and sourced from Vault key `homelab/data/apps/openchamber/ui_password` (field `value`).

OpenChamber does not currently expose native OIDC configuration in this repo's service wiring. Instead, `infrastructure.yml` sets `sso: true` for the proxied service and Traefik applies Pocket ID forward-auth to both `https://openchamber.<public_domain>` and `https://openchamber.internal`. `UI_PASSWORD` remains in place as defense in depth for direct or local access.

```bash
# 1) Write or rotate the OpenChamber UI password in Vault
VAULT_ADDR="http://<VAULT_IP>:8200" VAULT_TOKEN="<VAULT_ROOT_OR_ANSIBLE_TOKEN>" \
  vault kv put homelab/apps/openchamber/ui_password value="<OPENCHAMBER_UI_PASSWORD>"

# 2) Apply config to the nixos host so /etc/openchamber.env and systemd are updated
ansible-playbook -i ansible/inventory.yml ansible/site.yml --limit nixos
```

### 5. Post-Deploy

```bash
# Configure Garage layout (after first start)
# Get the node ID from the ansible output or run:
ssh -o ProxyJump=root@192.168.1.234 root@192.168.2.113 \
  "garage -c /etc/garage/garage.toml status"

# Assign layout and apply
ssh -o ProxyJump=root@192.168.1.234 root@192.168.2.113 \
  "garage -c /etc/garage/garage.toml layout assign -z dc1 -c 1T <node-id>"
ssh -o ProxyJump=root@192.168.1.234 root@192.168.2.113 \
  "garage -c /etc/garage/garage.toml layout apply --version 1"

# Create keys and buckets as needed
ssh -o ProxyJump=root@192.168.1.234 root@192.168.2.113 \
  "garage -c /etc/garage/garage.toml key create s3drive-key"
ssh -o ProxyJump=root@192.168.1.234 root@192.168.2.113 \
  "garage -c /etc/garage/garage.toml bucket create files"
```

> **Note on OpenCloud**: OpenCloud now runs as a Docker Compose app on host `opencloud`, derived from the official OpenCloud Compose repo/docs for the external-proxy pattern. Persistent paths live under `/data/opencloud/{config,data,apps}` and are backed by the host mount from `infrastructure.yml`. The routed URL is `https://opencloud.<public-domain>` and is generated through the same route-lock path used by Homepage, Traefik, DNS, and generated docs. The initial admin password must be set via vault before first start (`vault_opencloud_admin_password`, with a temporary fallback to the legacy `vault_opencloud_jwt_secret` during migration).

> **Role naming contract**: service-specific roles no longer assume fixed inventory names. If a role moves to a different hostname, it reads the current host’s entry from `infrastructure.yml` via `inventory_hostname` and the current-host helper filters instead of patching templates with the old name.

## RAM Budget (24GB total)

| Service | Allocated | Notes |
|---|---|---|
| Proxmox host + ZFS ARC | ~15GB | ARC uses remaining RAM as cache |
| LXC 100 (Tailscale) | 512MB | |
| Samba (110) | 512MB | |
| OpenCloud (111) | 1GB | Docker Compose stack |
| Immich (112) | 4GB | Docker + PostgreSQL + ML |
| Gitea (115) | 2GB | Docker + PostgreSQL |
| Garage (113) | 256MB | Rust binary, minimal |
| ai (116) | 512MB | Bifrost + custom proxies (Docker) |
| Infra (120) | 1GB | Technitium DNS + Homepage + Traefik (Docker) |

## Shared Media (`tank-nvme/media`)

`tank-nvme/media` is bind-mounted into Samba (110), OpenCloud (111), and Immich (112) LXCs.

```
Phone → Syncthing/S3Drive → tank-nvme/media → Immich external library (RW, scans periodically)
                                    └→ OpenCloud (read-only view)
                                    └→ Samba (SMB browse)
```

**Post-deploy**: Create the Immich external library in the UI:
1. Admin → External Libraries → Create Library
2. Add path: `/usr/src/app/external`
3. Scan New Library Files

**POSIX ACLs**: `setfacl` grants rwx to UIDs 0, 1000, 101000 on `/mnt/tank-nvme/media` (handles privileged Docker + unprivileged LXC UID mapping).

> **Warning**: Do NOT rename/move files in OpenCloud that Immich has indexed. Immich tracks by path — metadata (albums, faces, descriptions) is lost on rename.

## Networking

- **Local DNS**: Technitium DNS on LXC 120 (`192.168.1.120`) — authoritative for `.internal` zone and public domain split-horizon override. All LXCs use it as primary DNS with `1.1.1.1` as fallback. Upstream: Cloudflare DoH + Google DoH.
- **Routed guest subnet**: `vmbr1` / `192.168.2.0/24` is intentional for app LXCs and the `nixos` VM. Main-LAN package hosts add static routes to routed guest subnets via the Proxmox host, while guests already on `vmbr1` must not route that same subnet back through `192.168.1.234`.
- **NixOS dnsmasq**: The `nixos` VM runs `dnsmasq` with `no-resolv`, forwarding both `*.internal` and `*.<public_domain>` to Technitium (`192.168.1.120`) while sending everything else to public resolvers. This ensures internal clients resolve public hostnames to the ingress IP instead of Cloudflare.
- **Traefik reverse proxy**: On LXC 120. Non-Docker services with `proxy: true` in `infrastructure.yml` render into the Traefik file provider. Package apps expose routes through Traefik labels captured in `generated/docker-app-route-lock.json`. Public TLS uses Cloudflare DNS-01; internal HTTPS uses a repo-managed private CA + wildcard cert generated on the infra host under `/opt/traefik/config/certs/`. HTTPS backends use an insecure `ServersTransport` where needed. Services marked with `sso: true` or `forward_auth` now receive Pocket ID forward-auth on both their public and internal routers.
- **Tailscale split DNS**: Nameserver `192.168.1.120`, domains `internal` and `<public_domain>` — enables `.internal` and public domain resolution on client devices via the same split-horizon override.
- **Ansible ProxyJump**: All LXC SSH goes through Proxmox host as bastion (`ansible_ssh_common_args` generated by the inventory plugin). Includes `StrictHostKeyChecking=accept-new`, connection timeout/retry options, and disabled SSH multiplexing for more stable runs.
- **Static ARP**: `lxc-static-arp.service` on Proxmox host sets permanent ARP entries. **Restarts on every Ansible run** to pick up new LXC MAC addresses after `tofu apply` recreates containers.
- **Garage IP note**: VMID 113 uses IP `.113` on the routed guest subnet (`192.168.2.0/24`).

To remove browser warnings for `.internal`, install the generated CA cert (`/opt/traefik/config/certs/homelab-internal-ca.crt` on host `infra`) into each client device trust store. See `wiki/internal-ca-trust.md` for client-specific steps.

> **Fully automated redeploy**: `tofu apply` → `ansible-playbook site.yml` — no manual SSH key cleanup or package installs needed. Common role includes `sudo` + `openssh-server` in base packages.

## Directory Structure

```
homelab/
├── infrastructure.yml  # Declarative infrastructure spec — hosts, services, packages, and role metadata
├── packages/           # App package catalog — source, SSO, secrets, persistence, values, compose templates
├── terraform/          # OpenTofu — guest provisioning (LXC + VM)
│   ├── main.tf         # Provider config + Debian template + locals (reads infrastructure.yml)
│   ├── variables.tf    # Input variables
│   ├── lxc.tf          # LXC definitions generated from infrastructure.yml
│   ├── vm.tf           # VM definitions generated from infrastructure.yml
│   ├── validation.tf   # Notes on canonical validation ownership
│   └── outputs.tf      # Output IPs and VMIDs
├── ansible/            # Ansible — service configuration
│   ├── ansible.cfg     # Config (vault password file, callback, etc.)
│   ├── site.yml        # Master playbook
│   ├── inventory.yml   # Dynamic inventory source (homelab_infrastructure plugin)
│   ├── infrastructure_helpers.py # Canonical URL/DNS/bookmark plus current-host service/mount helpers
│   ├── infrastructure_spec.py # Shared spec validator/loader
│   ├── validate_infrastructure.py # CLI validator for infrastructure.yml
│   ├── filter_plugins/
│   │   └── homelab.py # Ansible filters exposing the shared helper layer to Jinja templates
│   ├── plugins/
│   │   └── inventory/
│   │       └── homelab_infrastructure.py # Custom inventory plugin (reads infrastructure.yml)
│   ├── requirements.yml # Ansible Galaxy collections
│   ├── group_vars/all/
│   │   ├── vars.yml    # Variable mappings (references vault)
│   │   └── vault.yml   # Encrypted secrets (ansible-vault)
│   └── roles/
│       ├── proxmox-host/ # Host config: ZFS, datastores, boot opts, UID mapping, static ARP, SSH keys
│       ├── sanoid/       # ZFS snapshot automation (runs on host)
│       ├── common/       # Base packages + auto-updates (LXCs)
│       ├── samba/        # Samba + shadow_copy2 config
│       ├── opencloud/    # OpenCloud storage prep for the Docker Compose stack
│       ├── immich/       # Immich service-specific hooks (compose lives in packages/immich)
│       ├── garage/       # Garage S3-compatible storage (Rust)
│       ├── technitium/   # Technitium DNS — API-driven record management
│       ├── homepage/     # Homepage dashboard — static service tiles + Docker discovery + bookmarks
│       ├── traefik/      # Traefik reverse proxy — dynamic file provider generated from infrastructure + route lock
│       └── docker-app/   # Generic package-backed Docker Compose deployment
├── scripts/
│   ├── render_homelab_docs.py # Generated JSON/Markdown operator docs from infrastructure.yml + packages/
│   └── update_docker_app_route_lock.py # Generated package route metadata from compose inputs
├── generated/           # Generated operator and agent artifacts (do not edit manually)
├── Makefile             # Repo-level validation and docs entrypoints
├── wiki/                # Operator and long-form runbooks
│   ├── AGENTS.md        # Agent/operator workflow and generated-state guide
│   ├── PASS_PLAN.md     # Phased cleanup/refactor roadmap and completed-pass log
│   ├── context.md       # Master context reference
│   ├── hardware.md      # Hardware inventory
│   └── nas-setup.md     # Manual Samba setup guide (reference)
├── storage.md          # ZFS pool layout
└── services.md         # Service + guest inventory
```

## Documentation

- `infrastructure.yml` — Declarative infrastructure spec for hosts, services, package assignments, and role mapping
- `packages/` — Package-local source, SSO, secrets, persistence, values, and Compose templates
- `wiki/AGENTS.md` — Agent/operator workflow, validation entrypoint, generated-state map
- `wiki/PASS_PLAN.md` — Canonical pass-by-pass roadmap; use this when continuing phased refactor work
- `wiki/context.md` — Current-state memory for operators and agents, aligned with the current spec contract
- `generated/` — Machine-readable service/host/package/DNS/mount maps plus generated runbooks
- `wiki/hardware.md` — Physical hardware inventory
- `storage.md` — ZFS pools, datasets, Proxmox datastores
- `services.md` — Guest inventory, service roadmap, backup strategy
- `wiki/nas-setup.md` — Step-by-step manual Samba setup guide (reference)

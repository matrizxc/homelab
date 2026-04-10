# Homelab Infrastructure as Code

Proxmox VE homelab managed with **OpenTofu** (provisioning) + **Ansible** (configuration).
All services deployed on **Debian 13 (Trixie)** LXCs.

## Architecture

```
OpenTofu (creates LXCs)  →  Ansible (configures services)
         ↓                            ↓
   Proxmox API               SSH via ProxyJump (Proxmox bastion)
```

| LXC | IP | Service | Storage |
|---|---|---|---|
| samba (110) | 192.168.1.110 | Samba + shadow_copy2 | tank-nvme/files, tank-nvme/media |
| opencloud (111) | 192.168.1.111 | OpenCloud v6.0.0 file sync | tank-nvme/opencloud, tank-nvme/media |
| immich (112) | 192.168.1.112 | Immich photo mgmt (Docker) | tank-nvme/immich, tank-nvme/media |
| garage (113) | 192.168.1.114 | Garage S3 storage | tank-nvme/garage |
| infra (120) | 192.168.1.120 | Technitium DNS + Homepage + Caddy (Docker) | — |

### Single Source of Truth

`infrastructure.yml` at repo root defines all hosts, IPs, VMIDs, ports, services, Docker Compose deployments, and host-level Ansible metadata. It is consumed by:
- **OpenTofu** — `local.infrastructure` in `main.tf`
- **Ansible inventory plugin** — hosts/groups + `ansible_ssh_common_args` + validated per-host role stacks
- **docker-app role** — deploys Docker Compose projects from upstream URLs or local files, with optional Jinja2 patching and env var injection. Auto-installs Docker Engine.
- **All Ansible roles** — ports, paths, and mounts are derived from `infrastructure_config` at runtime:
  - **Technitium DNS** — A records created via HTTP API, port from `infra.services.dns-ui.port`
  - **Homepage** — Dashboard tiles from `services.yaml.j2`, port from `infra.services.homepage.port`
  - **Caddy** — Caddyfile proxy routes from all services with `proxy: true`
  - **Immich** — Docker port binding and volume mounts from `immich.services.web.port` and `immich.mounts`
  - **Samba** — Share definitions from `samba.mounts` (each mount → one share)
  - **OpenCloud** — Port and data path from `opencloud.services.web.port` and `opencloud.mounts`
  - **Garage** — S3/RPC/Admin ports from `garage.services.*.port`, data path from `garage.mounts`
  - **proxmox-host** — ZFS datasets from all hosts' `mounts[*].host`, bind mount ownership from unprivileged hosts
  - **sanoid** — Snapshot dataset list from all hosts' `mounts[*].host`

Host-level Ansible behavior can be declared in `infrastructure.yml`:
- `ansible_roles: [role1, role2]` — explicit role stack for that host (service-specific config like DNS records, Caddyfile, etc.)
- `ansible_common: true|false` — whether to run the `common` role for that host
- `docker_app: [...]` — list of Docker Compose projects to deploy (Docker install, compose download, env generation, volume creation)

To add a new Docker-based service: add a `docker_app` entry in `infrastructure.yml` → validate → `tofu apply` → `ansible-playbook site.yml`. DNS, dashboard, proxy, and compose deployment all update from the same source of truth.

## Prerequisites

- [OpenTofu](https://opentofu.org/docs/intro/install/) >= 1.6
- [Ansible](https://docs.ansible.com/ansible/latest/installation_guide/) >= 9.0 (ansible-core >= 2.16)
- SSH key access to Proxmox host (`ssh-copy-id root@192.168.1.100`)

## Quick Start

### 1. Provision LXCs

```bash
python3 ansible/validate_infrastructure.py

cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your Proxmox password

tofu init
tofu plan
tofu apply
```

### 2. Configure Secrets (Ansible Vault)

```bash
cd ansible

# Validate the canonical infrastructure spec before a run
python3 validate_infrastructure.py

# Create vault password file (used automatically via ansible.cfg)
echo 'your-vault-password' > .vault_password
chmod 600 .vault_password

# Edit vault with your real passwords/secrets
ansible-vault edit group_vars/all/vault.yml
# Secrets: vault_samba_password, vault_immich_db_password, vault_opencloud_jwt_secret, vault_technitium_admin_password
```

### 3. Configure Services

```bash
# Install required Ansible collections
ansible-galaxy collection install -r requirements.yml

# Validate the spec again after edits
python3 validate_infrastructure.py

# Deploy everything (vault password file is configured in ansible.cfg)
ansible-playbook site.yml

# Individual services
ansible-playbook site.yml --tags host      # Proxmox host config
ansible-playbook site.yml --tags samba
ansible-playbook site.yml --tags opencloud
ansible-playbook site.yml --tags immich
ansible-playbook site.yml --tags garage
ansible-playbook site.yml --tags infra       # Technitium DNS + Homepage + Caddy
ansible-playbook site.yml --tags docker-app  # All Docker Compose deployments
```

### 4. Adding a Docker App

Add a `docker_app` entry to the desired host in `infrastructure.yml`:

```yaml
myhost:
  # ...existing host config...
  docker_app:
    - name: myapp
      compose_source: https://raw.githubusercontent.com/org/repo/main/docker-compose.yml
      compose_patch: |
        services:
          myapp:
            ports:
              - "{{ infrastructure_config.hosts.myhost.services.web.port }}:8080"
      env:
        MY_SECRET: "{{ vault_my_secret }}"
      volumes:
        - /data/myapp
```

| Key | Required | Description |
|---|---|---|
| `name` | ✅ | Unique app name on this host (used for directory and handler) |
| `compose_source` | ✅ | Full URL to download, `"local"` for role files, or `"url"` for interactive prompt |
| `compose_patch` | ❌ | Jinja2 template that replaces the downloaded compose (full access to `infrastructure_config` and vault) |
| `env` | ❌ | Dict of env vars written to `.env` (supports Jinja2 for vault refs) |
| `volumes` | ❌ | List of host paths to pre-create as directories |
| `pre_deploy_commands` | ❌ | List of shell commands to run before `docker compose up` |

Apps deploy to `/opt/<hostname>/<name>/`. The `docker-app` role auto-installs Docker Engine via the shared `docker` role dependency. It runs **before** declared `ansible_roles` so service-specific config (DNS records, Caddyfile, Homepage tiles) can reference the running containers.

### 5. Post-Deploy

```bash
# Configure Garage layout (after first start)
# Get the node ID from the ansible output or run:
ssh -o ProxyJump=root@192.168.1.100 root@192.168.1.114 \
  "garage -c /etc/garage/garage.toml status"

# Assign layout and apply
ssh -o ProxyJump=root@192.168.1.100 root@192.168.1.114 \
  "garage -c /etc/garage/garage.toml layout assign -z dc1 -c 1T <node-id>"
ssh -o ProxyJump=root@192.168.1.100 root@192.168.1.114 \
  "garage -c /etc/garage/garage.toml layout apply --version 1"

# Create keys and buckets as needed
ssh -o ProxyJump=root@192.168.1.100 root@192.168.1.114 \
  "garage -c /etc/garage/garage.toml key create s3drive-key"
ssh -o ProxyJump=root@192.168.1.100 root@192.168.1.114 \
  "garage -c /etc/garage/garage.toml bucket create files"
```

> **Note on OpenCloud**: Config is generated by `opencloud init` on first deploy (not templated). The admin password is printed during init. The config lives at `/home/opencloud/.opencloud/config/opencloud.yaml` — do NOT manually template it. Proxied via Caddy at `https://opencloud.internal` using `tls internal`. Key env vars: `OC_URL` (controls web config.json server/theme/OIDC URLs — NOT `OPENCLOUD_URL`), `PROXY_TLS=false` (disables built-in TLS so Caddy can proxy plain HTTP). **Caddy root CA must be trusted on the OpenCloud LXC** (`/usr/local/share/ca-certificates/caddy-root.crt` + `update-ca-certificates`) because the backend makes HTTPS calls to itself for OIDC token verification.

## RAM Budget (24GB total)

| Service | Allocated | Notes |
|---|---|---|
| Proxmox host + ZFS ARC | ~15GB | ARC uses remaining RAM as cache |
| LXC 100 (Tailscale) | 512MB | |
| Samba (110) | 512MB | |
| OpenCloud (111) | 1GB | Go binary, lightweight |
| Immich (112) | 4GB | Docker + PostgreSQL + ML |
| Garage (113) | 256MB | Rust binary, minimal |
| Infra (120) | 1GB | Technitium DNS + Homepage + Caddy (Docker) |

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

- **Local DNS**: Technitium DNS on LXC 120 (`192.168.1.120`) — authoritative for `.internal` zone. All LXCs use it as primary DNS with `1.1.1.1` as fallback. Upstream: Cloudflare DoH + Google DoH.
- **Caddy reverse proxy**: On LXC 120. Services with `proxy: true` in `infrastructure.yml` get clean URLs. Use `proxy_hostname` to override the default hostname (e.g., Homepage → `home.domain`, Technitium UI → `dns.domain`). `tls: dns` in `infrastructure.yml` enables Let's Encrypt via Cloudflare DNS-01. DNS A records for proxied hosts point to Caddy IP. HTTPS backends use `tls` + `tls_insecure_skip_verify` in Caddy transport.
- **Tailscale split DNS**: Nameserver `192.168.1.120`, domain `internal` — enables `.internal` resolution on client devices.
- **Ansible ProxyJump**: All LXC SSH goes through Proxmox host as bastion (`ansible_ssh_common_args` generated by the inventory plugin). Includes `StrictHostKeyChecking=accept-new`, connection timeout/retry options, and disabled SSH multiplexing for more stable runs.
- **Static ARP**: `lxc-static-arp.service` on Proxmox host sets permanent ARP entries. **Restarts on every Ansible run** to pick up new LXC MAC addresses after `tofu apply` recreates containers.
- **Garage IP note**: VMID 113 uses IP `.114` (`.113` conflicted with another device on the LAN)

> **Fully automated redeploy**: `tofu apply` → `ansible-playbook site.yml` — no manual SSH key cleanup or package installs needed. Common role includes `sudo` + `openssh-server` in base packages.

## Directory Structure

```
homelab/
├── infrastructure.yml  # Declarative infrastructure spec — hosts, services, and role metadata
├── terraform/          # OpenTofu — LXC provisioning
│   ├── main.tf         # Provider config + Debian template + locals (reads infrastructure.yml)
│   ├── variables.tf    # Input variables
│   ├── lxc.tf          # LXC definitions generated from infrastructure.yml
│   ├── validation.tf   # Spec guardrails enforced during Terraform validation/planning
│   └── outputs.tf      # Output IPs and VMIDs
├── ansible/            # Ansible — service configuration
│   ├── ansible.cfg     # Config (vault password file, callback, etc.)
│   ├── site.yml        # Master playbook
│   ├── inventory.yml   # Dynamic inventory source (homelab_infrastructure plugin)
│   ├── infrastructure_spec.py # Shared spec validator/loader
│   ├── validate_infrastructure.py # CLI validator for infrastructure.yml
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
│       ├── opencloud/    # OpenCloud v6.0.0 (uses opencloud init, not templated config)
│       ├── immich/       # Immich photo management (Docker Compose)
│       ├── garage/       # Garage S3-compatible storage (Rust)
│       ├── technitium/   # Technitium DNS — Docker + API-driven record management
│       ├── homepage/     # Homepage dashboard — templated from infrastructure.yml
│       ├── caddy/        # Caddy reverse proxy — Caddyfile templated from infrastructure.yml
│       └── docker-app/   # Generic Docker Compose deployment (upstream URLs or local, Jinja2 patching)
├── context.md          # Master context reference
├── hardware.md         # Hardware inventory
├── storage.md          # ZFS pool layout
├── services.md         # Service + LXC inventory
└── nas-setup.md        # Manual Samba setup guide (reference)
```

## Documentation

- `infrastructure.yml` — Declarative infrastructure spec for hosts, services, and role mapping
- `context.md` — Master reference (current state overview)
- `hardware.md` — Physical hardware inventory
- `storage.md` — ZFS pools, datasets, Proxmox datastores
- `services.md` — LXC inventory, service roadmap, backup strategy
- `nas-setup.md` — Step-by-step manual Samba setup guide (reference)

---
title: Garage S3 Storage
type: feature
status: active
updated_at: "2026-04-17"
page_id: feature-garage
source_paths:
  - ansible/roles/garage/tasks/main.yml
  - ansible/roles/garage/handlers/main.yml
  - ansible/roles/garage/templates/garage.toml.j2
  - ansible/roles/garage/templates/garage.service.j2
  - ansible/roles/garage/defaults/main.yml
related:
  - page: concepts/single-source-of-truth.md
    relation: reads
  - page: features/proxmox-host.md
    relation: depends-on
tags: [s3, garage, storage, rust]
quality_score: "0.9"
---

# Garage S3 Storage

Garage is a lightweight S3-compatible object storage server written in Rust. It runs as a native systemd service on LXC 113 (192.168.1.114, VMID 113) — not Docker. All ports and paths come from `infrastructure.yml`.

## Key Details

**Port resolution** (`ansible/roles/garage/tasks/main.yml:7`): Uses `homelab_host_service` filter to resolve `s3` (3900), `rpc` (3901), and `admin` (3902) ports from the spec. Data path from `homelab_host_mount_path`.

**Installation**: Downloads the Garage binary from GitHub releases, installs to `/usr/local/bin/garage`. Creates a `garage` system user.

**RPC secret management**: On first deploy, generates `rpc_secret` via `openssl rand -hex 32`. On subsequent runs, preserves the existing secret from `/etc/garage/garage.toml` to avoid breaking the node.

**Configuration** (`garage.toml.j2`): Template renders S3/RPC/Admin bind addresses, data paths, metadata path, and the rpc_secret.

**Service** (`garage.service.j2`): Systemd unit running `/usr/local/bin/garage -c /etc/garage/garage.toml` as the `garage` user.

**Handlers** (`ansible/roles/garage/handlers/main.yml`): Reloads systemd when unit files change and restarts the Garage service after config updates.

**Post-deploy steps** (manual): After first start, the operator must assign the layout (`garage layout assign -z dc1 -c 1T <node-id>`) and apply it, then create API keys and buckets.

**IP note**: VMID 113 uses IP `.114` because `.113` conflicted with another LAN device.

## Source References

- [garage/tasks/main.yml](../../ansible/roles/garage/tasks/main.yml) — role tasks
- [garage.toml.j2](../../ansible/roles/garage/templates/garage.toml.j2) — config template

## See Also

- [Single Source of Truth](../concepts/single-source-of-truth.md) — port/mount definitions
- [Proxmox Host](../features/proxmox-host.md) — ZFS dataset for garage data
- [Deploy Flow](../flows/deploy-flow.md) — provisioning and role execution order

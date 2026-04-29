---
title: Homepage OpenChamber Card Name and Proxmox Stats
type: bug
status: active
updated_at: "2026-04-29"
page_id: bug-homepage-openchamber-card-stats
source_paths:
  - infrastructure.yml
  - ansible/roles/homepage/templates/services.yaml.j2
  - tests/test_rendered_templates.py
related:
  - page: features/homepage-dashboard.md
    relation: fixed-in
  - page: concepts/single-source-of-truth.md
    relation: uses
tags: [homepage, proxmox, openchamber]
quality_score: "0.98"
---

# Homepage OpenChamber Card Name and Proxmox Stats

OpenChamber is declared as a service on the `nixos` VM in `infrastructure.yml`, but the dashboard should present it as the service alias `openchamber` and still show Proxmox resource stats for VMID 130.

## Cause

`ansible/roles/homepage/templates/services.yaml.j2` built static service names from the physical host plus description, so the OpenChamber tile rendered as `nixos - OpenChamber Web UI` even though the service route uses `proxy_hostname: openchamber`.

The same template emitted `proxmoxType: vm` for `guest_type: vm`. Homepage's Proxmox integration expects Proxmox API resource types, where QEMU VMs are `qemu` and containers are `lxc`, so the card could not resolve stats for the NixOS VM.

## Fix

The service template now prefers `svc.proxy_hostname` as the Homepage card name when present. This keeps aliases like `openchamber` visible while preserving the older host-description naming for non-aliased services.

The template also maps internal `guest_type: vm` to Homepage's expected `proxmoxType: qemu`; LXC hosts continue to render as `lxc`.

## Prevention

`tests/test_rendered_templates.py` now covers an OpenChamber-like proxied VM service. The regression checks that the tile name is `openchamber`, the old `nixos - OpenChamber Web UI` label is absent, and Proxmox stats use `proxmoxType: qemu`.

## Source References

- [infrastructure.yml](/infrastructure.yml) — OpenChamber service metadata and VMID
- [services.yaml.j2](/ansible/roles/homepage/templates/services.yaml.j2) — Homepage static service rendering
- [test_rendered_templates.py](/tests/test_rendered_templates.py) — regression coverage

## See Also

- [Homepage Dashboard](../features/homepage-dashboard.md) — generated dashboard behavior
- [Single Source of Truth](../concepts/single-source-of-truth.md) — infrastructure metadata pattern

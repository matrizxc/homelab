# Proxmox NixOS VM Project

This temp project folder tracks the implementation plan for adding a NixOS VM
with a CachyOS kernel into the current homelab model.

## Goal

Introduce first-class VM support into the existing LXC-focused infrastructure
without breaking current LXC workflows.

## Decisions Locked In

- Bootstrap path: Proxmox template + cloud-init
- New host contract field: `guest_type: lxc|vm` (default remains `lxc`)
- NixOS VM managed by OpenTofu for lifecycle and by NixOS for OS config
- Initial NixOS host values:
  - hostname: `nixos`
  - vmid: `130`
  - template_vmid: `9000`
  - ip: `192.168.1.130`
  - datastore: `tank-fast`
  - cpu: 4 cores
  - ram: 4096 MB
  - disk: 64 GB

## Deliverables

- Mixed guest model in infrastructure spec (`lxc` + `vm`)
- New OpenTofu VM resource path and outputs
- Inventory updates for separate `lxc` and `vm` groups
- NixOS flake/image definitions for Proxmox template generation
- Validation and test coverage for guest type behavior
- Docs updated from LXC-only language to mixed-estate language

## Working Files

- `checklist.md`: file-by-file implementation checklist with acceptance criteria
- `commands.md`: runbook commands for validation, build, import, and verify

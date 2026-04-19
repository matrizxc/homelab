# Implementation Checklist

This checklist is execution-ordered and file-specific.

Status legend:

- [ ] pending
- [~] in progress
- [x] done

## 1) Planning Workspace

- [x] `temp/proxmox-nixos-vm/README.md`
  - Acceptance:
    - Scope, architecture decision, and target defaults documented.
- [x] `temp/proxmox-nixos-vm/checklist.md`
  - Acceptance:
    - File-by-file tasks and acceptance criteria listed.
- [x] `temp/proxmox-nixos-vm/commands.md`
  - Acceptance:
    - Contains exact commands for validate/build/import/apply/verify.

## 2) Infrastructure Model Contract

- [x] `infrastructure.yml`
  - Changes:
    - Add `guest_type` + `template_vmid` to header docs.
    - Add `hosts.nixos` with `guest_type: vm` and template-based settings.
  - Acceptance:
    - Existing hosts remain valid without explicit `guest_type`.
    - New `nixos` host passes schema validation.

- [x] `ansible/infrastructure_spec.py`
  - Changes:
    - Allow new keys: `guest_type`, `template_vmid`.
    - Validate `guest_type` values (`lxc`, `vm`) with default `lxc`.
    - Enforce VM-specific rules (`template_vmid` required, LXC-only keys rejected).
    - Keep proxmox_host rules intact.
  - Acceptance:
    - LXC-only behavior remains unchanged for existing host definitions.
    - VM entries validate with actionable error messages.

## 3) Test Coverage

- [ ] `tests/conftest.py`
  - Changes:
    - Add helper fixture(s) for VM host scenarios.
  - Acceptance:
    - Tests can construct valid minimal VM examples.

- [x] `tests/test_infrastructure_spec.py`
  - Changes:
    - Add positive/negative tests for `guest_type` and `template_vmid`.
    - Add tests for VM restrictions (`mounts`, `docker_app`, `ansible_common`).
  - Acceptance:
    - New rules covered by explicit assertions.

- [x] `tests/test_inventory_contract.py` (new)
  - Changes:
    - Add plugin-level tests for `lxc` and `vm` grouping behavior.
  - Acceptance:
    - VM hosts do not get placed in `lxc`.
    - ProxyJump args applied to both managed guest groups.

## 4) Inventory + Playbook Behavior

- [x] `ansible/plugins/inventory/homelab_infrastructure.py`
  - Changes:
    - Add `vm` group.
    - Classify managed hosts by `guest_type`.
    - Preserve current proxmox_host handling.
  - Acceptance:
    - `ansible-inventory --graph` shows expected group membership.

- [x] `ansible/site.yml`
  - Changes:
    - Clarify LXC-only role stack in comments.
  - Acceptance:
    - `ansible-playbook --syntax-check` remains clean.

- [x] `ansible/roles/proxmox-host/defaults/main.yml`
  - Changes:
    - Filter `lxc_vmids` to only non-VM guests.
  - Acceptance:
    - `pct` tasks never target VM IDs.

## 5) OpenTofu VM Provisioning

- [x] `terraform/variables.tf`
  - Changes:
    - Add `ssh_public_key_path` variable.
  - Acceptance:
    - Variable is typed and documented.

- [x] `terraform/terraform.tfvars.example`
  - Changes:
    - Add `ssh_public_key_path` example.
  - Acceptance:
    - Example tfvars is runnable after filling secrets.

- [x] `terraform/vm.tf` (new)
  - Changes:
    - Add VM resources for `guest_type: vm` hosts.
    - Use clone-from-template + cloud-init networking + ssh keys.
  - Acceptance:
    - `tofu validate` passes.
    - `tofu plan` renders VM create/update for `hosts.nixos`.

- [x] `terraform/lxc.tf`
  - Changes:
    - Exclude VM hosts from `local.lxc_hosts` filter.
  - Acceptance:
    - Existing LXC resources unaffected.

- [x] `terraform/outputs.tf`
  - Changes:
    - Add `vm_ips` + `vm_vmids` outputs.
  - Acceptance:
    - Outputs include VM host map when VM exists.

- [x] `terraform/main.tf`
  - Changes:
    - Update comments from LXC-only wording to guest wording.
  - Acceptance:
    - No behavior change, docs only.

## 6) NixOS Image + Host Config

- [x] `nixos/flake.nix` (new)
  - Changes:
    - Define NixOS config and image build outputs.
    - Include `nix-cachyos-kernel` release input.
  - Acceptance:
    - `nix flake check` succeeds (where available).

- [x] `nixos/hosts/nixos/default.nix` (new)
  - Changes:
    - Host config with qemu guest agent, ssh, cloud-init networking.
    - CachyOS kernel + cache settings.
  - Acceptance:
    - Host builds with selected kernel package.

- [x] `nixos/modules/proxmox-image.nix` (new)
  - Changes:
    - Proxmox image/module settings and serial console defaults.
  - Acceptance:
    - Proxmox image build target resolves.

## 7) Build/Import Runbook

- [x] `Makefile`
  - Changes:
    - Add target for NixOS Proxmox template build.
  - Acceptance:
    - Target executes from repo root without path hacks.

- [x] `scripts/import_nixos_proxmox_template.sh` (new)
  - Changes:
    - Script template import/restore flow for VMID 9000.
  - Acceptance:
    - Script prints deterministic next steps and validates key preconditions.

## 8) Docs + Operator Context

- [x] `README.md`
  - Changes:
    - Move from LXC-only to mixed guest model wording.
    - Document NixOS VM bootstrap flow.
  - Acceptance:
    - Intro and architecture sections no longer claim all services are LXCs.

- [x] `wiki/context.md`
  - Changes:
    - Update state and network notes to include VM path.
  - Acceptance:
    - Context reflects mixed LXC+VM estate accurately.

- [x] `services.md`
  - Changes:
    - Update inventory terminology from LXC-only to guest inventory.
  - Acceptance:
    - Service docs stay semantically correct after VM addition.

## 9) Validate + Rollout

- [ ] `make test`
  - Acceptance:
    - All tests pass.
- [ ] `make validate`
  - Acceptance:
    - Full repo validation contract passes.
- [ ] NixOS template built and imported to Proxmox as template VMID `9000`.
  - Acceptance:
    - `qm config 9000` confirms template and cloud-init compatibility.
- [ ] `cd terraform && tofu plan && tofu apply`
  - Acceptance:
    - `nixos` VM converges in state.
- [ ] Post-apply checks
  - Acceptance:
    - VM reachable over SSH.
    - `qemu-guest-agent` running.
    - `uname -r` reports CachyOS kernel.

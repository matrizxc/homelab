---
title: Common Base Role
type: feature
status: active
updated_at: "2026-04-17"
page_id: feature-common-base-role
source_paths:
  - ansible/roles/common/tasks/main.yml
related:
  - page: features/ansible-playbook-orchestration.md
    relation: orchestrated-by
  - page: flows/deploy-flow.md
    relation: step-in
  - page: concepts/single-source-of-truth.md
    relation: uses
tags: [ansible, baseline, hardening]
quality_score: "0.9"
---

# Common Base Role

The `common` role applies baseline package and OS maintenance settings to managed LXCs before service-specific roles run. It is the default first role in the LXC play unless a host disables `ansible_common`.

## Key Details

**Execution point**: `ansible/site.yml:32` includes `common` before pre-Docker and docker-app roles, so base tools and upgrade policy are in place for later tasks.

**Role tasks** (`ansible/roles/common/tasks/main.yml`):
- Refresh apt metadata with a 1-hour cache window
- Run dist upgrade for system packages
- Install base packages (`curl`, `wget`, `htop`, `nano`, `sudo`, `openssh-server`, `unattended-upgrades`)
- Enable unattended upgrades by writing `/etc/apt/apt.conf.d/20auto-upgrades`

**Scope control**: hosts can opt out by setting `ansible_common: false` in `infrastructure.yml`.

## Source References

- [common/tasks/main.yml](../../ansible/roles/common/tasks/main.yml) — baseline package and upgrade tasks

## See Also

- [Ansible Playbook Orchestration](../features/ansible-playbook-orchestration.md) — where the common role executes in the stack
- [Deploy Flow](../flows/deploy-flow.md) — end-to-end role sequencing
- [Single Source of Truth](../concepts/single-source-of-truth.md) — host-level `ansible_common` control

---
title: OpenChamber Update Automation
type: feature
status: active
updated_at: "2026-05-09"
page_id: feature-openchamber-update-automation
source_paths:
  - README.md
  - Makefile
  - justfile
  - ansible/roles/nixos/tasks/main.yml
  - ansible/group_vars/all/vars.yml
  - ansible/group_vars/all/vault_paths.yml
  - nixos/modules/services/openchamber.nix
  - nixos/modules/services/openchamber-version.txt
  - scripts/migrate_secrets_to_vault.py
  - scripts/update_openchamber_release.py
  - tests/test_update_openchamber_release.py
related:
  - page: flows/deploy-flow.md
    relation: extends
  - page: features/opencode-update-automation.md
    relation: complements
  - page: features/operator-documentation-artifacts.md
    relation: complements
tags: [nixos, openchamber, automation, operations]
quality_score: "0.88"
---

# OpenChamber Update Automation

The repo now pins the OpenChamber npm release used by the `nixos` VM instead of starting whatever `npx` resolves as latest at runtime. The default update path intentionally stays one stable release behind upstream, while still providing an explicit path to jump to the latest stable release.

## Key Details

- `nixos/modules/services/openchamber.nix` now reads the pinned version from `nixos/modules/services/openchamber-version.txt` and starts `@openchamber/web@<version>` explicitly.
- The OpenChamber service reads `UI_PASSWORD` from `/etc/openchamber.env`; Ansible writes that file from `openchamber_ui_password`, which is resolved via Vault path `homelab/data/apps/openchamber/ui_password`.
- `infrastructure.yml` sets `sso: true` on the `openchamber` service, and Traefik applies Pocket ID forward-auth to both the public and internal routers for that service.
- Native OIDC is not currently wired into the OpenChamber service path in this repo, so `UI_PASSWORD` remains as defense in depth for direct/local access while Pocket ID handles edge SSO.
- `scripts/update_openchamber_release.py` reads npm metadata for `@openchamber/web`, filters to stable semver releases, and supports three targets:
  - `previous` (default) — pin one stable release behind npm `latest`
  - `latest` — pin the current npm `latest` stable release
  - `X.Y.Z` or `vX.Y.Z` — pin a specific stable release
- `Makefile` exposes:
  - `make openchamber-update`
  - `make openchamber-update-latest`
- `justfile` exposes:
  - `just openchamber-update`
  - `just openchamber-update-latest`
- The updater changes only the pinned version file. It does not run `nixos-rebuild` automatically so operators can review the diff first.
- `tests/test_update_openchamber_release.py` covers release selection, prerelease filtering, and version-file writes.

## Operator Runbook

From repo root:

```bash
make openchamber-update
git diff -- nixos/modules/services/openchamber-version.txt nixos/modules/services/openchamber.nix
cd nixos
sudo nixos-rebuild switch --flake .#nixos
systemctl status openchamber
```

Update to the latest stable release instead:

```bash
make openchamber-update-latest
```

Pin a specific stable release instead:

```bash
python3 scripts/update_openchamber_release.py 1.10.4
```

Set or rotate the OpenChamber UI password:

```bash
VAULT_ADDR="http://<VAULT_IP>:8200" VAULT_TOKEN="<VAULT_ROOT_OR_ANSIBLE_TOKEN>" \
  vault kv put homelab/apps/openchamber/ui_password value="<OPENCHAMBER_UI_PASSWORD>"
ansible-playbook -i ansible/inventory.yml ansible/site.yml --limit nixos
```

## Source References

- [README.md](../../README.md) — operator-facing OpenChamber update commands
- [Makefile](../../Makefile) — `openchamber-update` and `openchamber-update-latest` targets
- [justfile](../../justfile) — alternate command entrypoints
- [openchamber.nix](../../nixos/modules/services/openchamber.nix) — pinned service startup command
- [ansible/roles/nixos/tasks/main.yml](../../ansible/roles/nixos/tasks/main.yml) — writes `/etc/openchamber.env`
- [infrastructure.yml](../../infrastructure.yml) — `openchamber` service routing and `sso: true` declaration
- [dynamic.yml.j2](../../ansible/roles/traefik/templates/dynamic.yml.j2) — forward-auth on public and internal OpenChamber routers
- [vars.yml](../../ansible/group_vars/all/vars.yml) — `openchamber_ui_password` Vault lookup
- [vault_paths.yml](../../ansible/group_vars/all/vault_paths.yml) — Vault path mapping
- [migrate_secrets_to_vault.py](../../scripts/migrate_secrets_to_vault.py) — includes OpenChamber migration path
- [openchamber-version.txt](../../nixos/modules/services/openchamber-version.txt) — active pinned release
- [update_openchamber_release.py](../../scripts/update_openchamber_release.py) — version selection and pin update logic
- [test_rendered_templates.py](../../tests/test_rendered_templates.py) — regression coverage for internal/public forward-auth routing
- [test_update_openchamber_release.py](../../tests/test_update_openchamber_release.py) — workflow regression coverage

## See Also

- [End-to-End Deploy Flow](../flows/deploy-flow.md) — broader operational deploy sequence
- [Opencode Update Automation](opencode-update-automation.md) — similar NixOS-hosted release pinning workflow
- [Operator Documentation Artifacts](operator-documentation-artifacts.md) — generated/manual docs strategy

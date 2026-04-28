# Generated Operator Runbook

> Auto-generated from `infrastructure.yml`. Regenerate with `make docs`.

## Current Scope

- Managed hosts: 12
- Declared services: 8
- Package routes: 11
- Homepage bookmarks: 1
- Package hosts: actual-budget, ai, gitea, immich, infra, opencloud, sure

## Validation Workflow

```bash
make validate
```

This runs the canonical infrastructure validator, generated-doc freshness checks, `tofu validate`, Ansible inventory rendering, and Ansible syntax checks.
GitHub Actions enforces the same contract on push and pull request runs.

## Deploy Workflow

```bash
cd terraform && tofu plan && tofu apply
cd ../ansible && ansible-playbook -i inventory.yml site.yml
```

For targeted runs, use tags such as `samba`, `opencloud`, `immich`, `garage`, `infra`, or `docker-app`.

## Rollback And Debug

```bash
cd ansible && ansible-inventory -i inventory.yml --graph
cd ansible && ansible-playbook -i inventory.yml site.yml --tags technitium
docker compose ps  # run inside /opt/<app-name> on the target host
systemctl status <service>
```

## Generated Artifacts

- `generated/service-catalog.json`
- `generated/host-inventory.json`
- `generated/dns-proxy-map.json`
- `generated/mount-storage-map.json`
- `generated/package-catalog.json`
- `generated/service-catalog.md`
- `generated/package-catalog.md`
- `generated/operator-runbook.md`

These files are derived from `infrastructure.yml` and should not be edited manually.

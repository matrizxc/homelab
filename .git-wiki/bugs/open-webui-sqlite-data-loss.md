---
title: "Open WebUI SQLite Data Loss"
type: "bug"
status: "active"
updated_at: "2026-04-28"
page_id: "bug-open-webui-sqlite-data-loss"
source_paths:
  - packages/open-webui/compose.yml.j2
  - packages/open-webui/pre-deploy.yml
  - packages/open-webui/post-deploy.yml
related:
  - page: "features/open-webui.md"
    relation: "documents-fix"
  - page: "features/sanoid.md"
    relation: "mitigated-by"
quality_score: "0.98"
---

# Open WebUI SQLite Data Loss

On 2026-04-28 all chats and some runtime config vanished from OpenWebUI. The root cause was an application-level SQLite reset, not an infrastructure bug.

## Timeline

| Time (UTC) | Event |
|---|---|
| 02:00 | ZFS snapshot shows **4 chats**, 16 active models, full config |
| 03:00 | ZFS snapshot shows **0 chats** — DB was reset here |
| 07:35 | `ansible-playbook` recreated the OpenWebUI container (found empty DB) |
| Post-deploy | User noticed missing chats and connections |

## Cause

OpenWebUI uses SQLite for its database. Between 02:00–03:00 UTC the `webui.db` file was silently overwritten or truncated while the container had been running for ~39 hours. The most likely causes:

1. **Internal migration failure** — OpenWebUI ran an Alembic migration that failed and fell back to a fresh database.
2. **Healthcheck restart** — A container healthcheck may have triggered a restart during a DB write, corrupting the file.
3. **Application bug** — OpenWebUI has a known pattern of resetting config when env vars conflict with DB-stored values.

The infrastructure was not at fault:
- The ZFS bind mount (`/mnt/tank-nvme/open-webui` → `/data/open-webui`) was active throughout.
- The `webui.db` file remained present and writable (not a permission issue).
- No `tofu apply` or Ansible change occurred during 02:00–03:00.

## Impact

- **Lost**: 4 chats, chat messages, and any config changes made between 02:00–03:00 UTC.
- **Preserved**: User account, OAuth credentials, model list, ZFS dataset.
- **Recovered**: All data restored from the `autosnap_2026-04-28_02:00:01_hourly` ZFS snapshot.

## Fix

The immediate fix was restoring `webui.db` from the 02:00 ZFS snapshot. The long-term fix was migrating the database to PostgreSQL.

### Immediate fix (ZFS restore)

```bash
# Stop the container
pct exec 116 -- docker stop open-webui

# Restore from ZFS snapshot
zfs clone tank-nvme/open-webui@autosnap_2026-04-28_02:00:01_hourly tank-nvme/open-webui-snap-check
cp /mnt/tank-nvme/open-webui-snap-check/webui.db /mnt/tank-nvme/open-webui/webui.db
chown 1000:1000 /mnt/tank-nvme/open-webui/webui.db*

# Restart container
pct exec 116 -- docker start open-webui
```

### Long-term fix (PostgreSQL migration)

See [Open WebUI](../features/open-webui.md) for the full migration steps. Key improvements:

- **PostgreSQL 16 + pgvector** replaces SQLite — robust WAL, crash recovery, ACID transactions.
- **Daily `pg_dump` backups** at 02:00 UTC, 3-day retention.
- **Pre-deploy backup hook** runs automatically before every `ansible-playbook` that touches OpenWebUI.
- **ZFS snapshots remain** as a secondary safety net.

## Prevention

1. **Never rely solely on SQLite for production data** — migrate to Postgres early.
2. **ZFS snapshots are a safety net, not a backup strategy** — they capture state hourly, but application bugs can corrupt data between snapshots.
3. **Monitor for anomalies** — a simple cron job checking `SELECT count(*) FROM chat` and alerting on drops would have caught this within an hour.
4. **Pre-deploy backups** — the `pre-deploy.yml` hook now backs up the DB before any container recreation.

## Recovery Procedure (if it happens again)

```bash
# Option 1: Restore from pg_dump backup
pct exec 116 -- docker exec -i open-webui-postgres psql -U openwebui -d openwebui < /data/open-webui/.db-backups/openwebui-pg.YYYYMMDD-HHMMSS.sql

# Option 2: Restore from ZFS snapshot (if pg_dump is unavailable)
pct exec 116 -- docker stop open-webui
zfs clone tank-nvme/open-webui@autosnap_<timestamp> /mnt/snap-check
cp /mnt/snap-check/postgres/* /mnt/tank-nvme/open-webui/postgres/
pct exec 116 -- docker start open-webui
```

## Source References

- [packages/open-webui/compose.yml.j2](/packages/open-webui/compose.yml.j2) — PostgreSQL compose template
- [packages/open-webui/pre-deploy.yml](/packages/open-webui/pre-deploy.yml) — pre-deploy backup hook
- [packages/open-webui/post-deploy.yml](/packages/open-webui/post-deploy.yml) — backup script + cron

## See Also

- [Open WebUI](../features/open-webui.md) — full feature documentation
- [Sanoid ZFS Snapshots](../features/sanoid.md) — ZFS snapshot infrastructure

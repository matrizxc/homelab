---
title: "Open WebUI"
type: "feature"
status: "active"
updated_at: "2026-04-28"
page_id: "feature-open-webui"
source_paths:
  - packages/open-webui/package.yml
  - packages/open-webui/compose.yml.j2
  - packages/open-webui/values.yml
  - packages/open-webui/pre-deploy.yml
  - packages/open-webui/post-deploy.yml
related:
  - page: "bugs/open-webui-sqlite-data-loss.md"
    relation: "documents-incident"
  - page: "features/docker-app-role.md"
    relation: "deployed-by"
  - page: "concepts/pocket-id-oidc.md"
    relation: "uses"
  - page: "features/traefik-proxy.md"
    relation: "routes-through"
  - page: "features/sanoid.md"
    relation: "relies-on"
quality_score: "1.0"
---

# Open WebUI

Self-hosted ChatGPT-style web interface running on the `ai` LXC, backed by Bifrost as its OpenAI-compatible API gateway. Provides chat UI, model management, and user sessions with Pocket ID SSO.

## Key Details

- **Host**: `ai` (192.168.2.116, VMID 116)
- **Image**: `ghcr.io/open-webui/open-webui:v0.9.2`
- **URL**: `https://chat.1110836.xyz`
- **Compose template**: `packages/open-webui/compose.yml.j2`
- **Data volume**: `/data/open-webui` (ZFS mount `tank-nvme/open-webui`)
- **Database**: PostgreSQL 16 with pgvector (migrated from SQLite on 2026-04-28)
- **Backup**: daily `pg_dump` at 02:00 UTC, 3-day retention in `/data/open-webui/.db-backups/`

### PostgreSQL Migration (2026-04-28)

The app originally used SQLite stored on the ZFS bind mount. On 2026-04-28 the SQLite DB was silently reset (all chats dropped to 0 between 02:00–03:00 UTC while the container was still running), likely caused by an internal OpenWebUI migration or healthcheck bug. The infrastructure mount and compose config were correct — the loss was at the application layer.

Migration steps taken:
1. Added `postgres` service (`pgvector/pgvector:pg16`) to the compose template with a shared Docker network.
2. Set `DATABASE_URL: postgresql://openwebui@postgres:5432/openwebui` in the OpenWebUI container env.
3. Exposed Postgres port `127.0.0.1:5432` temporarily for the migration script.
4. Ran `docker compose up` with `webui.db` renamed so Alembic created the Postgres schema.
5. Migrated all 41 tables with a custom Python script that handles boolean type coercion (SQLite stores booleans as integers `0`/`1`; Postgres has native `boolean`).
6. Disabled FK checks during bulk insert via `SET session_replication_role = 'replica'`.
7. Reset all `SERIAL` sequences to `MAX(id)+1` after migration.
8. Removed the exposed Postgres port and restored the final compose.
9. Archived the old `webui.db` as `webui.db.migrated-to-postgres.<timestamp>`.

Post-migration verification:
- 4 chats restored
- 16 chat messages restored
- 16 active models
- 1 user (`kelvin.pangjr@gmail.com`)
- 111 model definitions
- Container health: `healthy`

### Backup Strategy

| Layer | Frequency | Retention | Location |
|---|---|---|---|
| `pg_dump` (daily cron) | Daily at 02:00 UTC | 3 days | `/data/open-webui/.db-backups/openwebui-pg.YYYYMMDD-HHMMSS.sql` |
| ZFS snapshots (sanoid) | Hourly / daily / weekly / monthly | Configured in sanoid | `tank-nvme/open-webui@autosnap_*` |
| Pre-deploy backup | Every `ansible-playbook` run | Manual cleanup | Triggered by `packages/open-webui/pre-deploy.yml` |

### Compose Services

- `postgres` — `pgvector/pgvector:pg16` with `POSTGRES_HOST_AUTH_METHOD: trust` (internal Docker network only)
- `open-webui` — main app container with `depends_on: [postgres]`

### SSO

Native OIDC via Pocket ID:
- `ENABLE_OAUTH_SIGNUP: true`
- `ENABLE_LOGIN_FORM: false`
- `ENABLE_PASSWORD_AUTH: false`
- `OAUTH_PROVIDER_NAME: Pocket ID`
- `OPENID_PROVIDER_URL: https://auth.1110836.xyz/.well-known/openid-configuration`

### Model Backend

Bifrost runs on the same `ai` host at `192.168.2.116:8080`, providing an OpenAI-compatible `/v1` endpoint.

## Source References

- [packages/open-webui/compose.yml.j2](/packages/open-webui/compose.yml.j2) — compose template with Postgres service
- [packages/open-webui/package.yml](/packages/open-webui/package.yml) — package metadata, SSO config, persistence
- [packages/open-webui/pre-deploy.yml](/packages/open-webui/pre-deploy.yml) — pre-deploy DB backup hook
- [packages/open-webui/post-deploy.yml](/packages/open-webui/post-deploy.yml) — backup script + daily cron installation

## See Also

- [Open WebUI SQLite Data Loss Incident](../bugs/open-webui-sqlite-data-loss.md) — root cause and timeline
- [Docker App Role](docker-app-role.md) — generic deployment role
- [Pocket ID SSO / OIDC](../concepts/pocket-id-oidc.md) — OIDC provider setup
- [Traefik Reverse Proxy](traefik-proxy.md) — routes `chat.1110836.xyz`
- [Sanoid ZFS Snapshots](sanoid.md) — underlying snapshot infrastructure

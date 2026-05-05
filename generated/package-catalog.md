# Generated Package Catalog

> Auto-generated from `infrastructure.yml` and `packages/`. Public-domain entries use a placeholder because the real value lives in vault.

| Host | Package | Version(s) | SSO | Persistence | Secrets | URLs |
|---|---|---|---|---|---|---|
| actual-budget | actual-budget | actual_budget_version=latest-alpine | native_oidc (pocket-id) | /data/actual-budget | - | https://actual.<public-domain-from-vault> |
| ai | bifrost | bifrost_version=v1.5.0-prerelease5 | none | /opt/bifrost/data | - | https://ai.<public-domain-from-vault> |
| ai | open-webui | open_webui_version=v0.9.2 | native_oidc (pocket-id) | /data/open-webui | - | https://chat.<public-domain-from-vault> |
| ai | circles-proxy | - | none | - | vault_circles_local_api_keys<br>vault_circles_session_cookie<br>vault_circles_refresh_cookie | - |
| gitea | gitea | gitea_version=1.26.0-rootless | native_oidc (pocket-id) | /data/gitea/data<br>/data/gitea/config<br>/data/gitea/postgres | gitea_db_password | https://git.<public-domain-from-vault> |
| gitea | gitea-mirror | gitea_mirror_version=latest | none | /data/gitea-mirror | vault_gitea_mirror_auth_secret | https://git-mirror.<public-domain-from-vault> |
| immich | immich | immich_redis_version=6.2.14-alpine, immich_version=v2.7.5 | native_oidc (pocket-id) | /data/immich/upload<br>/data/immich/postgres | immich_db_password | https://immich.<public-domain-from-vault> |
| infra | technitium | technitium_version=14.0.0 | forward_auth (pocket-id) | /opt/technitium/data | technitium_admin_password | https://dns.<public-domain-from-vault> |
| infra | homepage | homepage_version=v1.8.0 | forward_auth (pocket-id) | /opt/homepage/config | homepage_proxmox_token<br>homepage_proxmox_secret | https://home.<public-domain-from-vault> |
| infra | traefik | traefik_version=v3.5.0 | none | /opt/traefik/config<br>/opt/traefik/data | cloudflare_api_token | - |
| infra | pocket-id | pocket_id_version=v2.5.0 | none | /data/pocket-id | pocket_id_encryption_key<br>pocket_id_api_key | https://auth.<public-domain-from-vault> |
| infra | oauth2-proxy | oauth2_proxy_version=v7.12.0 | native_oidc (pocket-id) | - | - | https://oauth.<public-domain-from-vault> |
| infra | vault | vault_version=latest | native_oidc (pocket-id) | /opt/vault/data<br>/opt/vault/config | - | https://vault.<public-domain-from-vault> |
| opencloud | opencloud | opencloud_version=4.0.5 | native_oidc (pocket-id) | /data/opencloud/config<br>/data/opencloud/data<br>/data/opencloud/apps | opencloud_admin_password | https://opencloud.<public-domain-from-vault> |
| sure | sure | sure_postgres_version=16, sure_redis_version=7-alpine, sure_version=stable | native_oidc (pocket-id) | /data/sure/storage<br>/data/sure/postgres<br>/data/sure/redis | sure_secret_key_base<br>sure_postgres_password | https://sure.<public-domain-from-vault> |

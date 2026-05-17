# Generated Service Catalog

> Auto-generated from `infrastructure.yml`. Public-domain entries use a placeholder because the real value lives in vault.

| Host | Service | Protocol | Port | Route | URLs |
|---|---|---|---|---|---|
| garage | admin | http | 3902 | proxied | https://garage-admin.<public-domain-from-vault> |
| garage | rpc | http | 3901 | direct | http://garage.internal:3901 |
| garage | s3 | http | 3900 | proxied | https://garage-s3.<public-domain-from-vault> |
| garage | web | http | 3903 | proxied | https://garage.<public-domain-from-vault> |
| gitea | gitea-mirror | http | 4321 | proxied | https://gitea-mirror.<public-domain-from-vault> |
| infra | dns | dns | 53 | direct | infra.internal:53/udp<br>infra.internal:53/tcp |
| nixos | openchamber | http | 3000 | proxied | https://openchamber.<public-domain-from-vault> |
| nixos | windsurf-api | http | 3003 | proxied | https://windsurf.<public-domain-from-vault> |
| pve | proxmox-ui | https | 8006 | proxied | https://pve.<public-domain-from-vault> |
| samba | smb | smb | 445 | direct | smb://samba.internal |
| ai | bifrost | http | 8080 | package | https://ai.<public-domain-from-vault> |
| ai | open-webui | http | 3000 | package | https://chat.<public-domain-from-vault> |
| gitea | gitea | http | 3000 | package | https://git.<public-domain-from-vault> |
| gitea | gitea-mirror | http | 4321 | package | https://gitea-mirror.<public-domain-from-vault> |
| immich | immich | http | 2283 | package | https://immich.<public-domain-from-vault> |
| infra | homepage | http | 3000 | package | https://home.<public-domain-from-vault> |
| infra | oauth2-proxy | http | 4180 | package | https://oauth.<public-domain-from-vault> |
| infra | pocket-id | http | 1411 | package | https://auth.<public-domain-from-vault> |
| infra | technitium | http | 5380 | package | https://dns.<public-domain-from-vault> |
| infra | vault | http | 8200 | package | https://vault.<public-domain-from-vault> |
| opencloud | opencloud | http | 9200 | package | https://opencloud.<public-domain-from-vault> |
| sure | actual-budget | http | 5006 | package | https://actual.<public-domain-from-vault> |
| sure | sure | http | 3000 | package | https://sure.<public-domain-from-vault> |

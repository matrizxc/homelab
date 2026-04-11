# Generated Service Catalog

> Auto-generated from `infrastructure.yml`. Public-domain entries use a placeholder because the real value lives in vault.

| Host | Service | Protocol | Port | Route | URLs |
|---|---|---|---|---|---|
| garage | admin | http | 3902 | direct | http://garage.internal:3902 |
| garage | rpc | http | 3901 | direct | http://garage.internal:3901 |
| garage | s3 | http | 3900 | direct | http://garage.internal:3900 |
| immich | web | http | 2283 | proxied | https://immich.<public-domain-from-vault> |
| infra | dns | dns | 53 | direct | infra.internal:53/udp<br>infra.internal:53/tcp |
| infra | dns-ui | http | 5380 | proxied | https://dns.<public-domain-from-vault> |
| infra | homepage | http | 3000 | proxied | https://home.<public-domain-from-vault> |
| opencloud | web | http | 9200 | proxied | https://opencloud.<public-domain-from-vault> |
| pve | proxmox-ui | https | 8006 | proxied | http://pve.internal |
| samba | smb | smb | 445 | direct | smb://samba.internal |

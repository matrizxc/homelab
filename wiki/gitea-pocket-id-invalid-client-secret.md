# Gitea / Pocket ID Invalid Client Secret Incident

## Summary

On 2026-04-29, Gitea SSO failed with:

```text
There was an error processing the authorization request: oauth2: "Invalid client secret".
```

The failure was not fixed by a full OpenTofu and Ansible redeploy because the drift was between Pocket ID's provider-side OIDC client secret and the generated/app-side secret state. After the provider secret was rotated and Gitea was updated, Gitea still failed until the running Gitea process was restarted because it had cached the old OAuth source.

## Components

| Component | Host | State involved |
|-----------|------|----------------|
| Pocket ID | `infra` / `192.168.1.120` | Provider-side OIDC client and hashed secret in `/data/pocket-id/pocket-id.db` |
| Generated client state | `infra` / `192.168.1.120` | Plaintext generated OIDC secrets in `/data/pocket-id/generated-clients.json` |
| Vault | `infra` / `192.168.1.120` | Plaintext generated OIDC secrets under `homelab/data/apps/<app>/...` |
| Gitea | `gitea` / `192.168.1.115` (current live host; target spec moves to `192.168.2.115`) | OAuth source in the Gitea PostgreSQL `login_source` table |

Pocket ID stores the provider-side secret as a hash. You cannot prove provider-side equality by reading the Pocket ID database. The reliable check is a token endpoint request with a fake authorization code: the request should fail after secret validation, not with `invalid client secret`.

## Root Cause

The client secret existed in multiple places:

```text
Pocket ID provider client secret
  must match
/data/pocket-id/generated-clients.json
  must match
Vault homelab/data/apps/gitea/oidc_client_secret
  must match
Gitea login_source OAuth config
```

The first redeploy only re-applied the generated/app-side secret to Gitea. It did not change Pocket ID's provider-side client secret, so the mismatch persisted.

After rotating the provider-side secret and updating Gitea's database, Gitea still failed because the running process retained its old OAuth source in memory. Restarting `gitea` was required.

## Symptoms

Pocket ID logs show a successful authorize flow followed by token exchange failure:

```bash
ssh root@192.168.1.120 'docker logs --since 10m pocket-id 2>&1 | grep -i "invalid client secret"'
```

Gitea logs show the callback failure:

```bash
ssh root@192.168.1.115 'docker logs --since 10m gitea 2>&1 | grep -i "Invalid client secret"'
```

The Gitea client ID involved in this incident was:

```text
ad022846-a0fb-4b65-a891-ce2cd101aa1d
```

## What Does Not Prove It Is Fixed

A full redeploy alone does not prove the provider-side secret matches. `tofu apply` can be `0 added, 0 changed, 0 destroyed`, and Ansible can complete successfully while Pocket ID still rejects the token request.

Matching fingerprints between Gitea's `login_source` secret and `/data/pocket-id/generated-clients.json` only proves the app-side state is synchronized. It does not prove Pocket ID's hashed provider-side secret matches that plaintext.

## Definitive Validation

Run this from the Gitea host. It reads Gitea's stored OAuth source, submits a fake authorization code to Pocket ID, and verifies the failure occurs after client-secret validation.

Expected result:

```text
gitea_host_token_check_status=400
gitea_host_client_secret_validation=passed
token_check_failed_after_secret_validation=true
```

Command:

```bash
ssh root@192.168.1.115 'python3 - <<'"'"'PY'"'"'
import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request

CLIENT_ID = "ad022846-a0fb-4b65-a891-ce2cd101aa1d"
sql = "select cfg from login_source where name=$$pocket-id$$ order by id limit 1"
proc = subprocess.run(
    ["docker", "exec", "gitea-db", "psql", "-U", "gitea", "-d", "gitea", "-tA", "-c", sql],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    check=False,
)
if proc.returncode != 0:
    print(proc.stdout.strip())
    raise SystemExit(proc.returncode)

secret = json.loads(proc.stdout.strip()).get("ClientSecret", "")
form = urllib.parse.urlencode({
    "grant_type": "authorization_code",
    "code": "not-a-real-code",
    "redirect_uri": "https://git.1110836.xyz/user/oauth2/pocket-id/callback",
    "client_id": CLIENT_ID,
    "client_secret": secret,
}).encode("utf-8")
req = urllib.request.Request(
    "https://auth.1110836.xyz/api/oidc/token",
    data=form,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        print(f"gitea_host_token_check_status={resp.status}")
except urllib.error.HTTPError as exc:
    body = exc.read().decode("utf-8", errors="replace").lower()
    print(f"gitea_host_token_check_status={exc.code}")
    if "invalid client secret" in body:
        print("gitea_host_client_secret_validation=failed")
        raise SystemExit(1)
    print("gitea_host_client_secret_validation=passed")
    print("token_check_failed_after_secret_validation=true")
PY'
```

## Remediation Runbook

Use this when Gitea and generated state agree but Pocket ID still returns `invalid client secret`.

1. Rotate the Gitea client secret in Pocket ID.
2. Persist the same plaintext secret to `/data/pocket-id/generated-clients.json`.
3. Persist the same plaintext secret to Vault at `homelab/data/apps/gitea/oidc_client_secret`.
4. Re-run Gitea's Docker app deployment so `gitea admin auth update-oauth` writes the new secret to Gitea.
5. Restart the `gitea` container so Gitea reloads the OAuth source.
6. Run the definitive token endpoint validation above.
7. Start a new browser login flow; do not reuse an old callback URL or stale failed auth page.

Emergency rotation command, run from the workstation:

```bash
ssh root@192.168.1.120 'python3 - <<'"'"'PY'"'"'
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import shutil
from urllib import request

CLIENT_ID = "ad022846-a0fb-4b65-a891-ce2cd101aa1d"
PACKAGE = "gitea"
VAULT_ADDR = "http://127.0.0.1:8200"
POCKET_ID_API = "http://127.0.0.1:1411"
TOKENS_PATH = pathlib.Path("/opt/vault/bootstrap/tokens.json")
STATE_PATH = pathlib.Path("/data/pocket-id/generated-clients.json")
VAULT_SECRET_PATH = "data/apps/gitea/oidc_client_secret"
VAULT_CLIENT_ID_PATH = "data/apps/gitea/oidc_client_id"

def http_json(method: str, url: str, headers: dict[str, str], payload: dict | None = None) -> dict:
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers = dict(headers)
        headers["Content-Type"] = "application/json"
    req = request.Request(url, data=body, headers=headers, method=method)
    with request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw) if raw else {}

def vault_get_value(token: str, path: str) -> str:
    data = http_json("GET", f"{VAULT_ADDR}/v1/homelab/{path}", {"X-Vault-Token": token})
    return str(data.get("data", {}).get("data", {}).get("value", "")).strip()

def vault_put_value(token: str, path: str, value: str) -> None:
    http_json(
        "POST",
        f"{VAULT_ADDR}/v1/homelab/{path}",
        {"X-Vault-Token": token},
        {"data": {"value": value}},
    )

tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
vault_token = str(tokens.get("ansible_token", "")).strip()
if not vault_token:
    raise SystemExit("missing ansible Vault token")

api_key = vault_get_value(vault_token, "data/apps/pocket-id/api_key")
if not api_key:
    raise SystemExit("missing Pocket ID API key in Vault")

response = http_json(
    "POST",
    f"{POCKET_ID_API}/api/oidc/clients/{CLIENT_ID}/secret",
    {"X-API-KEY": api_key},
)
new_secret = str(response.get("secret", "")).strip()
if not new_secret:
    raise SystemExit("Pocket ID did not return a new Gitea client secret")

timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S")
backup = STATE_PATH.with_name(f"{STATE_PATH.name}.{timestamp}.bak")
shutil.copy2(STATE_PATH, backup)
state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
entry = state.setdefault("clients", {}).setdefault(PACKAGE, {})
entry["client_id"] = CLIENT_ID
entry["client_secret"] = new_secret
STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
STATE_PATH.chmod(0o600)

vault_put_value(vault_token, VAULT_CLIENT_ID_PATH, CLIENT_ID)
vault_put_value(vault_token, VAULT_SECRET_PATH, new_secret)

fingerprint = hashlib.sha256(new_secret.encode()).hexdigest()[:16]
print(f"rotated_gitea_secret=true secret_len={len(new_secret)} secret_sha256_16={fingerprint} state_backup={backup.name}")
PY'
```

Then update and restart Gitea:

```bash
cd ansible
ANSIBLE_LOCAL_TEMP="../.tmp/ansible-local" TMPDIR="../.tmp" \
  ansible-playbook -i inventory.yml site.yml --limit gitea --tags docker-app

ssh root@192.168.1.115 'docker restart gitea'
```

## Permanent Fixes Added

`packages/pocket-id/files/setup-pocket-id-clients.py` now restores missing generated secrets from Vault before generating anything new. If an existing private Pocket ID client has no stored secret in generated state or Vault, the script refuses to rotate it automatically.

`packages/gitea/post-deploy.yml` now restarts `gitea` after the OAuth source is updated. This prevents the Gitea process from keeping a stale in-memory OAuth source.

`tests/test_pocket_id_client_setup.py` covers the fail-safe behavior for existing private clients and OAuth2 Proxy cookie-secret restoration.

## Data Safety

This incident does not require deleting or recreating any LXC, VM, volume, ZFS dataset, or app data path. The remediation only changes OIDC client secrets, Gitea auth-source configuration, and restarts the Gitea container.

Do not run destructive Terraform/OpenTofu actions to fix this class of problem.

## Rollback Notes

The rotation script creates a timestamped backup next to `/data/pocket-id/generated-clients.json`. Restoring that file alone is not a complete rollback if Pocket ID's provider-side secret has already been rotated. If a bad rotation occurs, rotate the Pocket ID provider secret again and push that new value through generated state, Vault, and Gitea.

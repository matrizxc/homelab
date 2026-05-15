#!/usr/bin/env python3
"""Verify Vault-backed secrets without printing secret values.

The script decrypts the local Ansible Vault fallback file, reads the matching
Vault KV v2 entries, and compares SHA-256 digests. It reports only status:
match, mismatch, vault_only, fallback_only, or missing_both.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib import error, request

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"

# Keep this aligned with scripts/migrate_secrets_to_vault.py and
# ansible/group_vars/all/vault_paths.yml.
SECRET_MAP: dict[str, str] = {
    "vault_public_domain": "bootstrap/public_domain",
    "vault_cloudflare_api_token": "common/cloudflare_api_token",
    "vault_samba_password": "apps/samba/password",
    "vault_immich_db_password": "apps/immich/db_password",
    "vault_immich_oidc_client_id": "apps/immich/oidc_client_id",
    "vault_immich_oidc_client_secret": "apps/immich/oidc_client_secret",
    "vault_gitea_db_password": "apps/gitea/db_password",
    "vault_gitea_oidc_client_id": "apps/gitea/oidc_client_id",
    "vault_gitea_oidc_client_secret": "apps/gitea/oidc_client_secret",
    "vault_gitea_mirror_auth_secret": "apps/gitea-mirror",
    "vault_vault_oidc_client_id": "apps/vault/oidc_client_id",
    "vault_vault_oidc_client_secret": "apps/vault/oidc_client_secret",
    "vault_sure_secret_key_base": "apps/sure/secret_key_base",
    "vault_sure_postgres_password": "apps/sure/postgres_password",
    "vault_sure_oidc_client_id": "apps/sure/oidc_client_id",
    "vault_sure_oidc_client_secret": "apps/sure/oidc_client_secret",
    "vault_proxmox_oidc_client_id": "apps/proxmox/oidc_client_id",
    "vault_proxmox_oidc_client_secret": "apps/proxmox/oidc_client_secret",
    "vault_opencloud_admin_password": "apps/opencloud/admin_password",
    "vault_opencloud_oidc_client_id": "apps/opencloud/oidc_client_id",
    "vault_opencloud_oidc_client_secret": "apps/opencloud/oidc_client_secret",
    "vault_actual_budget_oidc_client_id": "apps/actual-budget/oidc_client_id",
    "vault_actual_budget_oidc_client_secret": "apps/actual-budget/oidc_client_secret",
    "vault_technitium_admin_password": "apps/technitium/admin_password",
    "vault_pocket_id_encryption_key": "apps/pocket-id/encryption_key",
    "vault_pocket_id_api_key": "apps/pocket-id/api_key",
    "vault_homepage_proxmox_token": "apps/homepage/proxmox_token",
    "vault_homepage_proxmox_secret": "apps/homepage/proxmox_secret",
    "vault_oauth2_proxy_client_id": "apps/oauth2-proxy/client_id",
    "vault_oauth2_proxy_client_secret": "apps/oauth2-proxy/client_secret",
    "vault_oauth2_proxy_cookie_secret": "apps/oauth2-proxy/cookie_secret",
    "vault_open_webui_db_password": "apps/open-webui/db_password",
    "vault_openchamber_ui_password": "apps/openchamber/ui_password",
    "vault_circles_local_api_keys": "apps/circles-proxy/local_api_keys",
    "vault_circles_session_cookie": "apps/circles-proxy/session_cookie",
    "vault_circles_refresh_cookie": "apps/circles-proxy/refresh_cookie",
    "vault_circles_verify_url": "apps/circles-proxy/verify_url",
    "vault_circles_refresh_url": "apps/circles-proxy/refresh_url",
    "vault_tailscale_auth_key": "bootstrap/tailscale_auth_key",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check Vault secret presence and fallback parity without printing values."
    )
    parser.add_argument(
        "--vault-file",
        default=str(ANSIBLE_DIR / "group_vars" / "all" / "vault.yml"),
        help="Encrypted Ansible Vault fallback file.",
    )
    parser.add_argument(
        "--vault-addr",
        default="http://192.168.1.120:8200",
        help="Vault HTTP address reachable from the execution target.",
    )
    parser.add_argument(
        "--ssh-host",
        default="coder@192.168.2.130",
        help="Optional remote host used to reach Vault; default is the nixos VM.",
    )
    parser.add_argument(
        "--ssh-jump",
        default="root@192.168.1.234",
        help="Optional SSH ProxyJump host; default is the Proxmox host.",
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="Check Vault directly from this machine instead of via SSH.",
    )
    parser.add_argument(
        "--skip-health",
        action="store_true",
        help="Skip the Vault health probe.",
    )
    parser.add_argument(
        "--vault-token-var",
        default="vault_ansible_token",
        help="Variable in the Ansible Vault file containing the Vault token.",
    )
    parser.add_argument(
        "--fail-on",
        choices=["mismatch", "missing", "any"],
        default="mismatch",
        help="Exit non-zero on mismatch only, missing entries, or any non-match.",
    )
    return parser.parse_args()


def load_ansible_vault(path: Path) -> dict[str, Any]:
    env = {
        **os.environ,
        "ANSIBLE_LOCAL_TEMP": os.environ.get("ANSIBLE_LOCAL_TEMP", "/private/tmp/ansible-local"),
        "TMPDIR": os.environ.get("TMPDIR", "/private/tmp"),
    }
    result = subprocess.run(
        ["ansible-vault", "view", str(path)],
        cwd=ANSIBLE_DIR,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ansible-vault view failed")
    loaded = yaml.safe_load(result.stdout) or {}
    if not isinstance(loaded, dict):
        raise RuntimeError(f"{path} did not decrypt to a YAML mapping")
    return loaded


def is_present(value: Any) -> bool:
    return value is not None and str(value).strip() not in ("", "ci-placeholder")


def sha256_text(value: Any) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def vault_read_hashes_direct(vault_addr: str, token: str, paths: list[str]) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for path in paths:
        req = request.Request(
            f"{vault_addr.rstrip('/')}/v1/homelab/data/{path}",
            headers={"X-Vault-Token": token},
            method="GET",
        )
        try:
            with request.urlopen(req, timeout=10) as response:  # noqa: S310
                payload = json.loads(response.read().decode("utf-8"))
        except error.HTTPError:
            results[path] = {"present": False}
            continue
        except Exception:
            results[path] = {"present": False}
            continue
        value = payload.get("data", {}).get("data", {}).get("value")
        if value in (None, ""):
            results[path] = {"present": False}
        else:
            results[path] = {"present": True, "sha256": sha256_text(value)}
    return results


def remote_probe_script() -> str:
    return """
import hashlib
import json
import sys
from urllib import error, request

payload = json.load(sys.stdin)
vault_addr = payload["vault_addr"].rstrip("/")
token = payload["token"]
paths = payload["paths"]
skip_health = payload["skip_health"]

output = {"health": None, "secrets": {}}

if not skip_health:
    try:
        with request.urlopen(f"{vault_addr}/v1/sys/health", timeout=10) as response:
            health = json.loads(response.read().decode("utf-8"))
        output["health"] = {
            "initialized": bool(health.get("initialized")),
            "sealed": bool(health.get("sealed")),
            "standby": bool(health.get("standby")),
        }
    except Exception as exc:
        output["health"] = {"error": str(exc)}

for path in paths:
    req = request.Request(
        f"{vault_addr}/v1/homelab/data/{path}",
        headers={"X-Vault-Token": token},
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        output["secrets"][path] = {"present": False, "http_status": exc.code}
        continue
    except Exception as exc:
        output["secrets"][path] = {"present": False, "error": str(exc)}
        continue
    value = data.get("data", {}).get("data", {}).get("value")
    if value in (None, ""):
        output["secrets"][path] = {"present": False}
    else:
        output["secrets"][path] = {
            "present": True,
            "sha256": hashlib.sha256(str(value).encode("utf-8")).hexdigest(),
        }

print(json.dumps(output, sort_keys=True))
"""


def ssh_command(host: str, jump: str | None, encoded_script: str) -> list[str]:
    command = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=8",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
    ]
    if jump:
        command.extend(["-J", jump])
    command.append(host)
    command.append(
        "/run/current-system/sw/bin/python3 -c "
        + repr(f"import base64; exec(base64.b64decode('{encoded_script}'))")
    )
    return command


def vault_read_hashes_remote(
    vault_addr: str,
    token: str,
    paths: list[str],
    host: str,
    jump: str | None,
    skip_health: bool,
) -> tuple[dict[str, Any] | None, dict[str, dict[str, Any]]]:
    encoded = base64.b64encode(remote_probe_script().encode("utf-8")).decode("ascii")
    payload = json.dumps(
        {
            "vault_addr": vault_addr,
            "token": token,
            "paths": paths,
            "skip_health": skip_health,
        }
    )
    result = subprocess.run(
        ssh_command(host, jump, encoded),
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "remote Vault check failed")
    output = json.loads(result.stdout)
    return output.get("health"), output["secrets"]


def status_for(fallback: Any, vault: dict[str, Any]) -> str:
    fallback_present = is_present(fallback)
    vault_present = bool(vault.get("present"))
    if not fallback_present and not vault_present:
        return "missing_both"
    if not fallback_present:
        return "vault_only"
    if not vault_present:
        return "fallback_only"
    return "match" if sha256_text(fallback) == vault.get("sha256") else "mismatch"


def should_fail(statuses: list[str], fail_on: str) -> bool:
    if fail_on == "mismatch":
        return "mismatch" in statuses
    if fail_on == "missing":
        return any(status in {"mismatch", "fallback_only", "missing_both"} for status in statuses)
    return any(status != "match" for status in statuses)


def main() -> int:
    args = parse_args()
    vault_vars = load_ansible_vault(Path(args.vault_file))
    token = str(vault_vars.get(args.vault_token_var, "")).strip()
    if not token or token == "ci-placeholder":
        raise RuntimeError(f"{args.vault_token_var} is missing or placeholder")

    paths = list(SECRET_MAP.values())
    if args.direct:
        health = None
        vault_results = vault_read_hashes_direct(args.vault_addr, token, paths)
    else:
        health, vault_results = vault_read_hashes_remote(
            args.vault_addr,
            token,
            paths,
            args.ssh_host,
            args.ssh_jump,
            args.skip_health,
        )

    if health:
        if "error" in health:
            print(f"Vault health: error={health['error']}")
        else:
            print(
                "Vault health: "
                f"initialized={health['initialized']} "
                f"sealed={health['sealed']} "
                f"standby={health['standby']}"
            )

    statuses = []
    for var_name, path in SECRET_MAP.items():
        status = status_for(vault_vars.get(var_name), vault_results.get(path, {"present": False}))
        statuses.append(status)
        print(f"{var_name} -> {path}: {status}")

    summary: dict[str, int] = {}
    for status in statuses:
        summary[status] = summary.get(status, 0) + 1
    print("SUMMARY " + " ".join(f"{key}={summary[key]}" for key in sorted(summary)))
    return 1 if should_fail(statuses, args.fail_on) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

#!/usr/bin/env python3
"""Migrate local fallback secrets into HashiCorp Vault safely.

Sources:
  - ansible/group_vars/all/vault.yml
  - terraform/terraform.tfvars

The script writes KV v2 secrets under homelab/ with field name "value".
It never prints secret values. By default it is a dry run; pass --apply to
write missing Vault entries. Existing differing Vault values are reported as
drift and are not overwritten unless --force is also supplied.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import ssl
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib import error, request

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"

# One-time migration: accept self-signed/private TLS certs
_SSL_CTX = ssl._create_unverified_context()

# Mapping: fallback variable name -> Vault KV v2 logical path.
# For CLI usage these are addressed as homelab/<path>.
# For HTTP API usage these are addressed as /v1/homelab/data/<path>.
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
        description="Plan or apply migration of local fallback secrets into Vault."
    )
    parser.add_argument(
        "--vault-file",
        default=str(ANSIBLE_DIR / "group_vars" / "all" / "vault.yml"),
        help="Encrypted Ansible Vault fallback file.",
    )
    parser.add_argument(
        "--tfvars-file",
        default=str(REPO_ROOT / "terraform" / "terraform.tfvars"),
        help="Optional terraform.tfvars source; string assignments override vault.yml values.",
    )
    parser.add_argument(
        "--vault-addr",
        default=os.environ.get("VAULT_ADDR", "http://192.168.1.120:8200"),
        help="Vault HTTP address reachable from the execution target.",
    )
    parser.add_argument(
        "--vault-token-var",
        default="vault_ansible_token",
        help="Fallback variable to use as read token when VAULT_TOKEN is not set.",
    )
    parser.add_argument(
        "--ssh-host",
        default="coder@192.168.2.130",
        help="Remote host used to reach Vault; default is the nixos VM.",
    )
    parser.add_argument(
        "--ssh-jump",
        default="root@192.168.1.234",
        help="SSH ProxyJump host; default is the Proxmox host.",
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="Talk to Vault directly from this machine instead of via SSH.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write planned create operations to Vault.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="With --apply, overwrite Vault values that differ from local fallback.",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="VAR_OR_PATH",
        help="Limit migration to a fallback variable or Vault path. May be repeated.",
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


def parse_tfvars(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not path.exists():
        return result
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, rest = line.partition("=")
        value = rest.strip()
        if value.startswith(("\"", "'")) and value.endswith(("\"", "'")):
            value = value[1:-1]
        result[key.strip()] = value
    return result


def is_present(value: Any) -> bool:
    return value is not None and str(value).strip() not in ("", "ci-placeholder")


def sha256_text(value: Any) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def selected_secret_map(selectors: list[str]) -> dict[str, str]:
    if not selectors:
        return dict(SECRET_MAP)
    selected: dict[str, str] = {}
    matched: set[str] = set()
    wanted = set(selectors)
    for var_name, path in SECRET_MAP.items():
        candidates = {var_name, path, f"homelab/{path}"}
        if candidates & wanted:
            selected[var_name] = path
            matched.update(candidates & wanted)
    missing = sorted(wanted - matched)
    if missing:
        raise RuntimeError(f"unknown --only selector(s): {', '.join(missing)}")
    return selected


def api_path(path: str) -> str:
    return f"data/{path}"


def read_vault_direct(vault_addr: str, token: str, paths: list[str]) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for path in paths:
        req = request.Request(
            f"{vault_addr.rstrip('/')}/v1/homelab/{api_path(path)}",
            headers={"X-Vault-Token": token},
            method="GET",
        )
        try:
            with request.urlopen(req, timeout=10) as response:  # noqa: S310
                payload = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            results[path] = {"present": False, "http_status": exc.code}
            continue
        except Exception as exc:
            results[path] = {"present": False, "error": str(exc)}
            continue
        value = payload.get("data", {}).get("data", {}).get("value")
        if value in (None, ""):
            results[path] = {"present": False}
        else:
            results[path] = {"present": True, "sha256": sha256_text(value)}
    return results


def write_vault_direct(vault_addr: str, token: str, path: str, value: str) -> None:
    payload = json.dumps({"data": {"value": value}}).encode("utf-8")
    req = request.Request(
        f"{vault_addr.rstrip('/')}/v1/homelab/{api_path(path)}",
        data=payload,
        headers={"X-Vault-Token": token, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30, context=_SSL_CTX) as response:
            response.read()
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        raise RuntimeError(f"Vault write failed for homelab/{path}: HTTP {exc.code}: {body}") from exc


def remote_worker_script() -> str:
    return """
import hashlib
import json
import sys
from urllib import error, request

payload = json.load(sys.stdin)
mode = payload["mode"]
vault_addr = payload["vault_addr"].rstrip("/")
token = payload["token"]

def api_path(path):
    return "data/" + path

def read_one(path):
    req = request.Request(
        f"{vault_addr}/v1/homelab/{api_path(path)}",
        headers={"X-Vault-Token": token},
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        return {"present": False, "http_status": exc.code}
    except Exception as exc:
        return {"present": False, "error": str(exc)}
    value = payload.get("data", {}).get("data", {}).get("value")
    if value in (None, ""):
        return {"present": False}
    return {"present": True, "sha256": hashlib.sha256(str(value).encode("utf-8")).hexdigest()}

def write_one(path, value):
    req = request.Request(
        f"{vault_addr}/v1/homelab/{api_path(path)}",
        data=json.dumps({"data": {"value": value}}).encode("utf-8"),
        headers={"X-Vault-Token": token, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as response:
            response.read()
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        return {"ok": False, "error": f"HTTP {exc.code}: {body}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True}

if mode == "read":
    print(json.dumps({path: read_one(path) for path in payload["paths"]}, sort_keys=True))
elif mode == "write":
    result = {}
    for item in payload["items"]:
        result[item["path"]] = write_one(item["path"], item["value"])
    print(json.dumps(result, sort_keys=True))
else:
    raise SystemExit(f"unknown mode: {mode}")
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


def run_remote(
    host: str,
    jump: str | None,
    payload: dict[str, Any],
) -> dict[str, Any]:
    encoded = base64.b64encode(remote_worker_script().encode("utf-8")).decode("ascii")
    result = subprocess.run(
        ssh_command(host, jump, encoded),
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "remote Vault operation failed")
    return json.loads(result.stdout)


def read_vault_remote(
    vault_addr: str,
    token: str,
    paths: list[str],
    host: str,
    jump: str | None,
) -> dict[str, dict[str, Any]]:
    return run_remote(
        host,
        jump,
        {"mode": "read", "vault_addr": vault_addr, "token": token, "paths": paths},
    )


def write_vault_remote(
    vault_addr: str,
    token: str,
    items: list[dict[str, str]],
    host: str,
    jump: str | None,
) -> dict[str, dict[str, Any]]:
    return run_remote(
        host,
        jump,
        {"mode": "write", "vault_addr": vault_addr, "token": token, "items": items},
    )


def plan_action(source_value: Any, vault_entry: dict[str, Any], force: bool) -> str:
    if not is_present(source_value):
        return "skip_source_missing"
    if not vault_entry.get("present"):
        return "create"
    if sha256_text(source_value) == vault_entry.get("sha256"):
        return "unchanged"
    return "overwrite" if force else "drift"


def print_plan(rows: list[tuple[str, str, str]]) -> None:
    for var_name, path, action in rows:
        print(f"{var_name} -> homelab/{path}: {action}")


def main() -> int:
    args = parse_args()
    secret_map = selected_secret_map(args.only)

    print(f"Vault address: {args.vault_addr.rstrip('/')}")
    print(f"Reading Ansible vault: {args.vault_file}")
    vault_vars = load_ansible_vault(Path(args.vault_file))

    print(f"Reading tfvars: {args.tfvars_file}")
    tfvars = parse_tfvars(Path(args.tfvars_file))

    all_vars: dict[str, Any] = {}
    all_vars.update(vault_vars)
    all_vars.update(tfvars)

    token = os.environ.get("VAULT_TOKEN", "").strip()
    token_source = "VAULT_TOKEN"
    if not token:
        _token_path = Path.home() / ".vault-token"
        if _token_path.exists():
            token = _token_path.read_text(encoding="utf-8").strip()
            token_source = "~/.vault-token"
    if not token:
        token = str(vault_vars.get(args.vault_token_var, "")).strip()
        token_source = args.vault_token_var
    if not token or token == "ci-placeholder":
        raise RuntimeError("VAULT_TOKEN is required, or a usable fallback token must exist")
    if args.apply and token_source != "VAULT_TOKEN":
        raise RuntimeError("Set VAULT_TOKEN explicitly for --apply so write authority is intentional")

    migrated = 0
    skipped = 0
    forbidden = 0

    paths = list(secret_map.values())
    if args.direct:
        vault_state = read_vault_direct(args.vault_addr, token, paths)
    else:
        vault_state = read_vault_remote(args.vault_addr, token, paths, args.ssh_host, args.ssh_jump)

    plan: list[tuple[str, str, str]] = []
    for var_name, path in secret_map.items():
        plan.append((var_name, path, plan_action(all_vars.get(var_name), vault_state.get(path, {}), args.force)))

    print("\nPlan:")
    print_plan(plan)

    summary: dict[str, int] = {}
    for _, _, action in plan:
        summary[action] = summary.get(action, 0) + 1
    print("\nSUMMARY " + " ".join(f"{key}={summary[key]}" for key in sorted(summary)))

    write_actions = {"create", "overwrite"}
    write_items = [
        {"path": path, "value": str(all_vars[var_name])}
        for var_name, path, action in plan
        if action in write_actions
    ]

    if not args.apply:
        print("\nDry run only. Re-run with --apply to write create actions; add --force to overwrite drift.")
        return 0

    if not write_items:
        print("\nNothing to write.")
        return 0

    print(f"\nApplying {len(write_items)} Vault write(s)...")
    if args.direct:
        for item in write_items:
            try:
                write_vault_direct(args.vault_addr, token, item["path"], item["value"])
                print(f"written: homelab/{item['path']}")
                migrated += 1
            except RuntimeError as exc:
                err = str(exc)
                if "permission denied" in err or "403" in err:
                    print(f"  FORBIDDEN homelab/{item['path']} (needs root token)")
                    forbidden += 1
                else:
                    raise
    else:
        results = write_vault_remote(args.vault_addr, token, write_items, args.ssh_host, args.ssh_jump)
        failures = []
        for item in write_items:
            result = results.get(item["path"], {})
            if result.get("ok"):
                print(f"written: homelab/{item['path']}")
                migrated += 1
            else:
                err = result.get("error", "unknown error")
                if "permission denied" in err or "403" in err:
                    print(f"  FORBIDDEN homelab/{item['path']} (needs root token)")
                    forbidden += 1
                else:
                    failures.append(f"homelab/{item['path']}: {err}")
        if failures:
            raise RuntimeError("; ".join(failures))

    skipped = summary.get("skip_source_missing", 0) + summary.get("unchanged", 0) + summary.get("drift", 0)
    print(f"\nDone. Migrated: {migrated}, Skipped: {skipped}, Forbidden: {forbidden}")
    print("\nNext step: python3 scripts/check_vault_secrets.py")
    print("  1. Verify with: vault kv list homelab/data/apps")
    print("  2. Update ansible/group_vars/all/vars.yml to use Vault lookups")
    print("  3. Remove migrated secrets from ansible/group_vars/all/vault.yml")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

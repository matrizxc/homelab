#!/usr/bin/env python3
"""Migrate secrets from Ansible Vault and terraform.tfvars to HashiCorp Vault.

Reads the decrypted Ansible Vault (vault.yml) and terraform.tfvars, then
writes every app secret to Vault KV v2 under the homelab/ mount.

Usage:
  VAULT_TOKEN=<token> VAULT_ADDR=http://192.168.1.120:8200 \
    python3 scripts/migrate_secrets_to_vault.py \
    --vault-file ansible/group_vars/all/vault.yml \
    --tfvars-file terraform/terraform.tfvars
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any
from urllib import error, request

VAULT_ADDR = os.environ.get("VAULT_ADDR", "http://192.168.1.120:8200").rstrip("/")
VAULT_TOKEN = os.environ.get("VAULT_TOKEN", "").strip()

# Mapping: ansible variable name -> Vault KV v2 path (without mount)
# Format: "path/to/secret"  (the KV engine is at homelab/)
SECRET_MAP: dict[str, str] = {
    # Common / Bootstrap
    "vault_public_domain": "data/bootstrap/public_domain",
    "vault_cloudflare_api_token": "data/common/cloudflare_api_token",

    # Apps
    "vault_samba_password": "data/apps/samba/password",
    "vault_immich_db_password": "data/apps/immich/db_password",
    "vault_gitea_db_password": "data/apps/gitea/db_password",
    "vault_sure_secret_key_base": "data/apps/sure/secret_key_base",
    "vault_sure_postgres_password": "data/apps/sure/postgres_password",
    "vault_opencloud_admin_password": "data/apps/opencloud/admin_password",
    "vault_technitium_admin_password": "data/apps/technitium/admin_password",
    "vault_pocket_id_encryption_key": "data/apps/pocket-id/encryption_key",
    "vault_pocket_id_api_key": "data/apps/pocket-id/api_key",
    "vault_homepage_proxmox_token": "data/apps/homepage/proxmox_token",
    "vault_homepage_proxmox_secret": "data/apps/homepage/proxmox_secret",

    # OIDC (will be populated by Pocket ID script later, but migrate any hardcoded values)
    "vault_gitea_oidc_client_id": "data/apps/gitea/oidc_client_id",
    "vault_gitea_oidc_client_secret": "data/apps/gitea/oidc_client_secret",
    "vault_sure_oidc_client_id": "data/apps/sure/oidc_client_id",
    "vault_sure_oidc_client_secret": "data/apps/sure/oidc_client_secret",
    "vault_proxmox_oidc_client_id": "data/apps/proxmox/oidc_client_id",
    "vault_proxmox_oidc_client_secret": "data/apps/proxmox/oidc_client_secret",
    "vault_opencloud_oidc_client_id": "data/apps/opencloud/oidc_client_id",
    "vault_opencloud_oidc_client_secret": "data/apps/opencloud/oidc_client_secret",
    "vault_immich_oidc_client_id": "data/apps/immich/oidc_client_id",
    "vault_immich_oidc_client_secret": "data/apps/immich/oidc_client_secret",
    "vault_actual_budget_oidc_client_id": "data/apps/actual-budget/oidc_client_id",
    "vault_actual_budget_oidc_client_secret": "data/apps/actual-budget/oidc_client_secret",
    "vault_vault_oidc_client_id": "data/apps/vault/oidc_client_id",
    "vault_vault_oidc_client_secret": "data/apps/vault/oidc_client_secret",

    # OAuth2 Proxy
    "vault_oauth2_proxy_client_id": "data/apps/oauth2-proxy/client_id",
    "vault_oauth2_proxy_client_secret": "data/apps/oauth2-proxy/client_secret",
    "vault_oauth2_proxy_cookie_secret": "data/apps/oauth2-proxy/cookie_secret",

    # Open WebUI
    "vault_open_webui_db_password": "data/apps/open-webui/db_password",

    # OpenChamber
    "vault_openchamber_ui_password": "data/apps/openchamber/ui_password",

    # Circles Proxy
    "vault_circles_local_api_keys": "data/apps/circles-proxy/local_api_keys",
    "vault_circles_session_cookie": "data/apps/circles-proxy/session_cookie",
    "vault_circles_refresh_cookie": "data/apps/circles-proxy/refresh_cookie",
    "vault_circles_verify_url": "data/apps/circles-proxy/verify_url",
    "vault_circles_refresh_url": "data/apps/circles-proxy/refresh_url",

    # Tailscale
    "vault_tailscale_auth_key": "data/bootstrap/tailscale_auth_key",
}


def vault_kv_put(path: str, data: dict[str, str]) -> None:
    if not VAULT_TOKEN:
        raise RuntimeError("VAULT_TOKEN environment variable is required")

    payload = json.dumps({"data": data}).encode("utf-8")
    req = request.Request(
        f"{VAULT_ADDR}/v1/homelab/{path}",
        data=payload,
        headers={
            "X-Vault-Token": VAULT_TOKEN,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as response:  # noqa: S310
            response.read()
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        raise RuntimeError(f"vault kv put homelab/{path} failed: HTTP {exc.code}: {body}") from exc
    print(f"  Written: homelab/{path}")


def parse_ansible_vault(path: str) -> dict[str, Any]:
    """Parse a plain YAML file, decrypting Ansible Vault files when needed."""
    import yaml

    with open(path, encoding="utf-8") as fh:
        raw = fh.read()

    if raw.startswith("$ANSIBLE_VAULT;"):
        password_file = os.environ.get("ANSIBLE_VAULT_PASSWORD_FILE", "ansible/.vault_password")
        result = subprocess.run(
            ["ansible-vault", "view", "--vault-password-file", password_file, path],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ansible-vault view failed: {result.stderr.strip()}")
        raw = result.stdout

    return yaml.safe_load(raw) or {}


def parse_tfvars(path: str) -> dict[str, str]:
    """Very simple tfvars parser for string assignments only."""
    result: dict[str, str] = {}
    if not os.path.exists(path):
        return result
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, rest = line.partition("=")
            key = key.strip()
            val = rest.strip().strip('"').strip("'")
            result[key] = val
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate secrets to Vault")
    parser.add_argument("--vault-file", default="ansible/group_vars/all/vault.yml")
    parser.add_argument("--tfvars-file", default="terraform/terraform.tfvars")
    args = parser.parse_args()

    print(f"Vault address: {VAULT_ADDR}")
    print(f"Reading Ansible vault: {args.vault_file}")
    vault_vars = parse_ansible_vault(args.vault_file)

    print(f"Reading tfvars: {args.tfvars_file}")
    tfvars = parse_tfvars(args.tfvars_file)

    # Merge sources; tfvars overrides for shared keys if present
    all_vars: dict[str, Any] = {}
    all_vars.update(vault_vars)
    all_vars.update(tfvars)

    migrated = 0
    skipped = 0

    print("\nMigrating secrets...")
    for var_name, vault_path in SECRET_MAP.items():
        value = all_vars.get(var_name)
        if not value or str(value).strip() in ("", "ci-placeholder"):
            print(f"  SKIP {var_name} (empty or placeholder)")
            skipped += 1
            continue

        vault_kv_put(vault_path, {"value": str(value)})
        migrated += 1

    print(f"\nDone. Migrated: {migrated}, Skipped: {skipped}")
    print("\nNext steps:")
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

#!/usr/bin/env python3
"""Verify that every secret referenced by the Ansible vars.yml exists in Vault.

Uses the vault CLI, so `vault login -method=oidc` (or any vault login) must
have been performed first. The script reads the path mapping from
ansible/group_vars/all/vault_paths.yml and checks each KV v2 path.

Usage:
    python3 scripts/verify_vault_secrets.py

Exit codes:
    0 — all secrets present and non-empty
    1 — one or more secrets missing or empty
    2 — Vault not reachable / not authenticated
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

VAULT_ADDR = os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200").rstrip("/")
REPO_ROOT = Path(__file__).resolve().parent.parent
VAULT_PATHS_FILE = REPO_ROOT / "ansible" / "group_vars" / "all" / "vault_paths.yml"


def vault_kv_get(path: str) -> dict[str, Any] | None:
    """Return the secret data dict or None if missing/empty."""
    # vault CLI kv get expects logical path without the KV v2 "data/" prefix
    cli_path = path.removeprefix("data/")
    result = subprocess.run(
        ["vault", "kv", "get", "-format=json", f"homelab/{cli_path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return payload.get("data", {}).get("data", {})


def load_paths() -> dict[str, str]:
    """Parse vault_secret_paths from a simple YAML file without PyYAML."""
    with open(VAULT_PATHS_FILE, encoding="utf-8") as fh:
        content = fh.read()

    # Find the vault_secret_paths block
    import re
    match = re.search(r"vault_secret_paths:\s*\n(.*?)(?:\n\w|$)", content, re.S)
    if not match:
        return {}

    block = match.group(1)
    paths: dict[str, str] = {}
    for line in block.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"([A-Za-z0-9_]+):\s*['\"]?(.*?)['\"]?\s*$", line)
        if m:
            key = m.group(1)
            val = m.group(2).strip("'\"")
            paths[key] = val
    return paths


def main() -> int:
    # Quick auth check
    check = subprocess.run(
        ["vault", "token", "lookup", "-format=json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        print("ERROR: Vault token lookup failed.")
        print("  Make sure you have run: vault login -method=oidc")
        print(f"  VAULT_ADDR={VAULT_ADDR}")
        print(f"  stderr: {check.stderr.strip()}")
        return 2

    print(f"Vault: {VAULT_ADDR}")
    print(f"Paths file: {VAULT_PATHS_FILE}")

    paths = load_paths()
    if not paths:
        print("ERROR: No paths found in vault_paths.yml")
        return 1

    missing: list[str] = []
    empty: list[str] = []
    ok: list[str] = []

    for var_name, path in paths.items():
        data = vault_kv_get(path)
        if data is None:
            missing.append(var_name)
            print(f"  MISSING  {var_name} -> homelab/{path}")
        elif not str(data.get("value", "")).strip():
            empty.append(var_name)
            print(f"  EMPTY    {var_name} -> homelab/{path}")
        else:
            ok.append(var_name)
            print(f"  OK       {var_name} -> homelab/{path}")

    print()
    print(f"Summary: {len(ok)} OK, {len(missing)} MISSING, {len(empty)} EMPTY")

    if missing or empty:
        print("\nTo fix missing secrets, run the migration script with a root token:")
        print("  VAULT_TOKEN=<root-token> python3 scripts/migrate_secrets_to_vault.py")
        return 1

    print("\nAll secrets are present in Vault. It is safe to clean vault.yml.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

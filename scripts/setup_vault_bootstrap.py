#!/usr/bin/env python3
"""Bootstrap HashiCorp Vault for the homelab.

Idempotent: safe to re-run. Only generates new tokens on first run.

Actions:
  1. Check if Vault is initialized.
  2. If not: init with 1 unseal key, print it (for Samsung Pass), save to file.
  3. Unseal Vault (if sealed).
  4. Enable KV v2 at homelab/.
  5. Create policies (ansible-read, terraform-read, nixos-read).
  6. Create tokens and save them to /opt/vault/bootstrap/tokens.json.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from typing import Any

VAULT_ADDR = os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200").rstrip("/")
UNSEAL_KEY_PATH = pathlib.Path("/opt/vault/bootstrap/unseal.key")
TOKENS_PATH = pathlib.Path("/opt/vault/bootstrap/tokens.json")


def vault_cmd(args: list[str]) -> dict[str, Any]:
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    result = subprocess.run(
        ["docker", "exec", "vault", "vault", "-format=json"] + args,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip()
        raise RuntimeError(f"vault {' '.join(args)} failed: {stderr}")
    if not result.stdout.strip():
        return {}
    return json.loads(result.stdout)


def is_initialized() -> bool:
    try:
        status = vault_cmd(["status"])
        return bool(status.get("initialized", False))
    except RuntimeError:
        return False


def init_vault() -> str:
    print("Vault is not initialized. Running init...")
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    result = subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "vault", "vault", "-format=json", "operator", "init", "-key-shares=1", "-key-threshold=1"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"vault operator init failed: {result.stderr.strip()}")
    data = json.loads(result.stdout)
    unseal_key = str(data["unseal_keys_b64"][0])
    root_token = str(data["root_token"])

    UNSEAL_KEY_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    UNSEAL_KEY_PATH.write_text(unseal_key, encoding="utf-8")
    UNSEAL_KEY_PATH.chmod(0o600)

    print("=" * 60)
    print("VAULT UNSEAL KEY (save to Samsung Pass now):")
    print(unseal_key)
    print("=" * 60)
    print()
    return root_token


def unseal_vault() -> None:
    status = vault_cmd(["status"])
    if not status.get("sealed", True):
        print("Vault is already unsealed.")
        return
    if not UNSEAL_KEY_PATH.exists():
        raise RuntimeError(
            f"Vault is sealed but {UNSEAL_KEY_PATH} does not exist. "
            "Please provide the unseal key."
        )
    unseal_key = UNSEAL_KEY_PATH.read_text(encoding="utf-8").strip()
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "vault", "vault", "operator", "unseal", unseal_key],
        env=env,
        check=True,
    )
    print("Vault unsealed.")


def ensure_kv_engine(token: str) -> None:
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    env["VAULT_TOKEN"] = token

    # Check if mount exists
    result = subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "-e", "VAULT_TOKEN=" + token, "vault", "vault", "-format=json", "secrets", "list"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"vault secrets list failed: {result.stderr}")
    mounts = json.loads(result.stdout)
    if "homelab/" in mounts:
        print("KV engine homelab/ already exists.")
        return

    subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "-e", "VAULT_TOKEN=" + token, "vault", "vault", "secrets", "enable", "-path=homelab", "-version=2", "kv"],
        env=env,
        check=True,
    )
    print("Enabled KV v2 at homelab/.")


def _vault_exec(token: str, args: list[str], input_text: str = "") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    env["VAULT_TOKEN"] = token
    result = subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "-e", "VAULT_TOKEN=" + token, "vault", "vault"] + args,
        input=input_text,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"vault {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def ensure_policies(token: str) -> None:
    policies = {
        "ansible-read": """
path "homelab/data/*" {
  capabilities = ["read", "list"]
}
path "homelab/metadata/*" {
  capabilities = ["read", "list"]
}
""",
        "terraform-read": """
path "homelab/data/*" {
  capabilities = ["read", "list"]
}
path "homelab/metadata/*" {
  capabilities = ["read", "list"]
}
""",
        "nixos-read": """
path "homelab/data/nixos/*" {
  capabilities = ["read", "list"]
}
path "homelab/data/apps/*" {
  capabilities = ["read", "list"]
}
path "homelab/metadata/*" {
  capabilities = ["read", "list"]
}
""",
    }

    for name, policy in policies.items():
        _vault_exec(token, ["policy", "write", name, "-"], input_text=policy)
        print(f"Policy {name} ensured.")


def ensure_token(token: str, display_name: str, policy: str) -> str:
    # List existing tokens by display name is hard in Vault; we'll just create
    # and store. On re-run we rotate.
    result = _vault_exec(
        token,
        ["-format=json", "token", "create", "-display-name=" + display_name, "-policy=" + policy, "-ttl=8760h", "-renewable=true"],
    )
    data = json.loads(result.stdout)
    client_token = str(data["auth"]["client_token"])
    print(f"Created token for {display_name}.")
    return client_token


def save_tokens(tokens: dict[str, str]) -> None:
    TOKENS_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    TOKENS_PATH.write_text(
        json.dumps(tokens, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    TOKENS_PATH.chmod(0o600)
    print(f"Tokens saved to {TOKENS_PATH}")


def load_tokens() -> dict[str, str]:
    if not TOKENS_PATH.exists():
        return {}
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def main() -> int:
    print(f"Vault address: {VAULT_ADDR}")

    if not is_initialized():
        root_token = init_vault()
    else:
        print("Vault is already initialized.")
        # We need root token for policy/token management.
        # In a real DR scenario the admin logs in with unseal key.
        # For bootstrap, we assume the root token was saved somewhere or
        # the operator uses the recovery procedure. Here we ask for it
        # via environment variable for idempotency.
        root_token = os.environ.get("VAULT_ROOT_TOKEN", "").strip()
        if not root_token:
            print("Set VAULT_ROOT_TOKEN environment variable for re-configuration.")
            print("Skipping policy/token setup.")
            # Still try to unseal
            unseal_vault()
            return 0

    # Unseal if needed
    unseal_vault()

    # Ensure KV engine
    ensure_kv_engine(root_token)

    # Ensure policies
    ensure_policies(root_token)

    # Ensure tokens (re-use existing if present, otherwise rotate)
    existing = load_tokens()
    tokens = {}

    for display_name, policy in [
        ("ansible", "ansible-read"),
        ("terraform", "terraform-read"),
        ("nixos", "nixos-read"),
    ]:
        key = display_name + "_token"
        if existing.get(key):
            print(f"Re-using existing {display_name} token.")
            tokens[key] = existing[key]
        else:
            tokens[key] = ensure_token(root_token, display_name, policy)

    save_tokens(tokens)
    print("Bootstrap complete.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

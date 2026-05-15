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
ROOT_TOKEN_RECOVERY_PATH = pathlib.Path("/opt/vault/bootstrap/root-token.recovery")


def vault_cmd(args: list[str], ok_returncodes: tuple[int, ...] = (0,)) -> dict[str, Any]:
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    result = subprocess.run(
        ["docker", "exec", "vault", "vault"] + args + ["-format=json"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode not in ok_returncodes:
        stderr = result.stderr.strip()
        raise RuntimeError(f"vault {' '.join(args)} failed: {stderr}")
    if not result.stdout.strip():
        return {}
    return json.loads(result.stdout)


def is_initialized() -> bool:
    try:
        status = vault_cmd(["status"], ok_returncodes=(0, 2))
        return bool(status.get("initialized", False))
    except RuntimeError:
        return False


def init_vault() -> str:
    print("Vault is not initialized. Running init...")
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    result = subprocess.run(
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "vault", "vault", "operator", "init", "-format=json", "-key-shares=1", "-key-threshold=1"],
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
    save_root_token_recovery(root_token)

    print("=" * 60)
    print("VAULT UNSEAL KEY (save to Samsung Pass now):")
    print(unseal_key)
    print("=" * 60)
    print()
    return root_token


def unseal_vault() -> None:
    status = vault_cmd(["status"], ok_returncodes=(0, 2))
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
        ["docker", "exec", "-e", "VAULT_ADDR=" + VAULT_ADDR, "-e", "VAULT_TOKEN=" + token, "vault", "vault", "secrets", "list", "-format=json"],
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


def _vault_exec(token: str | None, args: list[str], input_text: str = "") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["VAULT_ADDR"] = VAULT_ADDR
    command = ["docker", "exec"]
    if input_text:
        command.append("-i")
    command += ["-e", "VAULT_ADDR=" + VAULT_ADDR]
    if token:
        env["VAULT_TOKEN"] = token
        command += ["-e", "VAULT_TOKEN=" + token]
    command += ["vault", "vault"] + args
    result = subprocess.run(
        command,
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
path "homelab/data/apps/+/oidc_client_id" {
  capabilities = ["create", "update", "read"]
}
path "homelab/data/apps/+/oidc_client_secret" {
  capabilities = ["create", "update", "read"]
}
path "homelab/data/apps/oauth2-proxy/client_id" {
  capabilities = ["create", "update", "read"]
}
path "homelab/data/apps/oauth2-proxy/client_secret" {
  capabilities = ["create", "update", "read"]
}
path "homelab/data/apps/oauth2-proxy/cookie_secret" {
  capabilities = ["create", "update", "read"]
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
        "homelab-operator": """
path "homelab/data/*" {
  capabilities = ["read", "list"]
}
path "homelab/metadata/*" {
  capabilities = ["read", "list"]
}
path "homelab/data/apps/*" {
  capabilities = ["create", "update", "read", "list"]
}
""",
        "migration-write": """
path "homelab/data/*" {
  capabilities = ["create", "update", "read", "delete", "list"]
}
path "homelab/metadata/*" {
  capabilities = ["create", "update", "read", "delete", "list"]
}
""",
    }

    for name, policy in policies.items():
        _vault_exec(token, ["policy", "write", name, "-"], input_text=policy)
        print(f"Policy {name} ensured.")


def ensure_token(
    token: str,
    display_name: str,
    policy: str,
    *,
    ttl: str = "8760h",
    renewable: bool = True,
) -> str:
    # List existing tokens by display name is hard in Vault; we'll just create
    # and store. On re-run we rotate.
    result = _vault_exec(
        token,
        [
            "token",
            "create",
            "-format=json",
            "-display-name=" + display_name,
            "-policy=" + policy,
            "-ttl=" + ttl,
            "-renewable=" + str(renewable).lower(),
            "-orphan",
        ],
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


def save_root_token_recovery(token: str) -> None:
    ROOT_TOKEN_RECOVERY_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    ROOT_TOKEN_RECOVERY_PATH.write_text(token, encoding="utf-8")
    ROOT_TOKEN_RECOVERY_PATH.chmod(0o600)


def load_root_token_recovery() -> str:
    if not ROOT_TOKEN_RECOVERY_PATH.exists():
        return ""
    return ROOT_TOKEN_RECOVERY_PATH.read_text(encoding="utf-8").strip()


def remove_root_token_recovery() -> None:
    try:
        ROOT_TOKEN_RECOVERY_PATH.unlink()
    except FileNotFoundError:
        pass


def generate_root_token() -> str:
    if not UNSEAL_KEY_PATH.exists():
        raise RuntimeError(
            f"Cannot generate root token because {UNSEAL_KEY_PATH} does not exist."
        )

    unseal_key = UNSEAL_KEY_PATH.read_text(encoding="utf-8").strip()
    try:
        start = _vault_exec(None, ["operator", "generate-root", "-init", "-format=json"])
    except RuntimeError as exc:
        if "already" not in str(exc).lower():
            raise
        _vault_exec(None, ["operator", "generate-root", "-cancel"])
        start = _vault_exec(None, ["operator", "generate-root", "-init", "-format=json"])

    start_data = json.loads(start.stdout)
    nonce = str(start_data["nonce"])
    otp = str(start_data["otp"])

    update = _vault_exec(
        None,
        ["operator", "generate-root", "-nonce=" + nonce, "-format=json", unseal_key],
    )
    update_data = json.loads(update.stdout)
    encoded_token = str(
        update_data.get("encoded_token")
        or update_data.get("encoded_root_token")
        or ""
    )
    if not encoded_token:
        raise RuntimeError("Root token generation did not return an encoded token.")

    decoded = _vault_exec(
        None,
        ["operator", "generate-root", "-decode=" + encoded_token, "-otp=" + otp],
    )
    root_token = decoded.stdout.strip()
    if not root_token:
        raise RuntimeError("Root token generation returned an empty token.")
    save_root_token_recovery(root_token)
    print("Generated temporary root token for bootstrap.")
    return root_token


def revoke_self(token: str) -> None:
    _vault_exec(token, ["token", "revoke", "-self"])
    print("Revoked temporary root token.")


def main() -> int:
    print(f"Vault address: {VAULT_ADDR}")
    temporary_root_token = False
    bootstrap_complete = False
    was_initialized = is_initialized()

    if not was_initialized:
        root_token = init_vault()
        temporary_root_token = True
        unseal_vault()
    else:
        print("Vault is already initialized.")
        unseal_vault()
        root_token = os.environ.get("VAULT_ROOT_TOKEN", "").strip()
        if not root_token:
            root_token = load_root_token_recovery()
            temporary_root_token = bool(root_token)
        if not root_token:
            existing = load_tokens()
            if all(existing.get(key) for key in ("ansible_token", "terraform_token", "nixos_token")):
                print("Set VAULT_ROOT_TOKEN environment variable for re-configuration.")
                print("Skipping policy/token setup because bootstrap tokens already exist.")
                return 0
            root_token = generate_root_token()
            temporary_root_token = True

    try:
        # Ensure KV engine
        ensure_kv_engine(root_token)

        # Ensure policies
        ensure_policies(root_token)

        # Ensure tokens (re-use existing if present, otherwise rotate)
        existing = load_tokens()
        tokens = {}

        token_specs = [
            ("ansible", "ansible-read", "8760h", True),
            ("terraform", "terraform-read", "8760h", True),
            ("nixos", "nixos-read", "8760h", True),
        ]
        if not was_initialized or existing.get("migration_token"):
            token_specs.append(("migration", "migration-write", "24h", False))

        for display_name, policy, ttl, renewable in token_specs:
            key = display_name + "_token"
            if existing.get(key):
                print(f"Re-using existing {display_name} token.")
                tokens[key] = existing[key]
            else:
                tokens[key] = ensure_token(root_token, display_name, policy, ttl=ttl, renewable=renewable)

        save_tokens(tokens)
        print("Bootstrap complete.")
        bootstrap_complete = True
        return 0
    finally:
        if temporary_root_token and bootstrap_complete:
            print(f"Root token retained at {ROOT_TOKEN_RECOVERY_PATH} for admin recovery.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

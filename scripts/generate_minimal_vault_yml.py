#!/usr/bin/env python3
"""Generate a minimal ansible/group_vars/all/vault.yml that contains only
bootstrap secrets needed when Vault is unavailable.

After migration, vault.yml should only hold:
  - vault_ansible_token (so Ansible can reach Vault)
  - Any legacy fallbacks that are genuinely still needed

Usage (decrypt first):
    ansible-vault decrypt ansible/group_vars/all/vault.yml
    python3 scripts/generate_minimal_vault_yml.py > /tmp/vault-minimal.yml
    # review /tmp/vault-minimal.yml
    ansible-vault encrypt /tmp/vault-minimal.yml --output ansible/group_vars/all/vault.yml
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VAULT_FILE = REPO_ROOT / "ansible" / "group_vars" / "all" / "vault.yml"

# Variables that MUST stay in vault.yml as fallbacks/bootstrap values
MINIMAL_VARS = {
    "vault_ansible_token": "",  # The automation token that Ansible uses to talk to Vault
    "vault_addr": "",         # Optional: can also come from inventory
}


def main() -> int:
    print("# Minimal Ansible Vault variables — only bootstrap tokens remain.")
    print("# All app secrets have been migrated to HashiCorp Vault.")
    print("#")
    print("# To use: ansible-vault encrypt this file and replace vault.yml")
    print("---")
    for var, default in MINIMAL_VARS.items():
        print(f"{var}: \"{default}\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

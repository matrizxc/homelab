#!/usr/bin/env python3
"""Generate generated/network.json from infrastructure.yml.

Provides network configuration (DNS server, Vault address, subnets, etc.)
as a JSON file consumable by NixOS and other non-Ansible tooling.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
INFRASTRUCTURE_PATH = REPO_ROOT / "infrastructure.yml"
OUTPUT_PATH = REPO_ROOT / "generated" / "network.json"


def load_infrastructure() -> dict:
    with open(INFRASTRUCTURE_PATH) as f:
        return yaml.safe_load(f)


def build_network_config(data: dict) -> dict:
    hosts = data.get("hosts", {})

    # Find infra host (DNS + Vault)
    infra_host = hosts.get("infra", {})
    infra_ip = infra_host.get("ip", "")

    # Collect all unique subnets (global + routed guest)
    subnets = [data["subnet"]]
    for host in hosts.values():
        subnet = host.get("subnet")
        if subnet and subnet not in subnets:
            subnets.append(subnet)

    return {
        "domain": data.get("domain", "internal"),
        "public_domain": data.get("public_domain", ""),
        "gateway": data.get("gateway", ""),
        "dns_server": data.get("dns_server", infra_ip),
        "vault_addr": f"http://{infra_ip}:8200" if infra_ip else "",
        "subnets": subnets,
        "bridges": data.get("bridges", {"uplink": "vmbr0", "guest": "vmbr1"}),
    }


def main() -> None:
    data = load_infrastructure()
    config = build_network_config(data)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(config, indent=2) + "\n")
    print(f"Generated {OUTPUT_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()

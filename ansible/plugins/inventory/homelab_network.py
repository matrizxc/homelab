# pyright: reportMissingImports=false

from __future__ import annotations

import os
from typing import Any

from ansible.errors import AnsibleError

from ansible.plugins.inventory import BaseInventoryPlugin

DOCUMENTATION = r"""
name: homelab_network
plugin_type: inventory
short_description: Build inventory from network.yml
version_added: "1.0.0"
description:
  - Builds Ansible inventory from the homelab C(network.yml) source of truth.
options:
  plugin:
    description: Token that ensures this is a source file for the C(homelab_network) plugin.
    required: true
    choices: ["homelab_network"]
  network_file:
    description: Path to C(network.yml), relative to the inventory source file.
    type: path
    default: ../network.yml
"""


class InventoryModule(BaseInventoryPlugin):
    NAME = "homelab_network"

    def verify_file(self, path: str) -> bool:
        if not super().verify_file(path):
            return False
        return path.endswith((".yml", ".yaml"))

    def parse(self, inventory, loader, path, cache=True) -> None:
        super().parse(inventory, loader, path)
        self._read_config_data(path)

        base_dir = os.path.dirname(path)
        network_file = self.get_option("network_file")
        if not os.path.isabs(network_file):
            network_file = os.path.normpath(os.path.join(base_dir, network_file))

        data = loader.load_from_file(network_file, cache=False)
        if not isinstance(data, dict):
            raise AnsibleError(f"{network_file} must contain a top-level mapping")

        hosts = data.get("hosts", {})
        if not isinstance(hosts, dict):
            raise AnsibleError(f"{network_file} key 'hosts' must be a mapping")

        roles_dir = os.path.join(base_dir, "roles")
        if os.path.isdir(roles_dir):
            available_roles = {
                entry
                for entry in os.listdir(roles_dir)
                if os.path.isdir(os.path.join(roles_dir, entry))
            }
        else:
            available_roles = set()

        default_host_role_stack = {
            "infra": ["technitium", "homepage", "caddy"],
        }
        default_group_role_stack = {
            "proxmox_host": ["proxmox-host", "sanoid"],
        }

        self.inventory.set_variable("all", "ansible_user", "root")
        self.inventory.set_variable(
            "all", "ansible_python_interpreter", "/usr/bin/python3"
        )

        self.inventory.add_group("proxmox_host")
        self.inventory.add_group("lxc")

        hostnames_set = {str(name) for name in hosts.keys()}
        proxmox_bastion_ip = None

        for hostname in sorted(hosts.keys()):
            host = hosts.get(hostname)
            if not isinstance(host, dict):
                continue

            ip = host.get("ip")
            if ip is None:
                continue

            ip_str = str(ip)
            group = str(host.get("group", "lxc_misc"))

            if group == "proxmox_host":
                if ip_str.lower() == "dhcp":
                    continue

                self.inventory.add_host(hostname, group="proxmox_host")
                self.inventory.set_variable(hostname, "ansible_host", ip_str)
                self.inventory.set_variable(
                    hostname,
                    "homelab_roles",
                    self._infer_roles(
                        hostname,
                        host,
                        group,
                        available_roles,
                        default_host_role_stack,
                        default_group_role_stack,
                    ),
                )
                self.inventory.set_variable(
                    hostname,
                    "homelab_common",
                    bool(host.get("ansible_common", False)),
                )
                self.inventory.set_variable(hostname, "homelab_group", "proxmox_host")

                if proxmox_bastion_ip is None:
                    proxmox_bastion_ip = ip_str
                continue

            vmid = host.get("vmid")
            if vmid is None or ip_str.lower() == "dhcp":
                continue

            canonical_group = self._canonical_group_name(group, hostnames_set)
            self.inventory.add_group(canonical_group)
            self.inventory.add_child("lxc", canonical_group)
            self.inventory.add_host(hostname, group=canonical_group)

            self.inventory.set_variable(hostname, "ansible_host", ip_str)
            self.inventory.set_variable(
                hostname,
                "homelab_roles",
                self._infer_roles(
                    hostname,
                    host,
                    group,
                    available_roles,
                    default_host_role_stack,
                    default_group_role_stack,
                ),
            )
            self.inventory.set_variable(
                hostname,
                "homelab_common",
                bool(host.get("ansible_common", True)),
            )
            self.inventory.set_variable(hostname, "homelab_group", group)

        if proxmox_bastion_ip is None:
            proxmox_bastion_ip = "192.168.1.100"

        self.inventory.set_variable(
            "lxc",
            "ansible_ssh_common_args",
            (
                f"-o ProxyJump=root@{proxmox_bastion_ip} "
                "-o StrictHostKeyChecking=accept-new "
                "-o ControlMaster=no "
                "-o ControlPersist=no "
                "-o ConnectTimeout=15 "
                "-o ConnectionAttempts=3"
            ),
        )

    @staticmethod
    def _canonical_group_name(raw_group_name: str, hostnames_set: set[str]) -> str:
        if raw_group_name in hostnames_set:
            return f"{raw_group_name}_group"
        return raw_group_name

    @staticmethod
    def _normalize_roles(raw_roles: Any) -> list[str]:
        if raw_roles is None:
            return []

        if isinstance(raw_roles, str):
            role = raw_roles.strip()
            return [role] if role else []

        if isinstance(raw_roles, list):
            normalized = []
            for role in raw_roles:
                role_name = str(role).strip()
                if role_name:
                    normalized.append(role_name)
            return normalized

        return []

    def _infer_roles(
        self,
        hostname: str,
        host: dict[str, Any],
        group_name: str,
        available_roles: set[str],
        default_host_role_stack: dict[str, list[str]],
        default_group_role_stack: dict[str, list[str]],
    ) -> list[str]:
        configured_roles = self._normalize_roles(host.get("ansible_roles"))
        if configured_roles:
            return configured_roles

        if hostname in default_host_role_stack:
            return [
                role
                for role in default_host_role_stack[hostname]
                if role in available_roles
            ]

        if group_name in default_group_role_stack:
            return [
                role
                for role in default_group_role_stack[group_name]
                if role in available_roles
            ]

        if hostname in available_roles:
            return [hostname]

        return []

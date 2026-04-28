# pyright: reportMissingImports=false

from __future__ import annotations

import os
import sys
from typing import Any

from ansible.errors import AnsibleError
from ansible.plugins.inventory import BaseInventoryPlugin

PLUGIN_ANSIBLE_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
if PLUGIN_ANSIBLE_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ANSIBLE_ROOT)

from infrastructure_spec import (  # noqa: E402
    InfrastructureValidationError,
    load_infrastructure_config,
)
from docker_app_routes import (  # noqa: E402
    DockerAppRouteError,
    empty_docker_app_route_lock,
    load_docker_app_route_lock,
)

DOCUMENTATION = r"""
name: homelab_infrastructure
plugin_type: inventory
short_description: Build inventory from infrastructure.yml
version_added: "1.0.0"
description:
  - Builds Ansible inventory from the homelab C(infrastructure.yml) source of truth.
options:
  plugin:
    description: Token that ensures this is a source file for the C(homelab_infrastructure) plugin.
    required: true
    choices: ["homelab_infrastructure"]
  infrastructure_file:
    description: Path to C(infrastructure.yml), relative to the inventory source file.
    type: path
    default: ../infrastructure.yml
"""


class InventoryModule(BaseInventoryPlugin):
    NAME = "homelab_infrastructure"

    def verify_file(self, path: str) -> bool:
        if not super().verify_file(path):
            return False
        return path.endswith((".yml", ".yaml"))

    def parse(self, inventory, loader, path, cache=True) -> None:
        super().parse(inventory, loader, path)
        self._read_config_data(path)

        base_dir = os.path.dirname(path)
        infrastructure_file = self.get_option("infrastructure_file")
        if not os.path.isabs(infrastructure_file):
            infrastructure_file = os.path.normpath(
                os.path.join(base_dir, infrastructure_file)
            )

        available_roles = self._discover_available_roles(base_dir)
        try:
            data = load_infrastructure_config(
                infrastructure_file,
                available_roles,
                packages_dir=os.path.normpath(os.path.join(base_dir, "..", "packages")),
            )
            docker_hosts = [
                hostname for hostname, host in data["hosts"].items() if bool(host.get("packages"))
            ]
            route_lock = (
                load_docker_app_route_lock()
                if docker_hosts
                else empty_docker_app_route_lock()
            )
        except InfrastructureValidationError as exc:
            raise AnsibleError(str(exc)) from exc
        except DockerAppRouteError as exc:
            raise AnsibleError(str(exc)) from exc

        hosts = data["hosts"]

        self.inventory.set_variable("all", "ansible_user", "root")
        self.inventory.set_variable(
            "all", "ansible_python_interpreter", "/usr/bin/python3"
        )
        self.inventory.set_variable("all", "infrastructure_config", data)
        self.inventory.set_variable("all", "infrastructure_file", infrastructure_file)
        self.inventory.set_variable("all", "docker_app_route_lock", route_lock)

        # Derive vault_addr from infra host so group_vars don't hardcode it.
        infra_host = data["hosts"].get("infra", {})
        infra_ip = infra_host.get("ip", "")
        if infra_ip and infra_ip.lower() != "dhcp":
            self.inventory.set_variable(
                "all", "vault_addr", f"http://{infra_ip}:8200"
            )

        self.inventory.add_group("proxmox_host")
        self.inventory.add_group("lxc")
        self.inventory.add_group("vm")

        hostnames_set = {str(name) for name in hosts.keys()}
        proxmox_bastion_ip = None
        guest_hosts_present = False

        for hostname in sorted(hosts.keys()):
            host = hosts[hostname]
            ip_str = str(host["ip"])
            group = str(host["group"])
            guest_type = str(host.get("guest_type", "lxc")).strip().lower()

            if group == "proxmox_host":
                if ip_str.lower() == "dhcp":
                    continue

                self.inventory.add_host(hostname, group="proxmox_host")
                self.inventory.set_variable(hostname, "ansible_host", ip_str)
                self.inventory.set_variable(
                    hostname,
                    "homelab_roles",
                    self._resolve_roles(hostname, host, available_roles),
                )
                self.inventory.set_variable(hostname, "homelab_common", False)
                self.inventory.set_variable(hostname, "homelab_group", "proxmox_host")
                self.inventory.set_variable(hostname, "homelab_host_tag", "host")

                if proxmox_bastion_ip is None:
                    proxmox_bastion_ip = ip_str
                continue

            # DHCP guests without explicit roles are not added to dynamic inventory.
            # They are documented in infrastructure.yml but managed outside
            # the standard Terraform/Ansible flow.
            # Guests with ansible_roles are included so they can be targeted.
            homelab_roles = self._resolve_roles(hostname, host, available_roles)
            has_explicit_work = bool(homelab_roles) or bool(host.get("ansible_common"))
            if "vmid" not in host or ip_str.lower() == "dhcp":
                if not has_explicit_work:
                    continue

            canonical_group = self._canonical_group_name(group, hostnames_set)
            self.inventory.add_group(canonical_group)
            self.inventory.add_host(
                hostname,
                group="vm" if guest_type == "vm" else "lxc",
            )
            self.inventory.add_host(hostname, group=canonical_group)
            guest_hosts_present = True

            homelab_common = bool(host.get("ansible_common", guest_type == "lxc"))
            if guest_type == "lxc" and not homelab_roles and not homelab_common:
                raise AnsibleError(
                    f"{infrastructure_file} host '{hostname}' resolves to no Ansible work"
                )

            if ip_str.lower() != "dhcp":
                self.inventory.set_variable(hostname, "ansible_host", ip_str)
            self.inventory.set_variable(hostname, "homelab_roles", homelab_roles)
            self.inventory.set_variable(hostname, "homelab_common", homelab_common)
            self.inventory.set_variable(hostname, "homelab_group", group)
            self.inventory.set_variable(hostname, "homelab_host_tag", hostname)
            self.inventory.set_variable(hostname, "homelab_guest_type", guest_type)
            self.inventory.set_variable(
                hostname,
                "homelab_docker_app",
                bool(host.get("packages")),
            )

        if proxmox_bastion_ip is None and guest_hosts_present:
            raise AnsibleError(
                f"{infrastructure_file} requires one static proxmox_host entry for SSH ProxyJump"
            )

        if proxmox_bastion_ip is None:
            return

        self.inventory.set_variable(
            "lxc",
            "ansible_ssh_common_args",
            (
                f"-o ProxyJump=root@{proxmox_bastion_ip} "
                "-o StrictHostKeyChecking=no "
                "-o UserKnownHostsFile=/dev/null "
                "-o ControlMaster=no "
                "-o ControlPersist=no "
                "-o ConnectTimeout=15 "
                "-o ConnectionAttempts=3"
            ),
        )
        self.inventory.set_variable(
            "vm",
            "ansible_ssh_common_args",
            (
                f"-o ProxyJump=root@{proxmox_bastion_ip} "
                "-o StrictHostKeyChecking=no "
                "-o UserKnownHostsFile=/dev/null "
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
    def _discover_available_roles(base_dir: str) -> set[str]:
        roles_dir = os.path.join(base_dir, "roles")
        if not os.path.isdir(roles_dir):
            return set()
        return {
            entry
            for entry in os.listdir(roles_dir)
            if os.path.isfile(os.path.join(roles_dir, entry, "tasks", "main.yml"))
        }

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

    def _resolve_roles(
        self, hostname: str, host: dict[str, Any], available_roles: set[str]
    ) -> list[str]:
        if "ansible_roles" in host:
            return self._normalize_roles(host.get("ansible_roles"))
        if hostname in available_roles:
            return [hostname]
        return []

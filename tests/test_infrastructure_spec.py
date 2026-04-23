"""Tests for ansible/infrastructure_spec.py — negative cases and edge cases.

These tests validate that the canonical infrastructure validator rejects
invalid specs with clear, actionable error messages.
"""

from __future__ import annotations

import pytest

from infrastructure_spec import (
    InfrastructureValidationError,
    validate_infrastructure_config,
)

# Role set that includes the 'samba' role used by minimal_config.
SAMBA_ROLES = {"samba"}


# ---------------------------------------------------------------------------
# Top-level validation
# ---------------------------------------------------------------------------


class TestTopLevelValidation:
    def test_rejects_non_mapping_root(self):
        with pytest.raises(InfrastructureValidationError, match="must be a mapping"):
            validate_infrastructure_config("not a dict", "spec.yml", set())

    def test_rejects_unknown_top_level_key(self, minimal_config):
        minimal_config["unknown_key"] = "oops"
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown_key"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    @pytest.mark.parametrize(
        "missing_key", ["domain", "gateway", "subnet", "dns_server", "hosts"]
    )
    def test_rejects_missing_required_top_level_key(self, minimal_config, missing_key):
        del minimal_config[missing_key]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_empty_domain(self, minimal_config):
        minimal_config["domain"] = "  "
        with pytest.raises(
            InfrastructureValidationError, match="domain.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_invalid_gateway(self, minimal_config):
        minimal_config["gateway"] = "not-an-ip"
        with pytest.raises(InfrastructureValidationError, match="gateway.*valid IP"):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_invalid_dns_server(self, minimal_config):
        minimal_config["dns_server"] = "999.999.999.999"
        with pytest.raises(InfrastructureValidationError, match="dns_server.*valid IP"):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_invalid_subnet(self, minimal_config):
        minimal_config["subnet"] = "not-a-subnet"
        with pytest.raises(InfrastructureValidationError, match="subnet.*valid CIDR"):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_non_strict_subnet(self, minimal_config):
        # 192.168.1.1/24 has host bits set — strict=True should reject
        minimal_config["subnet"] = "192.168.1.1/24"
        with pytest.raises(InfrastructureValidationError, match="subnet.*valid CIDR"):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_gateway_outside_subnet(self, minimal_config):
        minimal_config["gateway"] = "10.0.0.1"
        with pytest.raises(
            InfrastructureValidationError, match="gateway must be within"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())


# ---------------------------------------------------------------------------
# Host validation
# ---------------------------------------------------------------------------


class TestHostValidation:
    def test_rejects_non_mapping_hosts(self, minimal_config):
        minimal_config["hosts"] = "not a mapping"
        with pytest.raises(
            InfrastructureValidationError, match="hosts.*must be a mapping"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_unknown_host_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["unknown_field"] = True
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown_field"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    @pytest.mark.parametrize("missing_key", ["description", "group", "ip", "services"])
    def test_rejects_missing_required_host_key(self, minimal_config, missing_key):
        del minimal_config["hosts"]["testhost"][missing_key]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_empty_description(self, minimal_config):
        minimal_config["hosts"]["testhost"]["description"] = ""
        with pytest.raises(
            InfrastructureValidationError, match="description.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_group(self, minimal_config):
        minimal_config["hosts"]["testhost"]["group"] = "  "
        with pytest.raises(
            InfrastructureValidationError, match="group.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_ip(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ip"] = "not-an-ip"
        with pytest.raises(InfrastructureValidationError, match="ip.*valid IP"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_dhcp_ip(self, minimal_config):
        # DHCP hosts must have empty services and no roles
        minimal_config["hosts"]["testhost"]["ip"] = "dhcp"
        del minimal_config["hosts"]["testhost"]["vmid"]
        del minimal_config["hosts"]["testhost"]["ansible_roles"]
        minimal_config["hosts"]["testhost"]["services"] = {}
        minimal_config["hosts"]["testhost"]["ansible_common"] = True
        result = validate_infrastructure_config(minimal_config, "spec.yml", set())
        assert result["hosts"]["testhost"]["ip"] == "dhcp"

    def test_rejects_dhcp_with_services(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ip"] = "dhcp"
        del minimal_config["hosts"]["testhost"]["vmid"]
        del minimal_config["hosts"]["testhost"]["ansible_roles"]
        with pytest.raises(
            InfrastructureValidationError,
            match="services must be empty when ip is dhcp",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_dhcp_with_roles(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ip"] = "dhcp"
        del minimal_config["hosts"]["testhost"]["vmid"]
        minimal_config["hosts"]["testhost"]["services"] = {}
        with pytest.raises(
            InfrastructureValidationError, match="ansible_roles requires a static ip"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_duplicate_ips(self, minimal_config):
        minimal_config["hosts"]["testhost2"] = {
            "description": "Another host",
            "group": "apps",
            "ip": "192.168.1.50",  # same as testhost
            "vmid": 151,
            "services": {},
            "ansible_common": True,
        }
        with pytest.raises(InfrastructureValidationError, match="ip duplicates"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_duplicate_vmids(self, minimal_config):
        minimal_config["hosts"]["testhost2"] = {
            "description": "Another host",
            "group": "apps",
            "ip": "192.168.1.51",
            "vmid": 150,  # same as testhost
            "services": {},
            "ansible_common": True,
        }
        with pytest.raises(InfrastructureValidationError, match="vmid duplicates"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_vmid_for_proxmox_host(self, minimal_config):
        minimal_config["hosts"]["testhost"]["group"] = "proxmox_host"
        del minimal_config["hosts"]["testhost"]["vmid"]
        # proxmox_host needs ansible_roles
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["proxmox-host"]
        result = validate_infrastructure_config(
            minimal_config, "spec.yml", {"proxmox-host"}
        )
        assert result is not None

        # Now add vmid — should fail
        minimal_config["hosts"]["testhost"]["vmid"] = 999
        with pytest.raises(
            InfrastructureValidationError, match="vmid is not valid for proxmox_host"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_rejects_ansible_common_on_proxmox_host(self, minimal_config):
        minimal_config["hosts"]["testhost"]["group"] = "proxmox_host"
        del minimal_config["hosts"]["testhost"]["vmid"]
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["proxmox-host"]
        minimal_config["hosts"]["testhost"]["ansible_common"] = True
        with pytest.raises(
            InfrastructureValidationError,
            match="ansible_common can only be true for LXC",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_rejects_missing_vmid_for_lxc(self, minimal_config):
        del minimal_config["hosts"]["testhost"]["vmid"]
        with pytest.raises(
            InfrastructureValidationError, match="vmid is required for managed guest"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_proxmox_host_without_roles(self, minimal_config):
        minimal_config["hosts"]["testhost"]["group"] = "proxmox_host"
        del minimal_config["hosts"]["testhost"]["vmid"]
        del minimal_config["hosts"]["testhost"]["ansible_roles"]
        with pytest.raises(
            InfrastructureValidationError, match="must declare ansible_roles"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_dhcp_for_proxmox_host(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["group"] = "proxmox_host"
        host["ip"] = "dhcp"
        host["services"] = {}
        host["ansible_roles"] = ["proxmox-host"]
        del host["vmid"]
        with pytest.raises(
            InfrastructureValidationError,
            match="ip must be static for proxmox_host entries",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_rejects_multiple_proxmox_hosts(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["group"] = "proxmox_host"
        host["ansible_roles"] = ["proxmox-host"]
        del host["vmid"]
        minimal_config["hosts"]["pve2"] = {
            "description": "Second Proxmox host",
            "group": "proxmox_host",
            "ip": "192.168.1.101",
            "ansible_roles": ["proxmox-host"],
            "services": {},
        }
        with pytest.raises(
            InfrastructureValidationError,
            match="at most one proxmox_host entry",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_rejects_lxc_with_no_work(self, minimal_config):
        """LXC host with no roles and ansible_common: false should fail."""
        minimal_config["hosts"]["testhost"]["ansible_roles"] = []
        minimal_config["hosts"]["testhost"]["ansible_common"] = False
        with pytest.raises(
            InfrastructureValidationError, match="resolves to no Ansible work"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_negative_vmid(self, minimal_config):
        minimal_config["hosts"]["testhost"]["vmid"] = -1
        with pytest.raises(
            InfrastructureValidationError, match="vmid.*positive integer"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_zero_vmid(self, minimal_config):
        minimal_config["hosts"]["testhost"]["vmid"] = 0
        with pytest.raises(
            InfrastructureValidationError, match="vmid.*positive integer"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bool_vmid(self, minimal_config):
        minimal_config["hosts"]["testhost"]["vmid"] = True
        with pytest.raises(
            InfrastructureValidationError, match="vmid.*positive integer"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_negative_ram(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ram"] = -1
        with pytest.raises(
            InfrastructureValidationError, match="ram.*positive integer"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bool_for_privileged(self, minimal_config):
        minimal_config["hosts"]["testhost"]["privileged"] = "yes"
        with pytest.raises(
            InfrastructureValidationError, match="privileged.*true or false"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)


class TestHostNetworkValidation:
    def test_accepts_host_subnet_gateway_override(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["ip"] = "192.168.2.50"
        host["subnet"] = "192.168.2.0/24"
        host["gateway"] = "192.168.2.1"
        host["bridge"] = "vmbr1"
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["subnet"] == "192.168.2.0/24"
        assert result["hosts"]["testhost"]["gateway"] == "192.168.2.1"

    def test_rejects_subnet_without_gateway(self, minimal_config):
        minimal_config["hosts"]["testhost"]["subnet"] = "192.168.2.0/24"
        with pytest.raises(
            InfrastructureValidationError,
            match="must define subnet and gateway together",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_gateway_without_subnet(self, minimal_config):
        minimal_config["hosts"]["testhost"]["gateway"] = "192.168.1.1"
        with pytest.raises(
            InfrastructureValidationError,
            match="must define subnet and gateway together",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_host_ip_outside_host_subnet(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["subnet"] = "192.168.2.0/24"
        host["gateway"] = "192.168.2.1"
        with pytest.raises(
            InfrastructureValidationError,
            match=r"ip must be within subnet 192\.168\.2\.0/24",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_host_gateway_outside_host_subnet(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["subnet"] = "192.168.1.0/24"
        host["gateway"] = "192.168.2.1"
        with pytest.raises(
            InfrastructureValidationError,
            match=r"gateway must be within subnet 192\.168\.1\.0/24",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bridge_override_without_subnet_gateway(self, minimal_config):
        minimal_config["hosts"]["testhost"]["bridge"] = "vmbr1"
        with pytest.raises(
            InfrastructureValidationError,
            match=r"on bridge vmbr1 must declare subnet and gateway",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_dhcp_host_subnet_gateway_override(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["ip"] = "dhcp"
        host["services"] = {}
        host["ansible_common"] = True
        del host["vmid"]
        del host["ansible_roles"]
        host["subnet"] = "192.168.2.0/24"
        host["gateway"] = "192.168.2.1"
        with pytest.raises(
            InfrastructureValidationError,
            match=r"subnet and .*gateway require a static ip",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())


# ---------------------------------------------------------------------------
# Service validation
# ---------------------------------------------------------------------------


class TestServiceValidation:
    def test_rejects_unknown_service_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["unknown"] = True
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    @pytest.mark.parametrize("missing_key", ["description", "port", "proto"])
    def test_rejects_missing_required_service_key(self, minimal_config, missing_key):
        del minimal_config["hosts"]["testhost"]["services"]["web"][missing_key]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_proto(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proto"] = "ftp"
        with pytest.raises(InfrastructureValidationError, match="proto must be one of"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_normalizes_service_proto(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proto"] = " http "
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["services"]["web"]["proto"] == "http"

    def test_rejects_proxy_on_non_http_service(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"] = {
            "description": "DNS",
            "port": 53,
            "proto": "dns",
            "proxy": True,
        }
        with pytest.raises(
            InfrastructureValidationError,
            match="proxy is only supported for http/https",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_proxy_hostname_without_proxy(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proxy_hostname"] = "app"
        with pytest.raises(
            InfrastructureValidationError, match="proxy_hostname requires proxy: true"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_tls_without_proxy(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["tls"] = "dns"
        with pytest.raises(
            InfrastructureValidationError, match="tls requires proxy: true"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_tls_mode(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proxy"] = True
        minimal_config["hosts"]["testhost"]["services"]["web"]["tls"] = "invalid"
        with pytest.raises(InfrastructureValidationError, match="tls must be one of"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_icon(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["icon"] = "  "
        with pytest.raises(
            InfrastructureValidationError, match="icon.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_zero_port(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["port"] = 0
        with pytest.raises(
            InfrastructureValidationError, match="port.*positive integer"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_mapping_services(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"] = "not a mapping"
        with pytest.raises(
            InfrastructureValidationError, match="services must be a mapping"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)


# ---------------------------------------------------------------------------
# Mount validation
# ---------------------------------------------------------------------------


class TestMountValidation:
    def test_rejects_mounts_without_vmid(self, minimal_config):
        del minimal_config["hosts"]["testhost"]["vmid"]
        minimal_config["hosts"]["testhost"]["mounts"] = [
            {"host": "/mnt/data", "lxc": "/data"}
        ]
        # Validator checks vmid-required before mounts, so that error fires first
        with pytest.raises(
            InfrastructureValidationError, match="vmid is required for managed guest"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_list_mounts(self, minimal_config):
        minimal_config["hosts"]["testhost"]["mounts"] = "not a list"
        with pytest.raises(
            InfrastructureValidationError, match="mounts must be a list"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_unknown_mount_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["mounts"] = [
            {"host": "/mnt/data", "lxc": "/data", "extra": True}
        ]
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*extra"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_missing_mount_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["mounts"] = [
            {"host": "/mnt/data"}  # missing lxc
        ]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_host_path(self, minimal_config):
        minimal_config["hosts"]["testhost"]["mounts"] = [{"host": "", "lxc": "/data"}]
        with pytest.raises(
            InfrastructureValidationError, match="host.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)


# ---------------------------------------------------------------------------
# Docker app validation
# ---------------------------------------------------------------------------


class TestDockerAppValidation:
    def test_rejects_docker_app_on_proxmox_host(self, minimal_config):
        minimal_config["hosts"]["testhost"]["group"] = "proxmox_host"
        del minimal_config["hosts"]["testhost"]["vmid"]
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["proxmox-host"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [{"name": "app"}]
        with pytest.raises(
            InfrastructureValidationError,
            match="docker_app is not valid for proxmox_host",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_rejects_docker_app_with_dhcp(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ip"] = "dhcp"
        del minimal_config["hosts"]["testhost"]["vmid"]
        del minimal_config["hosts"]["testhost"]["ansible_roles"]
        minimal_config["hosts"]["testhost"]["services"] = {}
        minimal_config["hosts"]["testhost"]["docker_app"] = [{"name": "app"}]
        minimal_config["hosts"]["testhost"]["ansible_common"] = True
        with pytest.raises(
            InfrastructureValidationError, match="docker_app requires a static ip"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_rejects_empty_docker_app_list(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = []
        with pytest.raises(
            InfrastructureValidationError, match="docker_app must not be empty"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_list_docker_app(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = "not a list"
        with pytest.raises(
            InfrastructureValidationError, match="docker_app must be a list"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_docker_app_without_name(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys.*name"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_unknown_source(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "invalid",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="source must be one of"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_docker_app_without_source(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [{"name": "app"}]
        with pytest.raises(
            InfrastructureValidationError, match="missing required keys.*source"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_git_repo_url(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "ftp://example.com/repo.git",
                "ref": "v1.0.0",
                "compose_path": "deploy/docker-compose.yml",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError,
            match="repo_url must be an https://, ssh://, or git@ URL",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_https_compose_url(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "http://example.com/compose.yml",
                "sha256": "a" * 64,
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="compose_url must be a full HTTPS URL"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_sha256(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "not-a-digest",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError,
            match="sha256 must be a 64-character lowercase sha256 digest",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_duplicate_app_names(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/a.yml",
                "sha256": "a" * 64,
            },
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/b.yml",
                "sha256": "b" * 64,
            },
        ]
        with pytest.raises(
            InfrastructureValidationError, match="name 'app' duplicates"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_unknown_docker_app_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "unknown": True,
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_mapping_env(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "env": "not a mapping",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="env must be a mapping"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_env_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "env": {"": "value"},
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="env keys must be non-empty strings"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_scalar_env_value(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "env": {"KEY": {"nested": True}},
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="env.KEY must be a scalar value"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_volume_entry(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "volumes": [123],
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="volumes\[0\] must be a non-empty string or a mapping"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_volume_dict_with_owner(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "volumes": [
                    "/data/app",
                    {"path": "/data/app2", "owner": "1000", "group": "1000", "mode": "0750"},
                ],
            }
        ]
        result = validate_infrastructure_config(
            minimal_config, "spec.yml", {"homepage", "samba"}
        )
        volumes = result["hosts"]["testhost"]["docker_app"][0]["volumes"]
        assert volumes[0] == "/data/app"
        assert volumes[1] == {
            "path": "/data/app2",
            "owner": "1000",
            "group": "1000",
            "mode": "0750",
        }

    def test_rejects_volume_dict_missing_path(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "volumes": [{"owner": "1000"}],
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="volumes\[0\] is missing required keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_volume_dict_with_unknown_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "volumes": [{"path": "/data/app", "unknown": "x"}],
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="volumes\[0\] contains unsupported keys"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_compose_flags(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
                "compose_flags": "  ",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="compose_flags.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_invalid_compose_path(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "v1.0.0",
                "compose_path": "../docker-compose.yml",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError,
            match="compose_path must stay within the checked-out repository",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_source_specific_conflicts(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "v1.0.0",
                "compose_path": "docker-compose.yml",
                "compose_url": "https://example.com/compose.yml",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError,
            match="source-specific settings conflict with",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_valid_compose_url_app(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
            }
        ]
        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
        )
        assert result["hosts"]["testhost"]["docker_app"][0]["name"] == "app"

    def test_normalizes_compose_url_sha256_to_lowercase(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "A" * 64,
            }
        ]

        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
        )

        assert result["hosts"]["testhost"]["docker_app"][0]["sha256"] == "a" * 64

    def test_accepts_valid_git_app(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "v1.0.0",
                "compose_path": "deploy/docker-compose.yml",
                "discovery_service": "app",
                "homepage": {"name": "App", "group": "Apps", "icon": "mdi-apps"},
            }
        ]
        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
        )
        assert result["hosts"]["testhost"]["docker_app"][0]["source"] == "git"

    def test_normalizes_git_app_string_fields(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "  app  ",
                "source": " git ",
                "repo_url": " https://example.com/repo.git ",
                "ref": " main ",
                "compose_path": " deploy/docker-compose.yml ",
            }
        ]

        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
        )

        app = result["hosts"]["testhost"]["docker_app"][0]
        assert app["name"] == "app"
        assert app["source"] == "git"
        assert app["repo_url"] == "https://example.com/repo.git"
        assert app["ref"] == "main"
        assert app["compose_path"] == "deploy/docker-compose.yml"

    def test_accepts_valid_git_app_without_compose_path(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "main",
            }
        ]
        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
        )
        assert result["hosts"]["testhost"]["docker_app"][0]["source"] == "git"

    def test_rejects_docker_hosts_without_homepage_host(self, minimal_config):
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
            }
        ]
        with pytest.raises(
            InfrastructureValidationError,
            match="Docker discovery requires exactly one Homepage host",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_multiple_homepage_hosts_for_docker_discovery(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["samba", "homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "compose_url",
                "compose_url": "https://example.com/compose.yml",
                "sha256": "a" * 64,
            }
        ]
        minimal_config["hosts"]["homepage2"] = {
            "description": "Second Homepage host",
            "group": "infra",
            "ip": "192.168.1.51",
            "vmid": 151,
            "ansible_roles": ["homepage"],
            "services": {},
        }
        with pytest.raises(
            InfrastructureValidationError,
            match="Docker discovery requires exactly one Homepage host",
        ):
            validate_infrastructure_config(
                minimal_config,
                "spec.yml",
                {"samba", "homepage"},
            )

    def test_accepts_valid_compose_template_app(self, minimal_config, tmp_path):
        # Create a template file so the path validation passes
        templates_dir = tmp_path / "templates"
        apps_dir = templates_dir / "apps" / "myapp"
        apps_dir.mkdir(parents=True)
        (apps_dir / "docker-compose.yml.j2").write_text("services: {}")

        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["homepage"]
        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "myapp",
                "source": "homelab_template",
                "compose_template": "apps/myapp/docker-compose.yml.j2",
            }
        ]
        result = validate_infrastructure_config(
            minimal_config,
            "spec.yml",
            {"homepage", "samba"},
            templates_dir,
        )
        assert result["hosts"]["testhost"]["docker_app"][0]["name"] == "myapp"

    def test_rejects_missing_compose_template_file(self, minimal_config, tmp_path):
        templates_dir = tmp_path / "templates"
        templates_dir.mkdir()

        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "homelab_template",
                "compose_template": "apps/nonexistent/docker-compose.yml.j2",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="references missing template"
        ):
            validate_infrastructure_config(
                minimal_config, "spec.yml", SAMBA_ROLES, templates_dir
            )


class TestGuestTypeValidation:
    def test_accepts_vm_guest_with_template_vmid(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["guest_type"] == "vm"

    def test_rejects_invalid_guest_type(self, minimal_config):
        minimal_config["hosts"]["testhost"]["guest_type"] = "invalid"
        with pytest.raises(
            InfrastructureValidationError, match="guest_type must be one of"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_vm_missing_template_vmid(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["ansible_common"] = False
        host["ansible_roles"] = []
        with pytest.raises(
            InfrastructureValidationError,
            match="template_vmid is required for VM hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_template_vmid_on_lxc(self, minimal_config):
        minimal_config["hosts"]["testhost"]["template_vmid"] = 9000
        with pytest.raises(
            InfrastructureValidationError,
            match="template_vmid is only valid for VM hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_cloud_init_user_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["cloud_init_user"] = "coder"
        host["ansible_common"] = False
        host["ansible_roles"] = []
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["cloud_init_user"] == "coder"

    def test_accepts_cpu_type_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["cpu_type"] = "host"
        host["ansible_common"] = False
        host["ansible_roles"] = []
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["cpu_type"] == "host"

    def test_rejects_cloud_init_user_on_lxc(self, minimal_config):
        minimal_config["hosts"]["testhost"]["cloud_init_user"] = "coder"
        with pytest.raises(
            InfrastructureValidationError,
            match="cloud_init_user is only valid for VM hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_cpu_type_on_lxc(self, minimal_config):
        minimal_config["hosts"]["testhost"]["cpu_type"] = "host"
        with pytest.raises(
            InfrastructureValidationError,
            match="cpu_type is only valid for VM hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_mounts_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        host["mounts"] = [{"host": "/mnt/data", "lxc": "/data"}]
        with pytest.raises(
            InfrastructureValidationError,
            match="mounts is only valid for managed LXC hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_docker_app_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        host["docker_app"] = [
            {
                "name": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "main",
            }
        ]
        with pytest.raises(
            InfrastructureValidationError, match="docker_app is not valid for VM hosts"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_ansible_common_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = True
        with pytest.raises(
            InfrastructureValidationError,
            match="ansible_common can only be true for LXC",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_privileged_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        host["privileged"] = False
        with pytest.raises(
            InfrastructureValidationError,
            match="privileged is only valid for LXC hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_nesting_on_vm(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        host["nesting"] = True
        with pytest.raises(
            InfrastructureValidationError,
            match="nesting is only valid for LXC hosts",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_template_vmid_for_proxmox_host(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["group"] = "proxmox_host"
        host["ansible_roles"] = ["proxmox-host"]
        host["template_vmid"] = 9000
        del host["vmid"]
        with pytest.raises(
            InfrastructureValidationError,
            match="template_vmid is not valid for proxmox_host entries",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"proxmox-host"})

    def test_vm_can_have_no_ansible_work(self, minimal_config):
        host = minimal_config["hosts"]["testhost"]
        host["guest_type"] = "vm"
        host["template_vmid"] = 9000
        host["ansible_common"] = False
        host["ansible_roles"] = []
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["guest_type"] == "vm"

    def test_rejects_path_traversal_in_compose_template(self, minimal_config, tmp_path):
        templates_dir = tmp_path / "templates"
        templates_dir.mkdir()

        minimal_config["hosts"]["testhost"]["docker_app"] = [
            {
                "name": "app",
                "source": "homelab_template",
                "compose_template": "../../etc/passwd",
            }
        ]
        with pytest.raises(InfrastructureValidationError, match="must stay within"):
            validate_infrastructure_config(
                minimal_config, "spec.yml", SAMBA_ROLES, templates_dir
            )


# ---------------------------------------------------------------------------
# Homepage / bookmark validation
# ---------------------------------------------------------------------------


class TestBookmarkValidation:
    def test_rejects_unknown_homepage_key(self, minimal_config):
        minimal_config["homepage"] = {"unknown": True}
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_non_list_bookmarks(self, minimal_config):
        minimal_config["homepage"] = {"bookmarks": "not a list"}
        with pytest.raises(
            InfrastructureValidationError, match="bookmarks must be a list"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bookmark_referencing_unknown_host(self, minimal_config):
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "nonexistent", "service": "web"}]
        }
        with pytest.raises(
            InfrastructureValidationError, match="references unknown host"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bookmark_referencing_unknown_service(self, minimal_config):
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "testhost", "service": "nonexistent"}]
        }
        with pytest.raises(
            InfrastructureValidationError, match="references unknown service"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_bookmark_for_non_http_non_proxied_service(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["smb"] = {
            "description": "SMB",
            "port": 445,
            "proto": "smb",
        }
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "testhost", "service": "smb"}]
        }
        with pytest.raises(
            InfrastructureValidationError,
            match="must reference an http/https service or a proxied service",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_bookmark_for_proxied_service(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proxy"] = True
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "testhost", "service": "web"}]
        }
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["homepage"]["bookmarks"][0]["host"] == "testhost"

    def test_rejects_unknown_bookmark_key(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proxy"] = True
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "testhost", "service": "web", "unknown": True}]
        }
        with pytest.raises(
            InfrastructureValidationError, match="unsupported keys.*unknown"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_bookmark_name(self, minimal_config):
        minimal_config["hosts"]["testhost"]["services"]["web"]["proxy"] = True
        minimal_config["homepage"] = {
            "bookmarks": [{"host": "testhost", "service": "web", "name": "  "}]
        }
        with pytest.raises(
            InfrastructureValidationError, match="name.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)


# ---------------------------------------------------------------------------
# Role validation
# ---------------------------------------------------------------------------


class TestRoleValidation:
    def test_rejects_missing_role_reference(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["nonexistent-role"]
        with pytest.raises(
            InfrastructureValidationError,
            match="references missing roles.*nonexistent-role",
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_accepts_valid_role_reference(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["samba"]
        result = validate_infrastructure_config(minimal_config, "spec.yml", {"samba"})
        assert result["hosts"]["testhost"]["ansible_roles"] == ["samba"]

    def test_accepts_string_role_reference_and_normalizes_to_list(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = " homepage "
        result = validate_infrastructure_config(minimal_config, "spec.yml", {"homepage"})
        assert result["hosts"]["testhost"]["ansible_roles"] == ["homepage"]

    def test_rejects_duplicate_roles(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = ["samba", "samba"]
        with pytest.raises(
            InfrastructureValidationError, match="duplicate role 'samba'"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", {"samba"})

    def test_rejects_empty_role_string(self, minimal_config):
        minimal_config["hosts"]["testhost"]["ansible_roles"] = [""]
        with pytest.raises(InfrastructureValidationError, match="non-empty string"):
            validate_infrastructure_config(minimal_config, "spec.yml", set())

    def test_implicit_role_from_hostname(self, minimal_config):
        """When ansible_roles is not set but hostname matches a role, use it implicitly."""
        del minimal_config["hosts"]["testhost"]["ansible_roles"]
        # Rename host to match a known role
        config = dict(minimal_config)
        config["hosts"] = {"samba": dict(minimal_config["hosts"]["testhost"])}
        result = validate_infrastructure_config(config, "spec.yml", {"samba"})
        # Should succeed — implicit role resolution
        assert result is not None


# ---------------------------------------------------------------------------
# DNS servers validation
# ---------------------------------------------------------------------------


class TestDnsServersValidation:
    def test_rejects_invalid_dns_server_entry(self, minimal_config):
        minimal_config["hosts"]["testhost"]["dns_servers"] = ["not-an-ip"]
        with pytest.raises(
            InfrastructureValidationError, match="dns_servers.*valid IP"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_accepts_valid_dns_servers(self, minimal_config):
        minimal_config["hosts"]["testhost"]["dns_servers"] = ["1.1.1.1", "8.8.8.8"]
        result = validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)
        assert result["hosts"]["testhost"]["dns_servers"] == ["1.1.1.1", "8.8.8.8"]


# ---------------------------------------------------------------------------
# Tags validation
# ---------------------------------------------------------------------------


class TestTagsValidation:
    def test_rejects_non_list_tags(self, minimal_config):
        minimal_config["hosts"]["testhost"]["tags"] = "not-a-list"
        with pytest.raises(InfrastructureValidationError, match="tags must be a list"):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

    def test_rejects_empty_tag_string(self, minimal_config):
        minimal_config["hosts"]["testhost"]["tags"] = ["valid", ""]
        with pytest.raises(
            InfrastructureValidationError, match="tags.*non-empty string"
        ):
            validate_infrastructure_config(minimal_config, "spec.yml", SAMBA_ROLES)

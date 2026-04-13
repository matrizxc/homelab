"""Host-rename scenario tests — ensure renaming a host in infrastructure.yml
propagates correctly through all derived outputs.

These tests simulate renaming a host and verify that URLs, DNS records,
bookmarks, and mount references all follow the new name without requiring
secondary edits.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from infrastructure_helpers import (
    homepage_bookmarks,
    host_dns_target_ip,
    primary_service_url,
    service_alias_records,
    service_hostnames,
    service_urls,
)
from infrastructure_spec import validate_infrastructure_config


def _rename_host(config: dict, old_name: str, new_name: str) -> dict:
    """Deep-copy config and rename a host key, updating bookmark references."""
    config = copy.deepcopy(config)
    host_data = config["hosts"].pop(old_name)
    config["hosts"][new_name] = host_data

    # Update bookmark references
    for bookmark in config.get("homepage", {}).get("bookmarks", []):
        if bookmark["host"] == old_name:
            bookmark["host"] = new_name

    return config


# ---------------------------------------------------------------------------
# Rename scenarios
# ---------------------------------------------------------------------------


class TestHostRenamePropagation:
    """Verify that renaming a host propagates through all derived outputs."""

    def test_rename_propagates_to_service_urls(self, full_config):
        original = service_urls(
            full_config, "infra",
            full_config["hosts"]["infra"]["services"]["dns-ui"],
            "example.com",
        )

        renamed = _rename_host(full_config, "infra", "core")
        result = service_urls(
            renamed, "core",
            renamed["hosts"]["core"]["services"]["dns-ui"],
            "example.com",
        )

        # The proxy_hostname "dns" should be preserved — only the host key changed
        assert result == original

    def test_rename_propagates_to_dns_target_ip(self, full_config):
        original = host_dns_target_ip(
            full_config, "infra", full_config["hosts"]["infra"]
        )

        renamed = _rename_host(full_config, "infra", "core")
        result = host_dns_target_ip(
            renamed, "core", renamed["hosts"]["core"]
        )

        assert result == original

    def test_rename_propagates_to_alias_records(self, full_config):
        original_records = service_alias_records(full_config)
        original_dns_alias = next(
            r for r in original_records if r.get("alias") == "dns"
        )

        renamed = _rename_host(full_config, "infra", "core")
        renamed_records = service_alias_records(renamed)
        renamed_dns_alias = next(
            r for r in renamed_records if r.get("alias") == "dns"
        )

        # The alias record should still point to the same IP
        assert renamed_dns_alias["ip"] == original_dns_alias["ip"]
        # But the host reference should be updated
        assert renamed_dns_alias["host"] == "core"

    def test_rename_propagates_to_bookmarks(self, full_config):
        renamed = _rename_host(full_config, "infra", "core")
        result = homepage_bookmarks(renamed, "example.com")

        # The DNS bookmark should still resolve correctly
        dns_bookmark = next(b for b in result if "DNS" in b["name"])
        assert dns_bookmark["url"] == "https://dns.example.com"

    def test_rename_non_proxied_host(self, full_config):
        """Renaming a non-proxied host should update its FQDN in URLs."""
        original = service_urls(
            full_config, "samba",
            full_config["hosts"]["samba"]["services"]["smb"],
            "example.com",
        )

        renamed = _rename_host(full_config, "samba", "files")
        result = service_urls(
            renamed, "files",
            renamed["hosts"]["files"]["services"]["smb"],
            "example.com",
        )

        # SMB URL should use the new hostname
        assert result == ["smb://files.internal"]

    def test_rename_preserves_proxy_hostname(self, full_config):
        """Renaming a host should NOT change its proxy_hostname values."""
        renamed = _rename_host(full_config, "infra", "core")
        svc = renamed["hosts"]["core"]["services"]["dns-ui"]
        assert svc["proxy_hostname"] == "dns"

        hostnames = service_hostnames(renamed, "core", svc, "example.com")
        assert hostnames == ["dns.example.com"]


class TestHostRenameValidation:
    """Verify that renamed configs still pass validation."""

    def test_renamed_config_validates(self, full_config, available_roles):
        renamed = _rename_host(full_config, "infra", "core")
        # Update role references if needed
        renamed["hosts"]["core"]["ansible_roles"] = ["technitium", "homepage", "traefik"]
        result = validate_infrastructure_config(renamed, "spec.yml", available_roles)
        assert "core" in result["hosts"]
        assert "infra" not in result["hosts"]

    def test_renamed_bookmark_validates(self, full_config, available_roles):
        renamed = _rename_host(full_config, "infra", "core")
        renamed["hosts"]["core"]["ansible_roles"] = ["technitium", "homepage", "traefik"]
        result = validate_infrastructure_config(renamed, "spec.yml", available_roles)
        # Bookmark should reference the new host name
        bookmarks = result.get("homepage", {}).get("bookmarks", [])
        dns_bookmark = next(b for b in bookmarks if b.get("service") == "dns-ui")
        assert dns_bookmark["host"] == "core"


class TestNoHardcodedHostLookups:
    """Verify that helpers never hardcode host names like 'infra' or 'pve'."""

    def test_dns_target_ip_uses_config_not_hardcoded(self, full_config):
        """Change the dns_server IP and verify host_dns_target_ip follows."""
        full_config["dns_server"] = "192.168.1.99"
        host = full_config["hosts"]["infra"]
        # infra has proxied services where service_hostname == hostname
        # (only if there's a proxied service without proxy_hostname)
        # Let's add one to test
        full_config["hosts"]["infra"]["services"]["api"] = {
            "port": 8080,
            "proto": "http",
            "proxy": True,
            # no proxy_hostname → service_hostname returns "infra"
        }
        result = host_dns_target_ip(full_config, "infra", host)
        assert result == "192.168.1.99"  # follows dns_server, not hardcoded

    def test_alias_records_use_config_dns_server(self, full_config):
        """Change the dns_server IP and verify alias records follow."""
        full_config["dns_server"] = "192.168.1.99"
        records = service_alias_records(full_config)
        for record in records:
            if record.get("alias") == "dns":
                assert record["ip"] == "192.168.1.99"
                break
        else:
            pytest.fail("Expected 'dns' alias record")

    def test_service_urls_use_config_domain(self, full_config):
        """Change the domain and verify URLs follow."""
        full_config["domain"] = "lan"
        svc = {"port": 80, "proto": "http", "proxy": True}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert "myhost.lan" in result[0]

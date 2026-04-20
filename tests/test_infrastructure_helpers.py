"""Tests for ansible/infrastructure_helpers.py — URL, DNS, and bookmark semantics.

These tests validate that the shared helper layer produces correct URLs,
DNS targets, alias records, and bookmark data for all service configurations.
"""

from __future__ import annotations

from typing import Any

import pytest

from infrastructure_helpers import (
    homepage_bookmarks,
    host_config,
    host_dns_target_ip,
    host_mount_path,
    host_mount_paths,
    host_mounts,
    host_service,
    hostname_for_ip,
    primary_service_url,
    service_alias_records,
    service_hostname,
    service_hostnames,
    service_urls,
)


# ---------------------------------------------------------------------------
# service_hostname
# ---------------------------------------------------------------------------


class TestServiceHostname:
    def test_returns_hostname_when_no_proxy_hostname(self):
        assert service_hostname("myhost", {"port": 80, "proto": "http"}) == "myhost"

    def test_returns_proxy_hostname_when_set(self):
        svc = {"port": 80, "proto": "http", "proxy_hostname": "app"}
        assert service_hostname("myhost", svc) == "app"

    def test_returns_hostname_when_proxy_hostname_empty(self):
        svc = {"port": 80, "proto": "http", "proxy_hostname": ""}
        assert service_hostname("myhost", svc) == "myhost"

    def test_returns_hostname_when_proxy_hostname_whitespace(self):
        svc = {"port": 80, "proto": "http", "proxy_hostname": "  "}
        assert service_hostname("myhost", svc) == "myhost"


# ---------------------------------------------------------------------------
# host_config / host_service / host_mounts
# ---------------------------------------------------------------------------


class TestHostAccessors:
    def test_host_config_returns_host_data(self, full_config):
        result = host_config(full_config, "infra")
        assert result["ip"] == "192.168.1.120"

    def test_host_config_raises_on_unknown_host(self, full_config):
        with pytest.raises(KeyError):
            host_config(full_config, "nonexistent")

    def test_host_service_returns_service_data(self, full_config):
        result = host_service(full_config, "infra", "dns-ui")
        assert result["port"] == 5380

    def test_host_service_raises_on_unknown_service(self, full_config):
        with pytest.raises(KeyError):
            host_service(full_config, "infra", "nonexistent")

    def test_host_mounts_returns_mounts(self, full_config):
        result = host_mounts(full_config, "samba")
        assert len(result) == 2
        assert result[0]["lxc"] == "/data/files"

    def test_host_mounts_returns_empty_for_no_mounts(self, full_config):
        result = host_mounts(full_config, "infra")
        assert result == []

    def test_host_mount_paths(self, full_config):
        result = host_mount_paths(full_config, "samba")
        assert result == ["/data/files", "/data/media"]

    def test_host_mount_path_default(self, full_config):
        result = host_mount_path(full_config, "samba")
        assert result == "/data/files"  # first mount

    def test_host_mount_path_specific(self, full_config):
        result = host_mount_path(full_config, "samba", "/data/media")
        assert result == "/data/media"

    def test_host_mount_path_raises_on_no_mounts(self, full_config):
        with pytest.raises(KeyError, match="no declared mounts"):
            host_mount_path(full_config, "infra")

    def test_host_mount_path_raises_on_unknown_path(self, full_config):
        with pytest.raises(KeyError, match="no mount with lxc path"):
            host_mount_path(full_config, "samba", "/nonexistent")


# ---------------------------------------------------------------------------
# service_hostnames
# ---------------------------------------------------------------------------


class TestServiceHostnames:
    def test_proxied_tls_dns_returns_public_domain(self, full_config):
        svc = host_service(full_config, "infra", "dns-ui")
        result = service_hostnames(full_config, "infra", svc, "example.com")
        assert result == ["dns.example.com"]

    def test_proxied_no_tls_returns_internal_domain(self, full_config):
        svc = {"port": 80, "proto": "http", "proxy": True}
        result = service_hostnames(full_config, "infra", svc, "example.com")
        assert result == ["infra.internal"]

    def test_proxied_with_proxy_hostname_no_tls(self, full_config):
        svc = {"port": 80, "proto": "http", "proxy": True, "proxy_hostname": "app"}
        result = service_hostnames(full_config, "myhost", svc, "example.com")
        assert result == ["app.internal"]

    def test_non_proxied_returns_hostname_domain(self, full_config):
        svc = {"port": 80, "proto": "http"}
        result = service_hostnames(full_config, "myhost", svc, "example.com")
        assert result == ["myhost.internal"]

    def test_proxied_tls_internal_returns_internal_domain(self, full_config):
        svc = {"port": 80, "proto": "http", "proxy": True, "tls": "internal"}
        result = service_hostnames(full_config, "myhost", svc, "example.com")
        assert result == ["myhost.internal"]


# ---------------------------------------------------------------------------
# service_urls
# ---------------------------------------------------------------------------


class TestServiceUrls:
    def test_proxied_tls_dns_returns_https(self, full_config):
        svc = host_service(full_config, "infra", "dns-ui")
        result = service_urls(full_config, "infra", svc, "example.com")
        assert result == ["https://dns.example.com"]

    def test_proxied_tls_internal_returns_https(self, full_config):
        svc = {"port": 80, "proto": "http", "proxy": True, "tls": "internal"}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert result == ["https://myhost.internal"]

    def test_proxied_no_tls_returns_http(self, full_config):
        svc = {"port": 80, "proto": "http", "proxy": True}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert result == ["http://myhost.internal"]

    def test_non_proxied_http_returns_url_with_port(self, full_config):
        svc = {"port": 8080, "proto": "http"}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert result == ["http://myhost.internal:8080"]

    def test_non_proxied_https_returns_url_with_port(self, full_config):
        svc = {"port": 8443, "proto": "https"}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert result == ["https://myhost.internal:8443"]

    def test_smb_returns_smb_url(self, full_config):
        svc = {"port": 445, "proto": "smb"}
        result = service_urls(full_config, "samba", svc, "example.com")
        assert result == ["smb://samba.internal"]

    def test_dns_returns_udp_and_tcp(self, full_config):
        svc = {"port": 53, "proto": "dns"}
        result = service_urls(full_config, "infra", svc, "example.com")
        assert result == ["infra.internal:53/udp", "infra.internal:53/tcp"]

    def test_unknown_proto_returns_empty(self, full_config):
        svc = {"port": 25, "proto": "smtp"}
        result = service_urls(full_config, "myhost", svc, "example.com")
        assert result == []


# ---------------------------------------------------------------------------
# primary_service_url
# ---------------------------------------------------------------------------


class TestPrimaryServiceUrl:
    def test_returns_url_for_proxied_service(self, full_config):
        svc = host_service(full_config, "infra", "dns-ui")
        result = primary_service_url(full_config, "infra", svc, "example.com")
        assert result == "https://dns.example.com"

    def test_returns_url_for_http_service(self, full_config):
        svc = {"port": 8080, "proto": "http"}
        result = primary_service_url(full_config, "myhost", svc, "example.com")
        assert result == "http://myhost.internal:8080"

    def test_returns_none_for_smb(self, full_config):
        svc = {"port": 445, "proto": "smb"}
        result = primary_service_url(full_config, "samba", svc, "example.com")
        assert result is None

    def test_returns_none_for_dns(self, full_config):
        svc = {"port": 53, "proto": "dns"}
        result = primary_service_url(full_config, "infra", svc, "example.com")
        assert result is None


# ---------------------------------------------------------------------------
# host_dns_target_ip
# ---------------------------------------------------------------------------


class TestHostDnsTargetIp:
    def test_proxied_host_with_hostname_match_returns_dns_server(self, full_config):
        """A host whose own hostname is used as the route (no proxy_hostname)
        and has proxy: true should resolve to the DNS server (ingress IP)."""
        # infra has dns-ui with proxy_hostname="dns", so infra itself
        # doesn't match hostname==service_hostname for dns-ui.
        # But if we add a proxied service without proxy_hostname...
        config = dict(full_config)
        config["hosts"]["myhost"] = {
            "ip": "192.168.1.200",
            "services": {
                "web": {
                    "port": 80,
                    "proto": "http",
                    "proxy": True,
                    # no proxy_hostname → service_hostname returns "myhost"
                }
            },
        }
        host = config["hosts"]["myhost"]
        result = host_dns_target_ip(config, "myhost", host)
        assert result == "192.168.1.120"  # dns_server IP

    def test_non_proxied_host_returns_own_ip(self, full_config):
        host = full_config["hosts"]["samba"]
        result = host_dns_target_ip(full_config, "samba", host)
        assert result == "192.168.1.110"

    def test_proxied_host_with_proxy_hostname_returns_own_ip(self, full_config):
        """When proxy_hostname differs from the host's own name, the host
        itself should still resolve to its own IP (the alias gets the proxy IP)."""
        host = full_config["hosts"]["infra"]
        result = host_dns_target_ip(full_config, "infra", host)
        # infra has dns-ui with proxy_hostname="dns" and homepage with proxy_hostname="home"
        # Neither has service_hostname == "infra", so infra resolves to its own IP
        assert result == "192.168.1.120"  # coincidentally same as dns_server

    def test_host_with_no_services_returns_own_ip(self, full_config):
        host = {"ip": "192.168.1.200", "services": {}}
        result = host_dns_target_ip(full_config, "orphan", host)
        assert result == "192.168.1.200"

    def test_route_lock_internal_hostname_targets_proxy_ip(self):
        config = {
            "domain": "internal",
            "dns_server": "192.168.1.120",
            "hosts": {
                "apps": {
                    "ip": "192.168.1.50",
                    "services": {},
                }
            },
        }
        lock_data = {
            "version": 2,
            "apps": [
                {
                    "host": "apps",
                    "app": "chat",
                    "source": "git",
                    "repo_url": "https://example.com/chat.git",
                    "ref": "main",
                    "compose_services": ["chat"],
                    "routes": [
                        {
                            "compose_service": "chat",
                            "router": "chat",
                            "service": "chat",
                            "service_port": 3000,
                            "published_port": 3000,
                            "hostnames": ["apps.${INTERNAL_DOMAIN}"],
                            "entrypoints": ["websecure"],
                            "tls": True,
                        }
                    ],
                }
            ],
        }

        result = host_dns_target_ip(
            config,
            "apps",
            config["hosts"]["apps"],
            lock_data,
            "example.com",
        )

        assert result == "192.168.1.120"

    def test_route_lock_public_only_hostname_keeps_backend_ip(self):
        config = {
            "domain": "internal",
            "dns_server": "192.168.1.120",
            "hosts": {
                "apps": {
                    "ip": "192.168.1.50",
                    "services": {},
                }
            },
        }
        lock_data = {
            "version": 2,
            "apps": [
                {
                    "host": "apps",
                    "app": "chat",
                    "source": "git",
                    "repo_url": "https://example.com/chat.git",
                    "ref": "main",
                    "compose_services": ["chat"],
                    "routes": [
                        {
                            "compose_service": "chat",
                            "router": "chat",
                            "service": "chat",
                            "service_port": 3000,
                            "published_port": 3000,
                            "hostnames": ["apps.${PUBLIC_DOMAIN}"],
                            "entrypoints": ["websecure"],
                            "tls": True,
                        }
                    ],
                }
            ],
        }

        result = host_dns_target_ip(
            config,
            "apps",
            config["hosts"]["apps"],
            lock_data,
            "example.com",
        )

        assert result == "192.168.1.50"


# ---------------------------------------------------------------------------
# service_alias_records
# ---------------------------------------------------------------------------


class TestServiceAliasRecords:
    def test_returns_aliases_for_proxy_hostname_services(self, full_config):
        records = service_alias_records(full_config)
        # dns-ui has proxy_hostname="dns", homepage has proxy_hostname="home"
        aliases = {r["alias"] for r in records}
        assert "dns" in aliases
        assert "home" in aliases

    def test_alias_records_point_to_dns_server_for_proxied_services(self, full_config):
        records = service_alias_records(full_config)
        for record in records:
            if record["alias"] == "dns":
                assert record["ip"] == "192.168.1.120"  # dns_server
                assert record["service"] == "dns-ui"
                break
        else:
            pytest.fail("Expected 'dns' alias record not found")

    def test_no_aliases_for_services_without_proxy_hostname(self, full_config):
        records = service_alias_records(full_config)
        # proxmox-ui has proxy but no proxy_hostname → no alias
        aliases = {r["alias"] for r in records}
        assert "pve" not in aliases

    def test_no_aliases_for_non_proxied_services(self, full_config):
        records = service_alias_records(full_config)
        aliases = {r["alias"] for r in records}
        # samba smb service has no proxy → no alias
        assert "samba" not in aliases

    def test_dhcp_hosts_excluded(self, full_config):
        full_config["hosts"]["dhcp-host"] = {
            "ip": "dhcp",
            "services": {
                "web": {
                    "port": 80,
                    "proto": "http",
                    "proxy": True,
                    "proxy_hostname": "dhcpapp",
                }
            },
        }
        records = service_alias_records(full_config)
        aliases = {r["alias"] for r in records}
        assert "dhcpapp" not in aliases

    def test_records_are_sorted_by_hostname_then_service(self, full_config):
        records = service_alias_records(full_config)
        # Verify deterministic ordering
        keys = [(r["host"], r["service"]) for r in records]
        assert keys == sorted(keys)


# ---------------------------------------------------------------------------
# hostname_for_ip
# ---------------------------------------------------------------------------


class TestHostnameForIp:
    def test_returns_hostname_for_known_ip(self, full_config):
        assert hostname_for_ip(full_config, "192.168.1.120") == "infra"

    def test_returns_none_for_unknown_ip(self, full_config):
        assert hostname_for_ip(full_config, "10.0.0.1") is None

    def test_returns_first_hostname_for_duplicate_ip(self, full_config):
        # This shouldn't happen in valid configs, but test the behavior
        full_config["hosts"]["dup"] = {"ip": "192.168.1.120", "services": {}}
        result = hostname_for_ip(full_config, "192.168.1.120")
        # Should return one of them (sorted order → "dup" comes before "infra")
        assert result in ("dup", "infra")


# ---------------------------------------------------------------------------
# homepage_bookmarks
# ---------------------------------------------------------------------------


class TestHomepageBookmarks:
    def test_returns_bookmark_data(self, full_config):
        result = homepage_bookmarks(full_config, "example.com")
        assert len(result) == 2

    def test_proxied_bookmark_has_https_url(self, full_config):
        result = homepage_bookmarks(full_config, "example.com")
        dns_bookmark = next(b for b in result if b["name"] == "DNS")
        assert dns_bookmark["url"] == "https://dns.example.com"

    def test_proxied_bookmark_uses_proxy_hostname(self, full_config):
        result = homepage_bookmarks(full_config, "example.com")
        dns_bookmark = next(b for b in result if b["name"] == "DNS")
        # The URL should use the proxy_hostname, not the host name
        assert "dns.example.com" in dns_bookmark["url"]

    def test_bookmark_defaults_group_to_management(self, full_config):
        # Remove group from bookmark
        for b in full_config["homepage"]["bookmarks"]:
            if "group" in b:
                del b["group"]
        result = homepage_bookmarks(full_config, "example.com")
        assert all(b["group"] == "Management" for b in result)

    def test_bookmark_defaults_name_to_service_description(self, full_config):
        # Remove name from bookmark
        for b in full_config["homepage"]["bookmarks"]:
            if "name" in b:
                del b["name"]
        result = homepage_bookmarks(full_config, "example.com")
        descriptions = {b["name"] for b in result}
        assert "Proxmox Web UI" in descriptions
        assert "DNS Web UI" in descriptions

    def test_bookmark_defaults_icon_to_service_icon(self, full_config):
        # Remove icon from bookmark
        for b in full_config["homepage"]["bookmarks"]:
            if "icon" in b:
                del b["icon"]
        result = homepage_bookmarks(full_config, "example.com")
        icons = {b["icon"] for b in result}
        assert "proxmox.png" in icons
        assert "technitium.png" in icons

    def test_empty_homepage_returns_empty_list(self, full_config):
        del full_config["homepage"]
        result = homepage_bookmarks(full_config, "example.com")
        assert result == []

    def test_url_override_takes_precedence(self, full_config):
        full_config["homepage"]["bookmarks"][0]["url"] = "https://192.168.1.100:8006"
        result = homepage_bookmarks(full_config, "example.com")
        proxmox_bookmark = next(b for b in result if b["name"] == "Proxmox")
        assert proxmox_bookmark["url"] == "https://192.168.1.100:8006"

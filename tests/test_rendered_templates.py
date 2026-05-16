from __future__ import annotations

import copy
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from docker_app_routes import docker_app_route_entries, resolve_hostname_template
from infrastructure_helpers import (
    primary_service_url,
    proxmox_host,
    proxmox_hostname,
    service_hostname,
    service_hostnames,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


def _render_template(template_dir: Path, template_name: str, **context: object) -> str:
    environment = Environment(
        loader=FileSystemLoader(str(template_dir)),
        keep_trailing_newline=True,
    )
    environment.filters.update(
        {
            "homelab_docker_route_entries": docker_app_route_entries,
            "homelab_resolve_route_hostname": resolve_hostname_template,
            "homelab_service_url": primary_service_url,
            "homelab_service_hostname": service_hostname,
            "homelab_service_hostnames": service_hostnames,
            "homelab_proxmox_host": proxmox_host,
            "homelab_proxmox_hostname": proxmox_hostname,
        }
    )
    return environment.get_template(template_name).render(**context)


def test_homepage_proxmox_template_uses_configured_proxmox_hostname(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["hyper"] = config["hosts"].pop("pve")

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "homepage" / "templates",
        "proxmox.yaml.j2",
        infrastructure_config=config,
    )

    assert "hyper:" in rendered
    assert "https://192.168.1.234:8006" in rendered
    assert "pve:" not in rendered


def test_homepage_services_template_uses_guest_type_and_proxmox_hostname(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["hyper"] = config["hosts"].pop("pve")
    config["hosts"]["nixos"] = {
        "ip": "192.168.1.130",
        "vmid": 130,
        "guest_type": "vm",
        "description": "NixOS VM",
        "group": "apps",
        "services": {
            "openchamber": {
                "port": 3000,
                "proto": "http",
                "description": "OpenChamber Web UI",
                "proxy": True,
                "proxy_hostname": "openchamber",
                "tls": "dns",
            }
        },
    }

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "homepage" / "templates",
        "services.yaml.j2",
        infrastructure_config=config,
        public_domain="example.com",
    )

    assert "    - openchamber:" in rendered
    assert "nixos - OpenChamber Web UI" not in rendered
    assert "proxmoxNode: hyper" in rendered
    assert "proxmoxType: qemu" in rendered
    assert "node: hyper" in rendered
    assert "https://192.168.1.234:8006" in rendered


def test_traefik_route_service_template_uses_configured_proxmox_host(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["hyper"] = config["hosts"].pop("pve")

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "traefik" / "templates",
        "homelab-routed-guest-route.service.j2",
        infrastructure_config=config,
        _routed_guest_subnets=["192.168.2.0/24"],
    )

    assert 'via "192.168.1.234"' in rendered
    assert "hosts.pve" not in rendered


def test_traefik_dynamic_template_applies_sso_to_public_and_internal_dns_service_routes(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["infra"]["packages"] = [{"name": "oauth2-proxy"}]
    config["hosts"]["nixos"] = {
        "ip": "192.168.2.130",
        "vmid": 130,
        "guest_type": "vm",
        "description": "NixOS VM",
        "group": "apps",
        "services": {
            "openchamber": {
                "port": 3000,
                "proto": "http",
                "description": "OpenChamber Web UI",
                "proxy": True,
                "proxy_hostname": "openchamber",
                "tls": "dns",
                "sso": True,
            }
        },
    }

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "traefik" / "templates",
        "dynamic.yml.j2",
        infrastructure_config=config,
        public_domain="example.com",
        docker_app_route_lock={"version": 2, "apps": []},
        traefik_internal_cert_container_path="/certs/internal.crt",
        traefik_internal_key_container_path="/certs/internal.key",
    )

    assert "svc-nixos-openchamber:" in rendered
    assert 'rule: "Host(`openchamber.example.com`)"' in rendered
    assert "svc-nixos-openchamber-internal:" in rendered
    assert "HostRegexp(`(?i)^openchamber\\.internal(:[0-9]+)?$`)" in rendered
    assert "svc-nixos-openchamber-oauth2:" in rendered
    assert 'rule: "(Host(`openchamber.example.com`)) && PathPrefix(`/oauth2/`)"' in rendered
    assert "svc-nixos-openchamber-oauth2-internal:" in rendered
    assert "(HostRegexp(`(?i)^openchamber\\.internal(:[0-9]+)?$`)) && PathPrefix(`/oauth2/`)" in rendered
    assert rendered.count("svc-nixos-openchamber") >= 3
    assert rendered.count("pocket-id-forward-auth-errors") >= 3
    assert rendered.count("pocket-id-forward-auth") >= 4
    assert '"401": 302' in rendered


def test_traefik_dynamic_template_applies_forward_auth_to_internal_docker_routes(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["infra"]["packages"] = [{"name": "oauth2-proxy"}]
    docker_app_route_lock = {
        "version": 2,
        "apps": [
            {
                "host": "infra",
                "app": "homepage",
                "source": "homelab_template",
                "sso": {"mode": "forward_auth", "provider": "pocket-id"},
                "routes": [
                    {
                        "compose_service": "homepage",
                        "router": "homepage",
                        "service": "homepage",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": ["home.${PUBLIC_DOMAIN}", "home.${INTERNAL_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    }
                ],
            }
        ],
    }

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "traefik" / "templates",
        "dynamic.yml.j2",
        infrastructure_config=config,
        public_domain="example.com",
        docker_app_route_lock=docker_app_route_lock,
        traefik_internal_cert_container_path="/certs/internal.crt",
        traefik_internal_key_container_path="/certs/internal.key",
    )

    assert "docker-infra-homepage-homepage:" in rendered
    assert 'rule: "Host(`home.example.com`)"' in rendered
    assert "docker-infra-homepage-homepage-internal:" in rendered
    assert "HostRegexp(`(?i)^home\\.internal(:[0-9]+)?$`)" in rendered
    assert "docker-infra-homepage-homepage-oauth2:" in rendered
    assert 'rule: "(Host(`home.example.com`)) && PathPrefix(`/oauth2/`)"' in rendered
    assert "docker-infra-homepage-homepage-oauth2-internal:" in rendered
    assert "(HostRegexp(`(?i)^home\\.internal(:[0-9]+)?$`)) && PathPrefix(`/oauth2/`)" in rendered
    assert rendered.count("service: docker-infra-homepage-homepage") >= 2
    assert rendered.count("pocket-id-forward-auth-errors") >= 3
    assert rendered.count("pocket-id-forward-auth") >= 4
    assert '"401": 302' in rendered


def test_docker_app_override_template_handles_missing_homepage_metadata(full_config):
    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "templates",
        "compose.override.homelab.yml.j2",
        infrastructure_config=full_config,
        inventory_hostname="infra",
        _app={"name": "myapp"},
        _docker_app_discovery_service="app",
        _docker_app_lock_entry=None,
        public_domain="example.com",
    )

    assert 'homepage.group: "Infra"' in rendered
    assert 'homepage.name: "myapp"' in rendered
    assert 'homepage.icon: "mdi-docker"' in rendered


def test_docker_app_override_template_attaches_package_networks(full_config):
    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "templates",
        "compose.override.homelab.yml.j2",
        infrastructure_config=full_config,
        inventory_hostname="infra",
        _app={
            "name": "circles-proxy",
            "networks": {
                "ai-shared": {
                    "external": True,
                    "aliases": ["circles-proxy"],
                }
            },
        },
        _docker_app_discovery_service="circles-proxy",
        _docker_app_lock_entry=None,
        public_domain="example.com",
    )

    lines = [line for line in rendered.splitlines() if line.strip()]

    assert "    networks:" in lines
    assert "      ai-shared:" in lines
    assert "        aliases:" in lines
    assert "          - circles-proxy" in lines
    assert "networks:" in lines
    assert "  ai-shared:" in lines
    assert "    external: true" in lines


def test_docker_socket_proxy_firewall_allows_local_docker_interfaces_for_homepage_host():
    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "templates" / "docker-socket-proxy",
        "firewall.nft.j2",
        docker_socket_proxy_port=2375,
        _docker_socket_proxy_homepage_host_ip="192.168.1.120",
        _docker_socket_proxy_is_homepage_host=True,
        docker_socket_proxy_local_bridge_patterns=["docker0", "br-*"],
    )

    assert 'ip saddr 192.168.1.120 accept' in rendered
    assert 'iifname "docker0" accept' in rendered
    assert 'iifname "br-*" accept' in rendered

from __future__ import annotations

import copy
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from infrastructure_helpers import primary_service_url, proxmox_host, proxmox_hostname


REPO_ROOT = Path(__file__).resolve().parent.parent


def _render_template(template_dir: Path, template_name: str, **context: object) -> str:
    environment = Environment(
        loader=FileSystemLoader(str(template_dir)),
        keep_trailing_newline=True,
    )
    environment.filters.update(
        {
            "homelab_service_url": primary_service_url,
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
    assert "https://192.168.1.100:8006" in rendered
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
            "web": {
                "port": 8080,
                "proto": "http",
                "description": "NixOS Web UI",
            }
        },
    }

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "homepage" / "templates",
        "services.yaml.j2",
        infrastructure_config=config,
        public_domain="example.com",
    )

    assert "proxmoxNode: hyper" in rendered
    assert "proxmoxType: vm" in rendered
    assert "node: hyper" in rendered
    assert "https://192.168.1.100:8006" in rendered


def test_traefik_route_service_template_uses_configured_proxmox_host(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["hyper"] = config["hosts"].pop("pve")

    rendered = _render_template(
        REPO_ROOT / "ansible" / "roles" / "traefik" / "templates",
        "homelab-routed-guest-route.service.j2",
        infrastructure_config=config,
        _routed_guest_subnets=["192.168.2.0/24"],
    )

    assert "via 192.168.1.100" in rendered
    assert "hosts.pve" not in rendered

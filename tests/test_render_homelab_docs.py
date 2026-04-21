from __future__ import annotations

import copy
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_homelab_docs import (  # pyright: ignore[reportMissingImports]
    build_host_inventory,
    build_service_catalog,
    rendered_files,
)


def test_build_host_inventory_matches_runtime_ansible_common_default(full_config):
    inventory = build_host_inventory(full_config)
    pve = next(host for host in inventory if host["hostname"] == "pve")

    assert pve["ansible_common"] is False


def test_build_service_catalog_resolves_internal_tls_routes():
    config = {
        "domain": "internal",
        "hosts": {
            "infra": {
                "group": "infra",
                "ip": "192.168.1.120",
                "services": {},
            }
        },
    }
    route_lock = {
        "version": 2,
        "apps": [
            {
                "host": "infra",
                "app": "app",
                "source": "git",
                "repo_url": "https://example.com/repo.git",
                "ref": "main",
                "compose_services": ["app"],
                "routes": [
                    {
                        "compose_service": "app",
                        "router": "app",
                        "service": "app",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": ["app.${INTERNAL_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    }
                ],
            }
        ],
    }

    catalog = build_service_catalog(config, route_lock)

    assert catalog == [
        {
            "host": "infra",
            "service": "app",
            "group": "infra",
            "description": "Docker route for app",
            "proto": "http",
            "port": 3000,
            "proxy": True,
            "proxy_hostname": "app.internal",
            "tls": "internal",
            "route_source": "docker_app",
            "router": "app",
            "compose_service": "app",
            "backend_port": 3000,
            "urls": ["https://app.internal"],
        }
    ]


def test_build_host_inventory_normalizes_string_role_values(full_config):
    config = copy.deepcopy(full_config)
    config["hosts"]["infra"]["ansible_roles"] = " homepage "

    inventory = build_host_inventory(config)
    infra = next(host for host in inventory if host["hostname"] == "infra")

    assert infra["ansible_roles"] == ["homepage"]


def test_rendered_files_skips_route_lock_when_no_docker_apps(monkeypatch):
    def _fail_load() -> dict:
        raise AssertionError("route lock should not be loaded")

    monkeypatch.setattr("render_homelab_docs.load_docker_app_route_lock", _fail_load)

    files = rendered_files(
        {
            "domain": "internal",
            "gateway": "192.168.1.254",
            "subnet": "192.168.1.0/24",
            "dns_server": "192.168.1.120",
            "hosts": {
                "infra": {
                    "group": "infra",
                    "description": "Infra",
                    "ip": "192.168.1.120",
                    "vmid": 120,
                    "services": {},
                }
            },
        }
    )

    assert len(files) == 6

"""Shared test fixtures for homelab infrastructure tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest

# Ensure ansible/ is on sys.path so infrastructure_spec and infrastructure_helpers
# can be imported without Ansible installed.
ANSIBLE_DIR = Path(__file__).resolve().parent.parent / "ansible"
if str(ANSIBLE_DIR) not in sys.path:
    sys.path.insert(0, str(ANSIBLE_DIR))


@pytest.fixture
def minimal_config() -> dict[str, Any]:
    """The smallest valid infrastructure config."""
    return {
        "domain": "internal",
        "gateway": "192.168.1.254",
        "subnet": "192.168.1.0/24",
        "dns_server": "192.168.1.120",
        "hosts": {
            "testhost": {
                "description": "Test host",
                "group": "apps",
                "ip": "192.168.1.50",
                "vmid": 150,
                "ram": 512,
                "cores": 1,
                "disk": 4,
                "ansible_roles": ["samba"],
                "services": {
                    "web": {
                        "description": "Test web service",
                        "port": 8080,
                        "proto": "http",
                    }
                },
            },
        },
    }


@pytest.fixture
def available_roles() -> set[str]:
    """Standard set of available roles for validation."""
    return {"samba", "technitium", "homepage", "traefik", "immich", "opencloud", "garage", "proxmox-host", "sanoid"}


@pytest.fixture
def full_config() -> dict[str, Any]:
    """A more complete config with multiple hosts, proxy services, and bookmarks."""
    return {
        "domain": "internal",
        "gateway": "192.168.1.254",
        "subnet": "192.168.1.0/24",
        "dns_server": "192.168.1.120",
        "homepage": {
            "bookmarks": [
                {
                    "group": "Management",
                    "name": "Proxmox",
                    "host": "pve",
                    "service": "proxmox-ui",
                },
                {
                    "group": "Management",
                    "name": "DNS",
                    "host": "infra",
                    "service": "dns-ui",
                },
            ]
        },
        "hosts": {
            "pve": {
                "ip": "192.168.1.234",
                "description": "Proxmox VE",
                "group": "proxmox_host",
                "ansible_roles": ["proxmox-host", "sanoid"],
                "services": {
                    "proxmox-ui": {
                        "port": 8006,
                        "proto": "https",
                        "description": "Proxmox Web UI",
                        "icon": "proxmox.png",
                        "proxy": True,
                    }
                },
            },
            "infra": {
                "ip": "192.168.1.120",
                "vmid": 120,
                "description": "Infrastructure services",
                "group": "infra",
                "ram": 1024,
                "cores": 2,
                "disk": 4,
                "privileged": True,
                "ansible_roles": ["technitium", "homepage", "traefik"],
                "services": {
                    "dns": {
                        "port": 53,
                        "proto": "dns",
                        "description": "DNS Server",
                    },
                    "dns-ui": {
                        "port": 5380,
                        "proto": "http",
                        "description": "DNS Web UI",
                        "icon": "technitium.png",
                        "proxy": True,
                        "proxy_hostname": "dns",
                        "tls": "dns",
                    },
                    "homepage": {
                        "port": 3000,
                        "proto": "http",
                        "description": "Dashboard",
                        "proxy": True,
                        "proxy_hostname": "home",
                        "tls": "dns",
                    },
                },
            },
            "samba": {
                "ip": "192.168.1.110",
                "vmid": 110,
                "description": "File server",
                "group": "nas",
                "ram": 512,
                "cores": 1,
                "disk": 4,
                "ansible_roles": ["samba"],
                "mounts": [
                    {"host": "/mnt/tank/files", "lxc": "/data/files"},
                    {"host": "/mnt/tank/media", "lxc": "/data/media"},
                ],
                "services": {
                    "smb": {
                        "port": 445,
                        "proto": "smb",
                        "description": "File shares",
                    }
                },
            },
            "immich": {
                "ip": "192.168.1.112",
                "vmid": 112,
                "description": "Photo management",
                "group": "media",
                "ram": 4096,
                "cores": 4,
                "disk": 16,
                "privileged": True,
                "ansible_roles": ["immich"],
                "mounts": [
                    {"host": "/mnt/tank/immich", "lxc": "/data/immich"},
                    {"host": "/mnt/tank/media", "lxc": "/data/media"},
                ],
                "docker_app": [
                    {
                        "name": "immich",
                        "source": "homelab_template",
                        "compose_template": "apps/immich/docker-compose.yml.j2",
                        "volumes": ["/data/immich/upload", "/data/immich/postgres"],
                    }
                ],
                "services": {
                    "web": {
                        "port": 2283,
                        "proto": "http",
                        "description": "Immich web",
                        "proxy": True,
                        "tls": "dns",
                    }
                },
            },
        },
    }

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from infrastructure_spec import load_infrastructure_config


def _write_inventory_source(path: Path, spec_path: Path) -> None:
    path.write_text(
        f"plugin: homelab_infrastructure\ninfrastructure_file: {spec_path}\n",
        encoding="utf-8",
    )


def _load_config(spec_path: Path) -> dict:
    ansible_dir = spec_path.parent / "ansible"
    roles_dir = ansible_dir / "roles"
    available_roles = {
        role_dir.name
        for role_dir in roles_dir.iterdir()
        if (role_dir / "tasks" / "main.yml").is_file()
    }
    return load_infrastructure_config(
        spec_path,
        available_roles,
        ansible_dir / "roles" / "docker-app" / "templates",
    )


def test_vm_host_is_not_classified_as_lxc():
    repo_root = Path(__file__).resolve().parent.parent
    spec_path = repo_root / "infrastructure.yml"
    config = _load_config(spec_path)

    vm_hosts = {
        hostname
        for hostname, host in config["hosts"].items()
        if host.get("guest_type", "lxc") == "vm"
        and host.get("ip") != "dhcp"
        and host.get("group") != "proxmox_host"
        and "vmid" in host
    }

    lxc_hosts = {
        hostname
        for hostname, host in config["hosts"].items()
        if host.get("guest_type", "lxc") != "vm"
        and host.get("ip") != "dhcp"
        and host.get("group") != "proxmox_host"
        and "vmid" in host
    }

    assert "nixos" in vm_hosts
    assert "nixos" not in lxc_hosts


def test_inventory_source_stub_is_valid_yaml_reference():
    repo_root = Path(__file__).resolve().parent.parent
    tmp_dir = Path(tempfile.mkdtemp(prefix="homelab-inventory-test-"))
    try:
        inventory_source = tmp_dir / "inventory.yml"
        _write_inventory_source(inventory_source, repo_root / "infrastructure.yml")
        text = inventory_source.read_text(encoding="utf-8")
        assert "plugin: homelab_infrastructure" in text
        assert "infrastructure_file:" in text
    finally:
        shutil.rmtree(tmp_dir)

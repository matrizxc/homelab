#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"
GENERATED_DIR = REPO_ROOT / "generated"
PUBLIC_DOMAIN_PLACEHOLDER = "<public-domain-from-vault>"

if str(ANSIBLE_DIR) not in sys.path:
    sys.path.insert(0, str(ANSIBLE_DIR))

from infrastructure_helpers import (  # pyright: ignore[reportMissingImports]
    hostname_for_ip,
    host_dns_target_ip,
    normalized_host_roles,
    proxy_alias_records,
    service_urls as canonical_service_urls,
)
from docker_app_routes import (  # pyright: ignore[reportMissingImports]
    docker_app_route_entries,
    empty_docker_app_route_lock,
    load_docker_app_route_lock,
    resolve_hostname_template,
    route_primary_url,
)
from package_apps import load_package_metadata, load_package_values  # pyright: ignore[reportMissingImports]


def discover_available_roles(ansible_dir: Path) -> set[str]:
    roles_dir = ansible_dir / "roles"
    if not roles_dir.is_dir():
        return set()
    return {
        role_dir.name
        for role_dir in roles_dir.iterdir()
        if (role_dir / "tasks" / "main.yml").is_file()
    }


def load_config(spec_path: Path) -> dict:
    try:
        from infrastructure_spec import (  # pyright: ignore[reportMissingImports]
            load_infrastructure_config,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "yaml":
            raise
        return load_config_from_inventory()

    return load_infrastructure_config(
        spec_path,
        discover_available_roles(ANSIBLE_DIR),
        packages_dir=REPO_ROOT / "packages",
    )


def ansible_env() -> dict[str, str]:
    env = os.environ.copy()
    temp_root = Path(env.get("TMPDIR", REPO_ROOT / ".tmp")).resolve()
    ansible_local_temp = Path(
        env.get("ANSIBLE_LOCAL_TEMP", temp_root / "ansible-local")
    ).resolve()
    temp_root.mkdir(parents=True, exist_ok=True)
    ansible_local_temp.mkdir(parents=True, exist_ok=True)
    env["TMPDIR"] = str(temp_root)
    env["ANSIBLE_LOCAL_TEMP"] = str(ansible_local_temp)
    return env


def unwrap_ansible_value(value):
    if isinstance(value, dict):
        if set(value.keys()) == {"__ansible_unsafe"}:
            return value["__ansible_unsafe"]
        return {key: unwrap_ansible_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unwrap_ansible_value(item) for item in value]
    return value


def load_config_from_inventory() -> dict:
    result = subprocess.run(
        ["ansible-inventory", "-i", "inventory.yml", "--list"],
        cwd=ANSIBLE_DIR,
        env=ansible_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())

    inventory = json.loads(result.stdout)
    hostvars = inventory.get("_meta", {}).get("hostvars", {})
    for host_data in hostvars.values():
        infrastructure = host_data.get("infrastructure_config")
        if infrastructure is not None:
            return unwrap_ansible_value(infrastructure)
    raise RuntimeError("Unable to locate infrastructure_config in ansible-inventory output")


def build_host_inventory(config: dict) -> list[dict]:
    hosts = []
    for hostname in sorted(config["hosts"]):
        host = config["hosts"][hostname]
        guest_type = str(host.get("guest_type", "lxc")).strip().lower()
        ansible_common = bool(
            host.get(
                "ansible_common",
                guest_type == "lxc" and host.get("group") != "proxmox_host",
            )
        )
        hosts.append(
            {
                "hostname": hostname,
                "group": host["group"],
                "description": host["description"],
                "ip": host["ip"],
                "vmid": host.get("vmid"),
                "ansible_roles": normalized_host_roles(host),
                "ansible_common": ansible_common,
                "docker_apps": [app["name"] for app in host.get("packages", [])],
                "mounts": host.get("mounts", []),
                "services": [
                    {
                        "name": service_name,
                        "description": service["description"],
                        "proto": service["proto"],
                        "port": service["port"],
                    }
                    for service_name, service in sorted(host.get("services", {}).items())
                ],
            }
        )
    return hosts


def build_service_catalog(config: dict, route_lock: dict) -> list[dict]:
    catalog: list[dict] = []
    for hostname in sorted(config["hosts"]):
        host = config["hosts"][hostname]
        for service_name in sorted(host.get("services", {})):
            service = host["services"][service_name]
            catalog.append(
                {
                    "host": hostname,
                    "service": service_name,
                    "group": host["group"],
                    "description": service["description"],
                    "proto": service["proto"],
                    "port": service["port"],
                    "proxy": service.get("proxy", False),
                    "proxy_hostname": service.get("proxy_hostname", hostname),
                    "tls": service.get("tls"),
                    "urls": canonical_service_urls(
                        config,
                        hostname,
                        service,
                        PUBLIC_DOMAIN_PLACEHOLDER,
                    ),
                }
            )
    for route in docker_app_route_entries(route_lock):
        resolved_hostnames = [
            resolve_hostname_template(
                str(hostname_template),
                str(config["domain"]),
                PUBLIC_DOMAIN_PLACEHOLDER,
            )
            for hostname_template in route["hostnames"]
        ]
        route_tls_mode = None
        if route.get("tls"):
            route_tls_mode = (
                "dns"
                if any(
                    hostname.endswith(f".{PUBLIC_DOMAIN_PLACEHOLDER}")
                    for hostname in resolved_hostnames
                )
                else "internal"
            )
        catalog.append(
            {
                "host": route["host"],
                "service": route["app"],
                "group": config["hosts"][route["host"]]["group"],
                "description": f"Docker route for {route['app']}",
                "proto": "http",
                "port": route["published_port"],
                "proxy": True,
                "proxy_hostname": resolved_hostnames[0],
                "tls": route_tls_mode,
                "route_source": "package",
                "router": route["router"],
                "compose_service": route["compose_service"],
                "backend_port": route["service_port"],
                "urls": [
                    route_primary_url(
                        route,
                        str(config["domain"]),
                        PUBLIC_DOMAIN_PLACEHOLDER,
                    )
                ],
            }
        )
    return catalog


def build_dns_proxy_map(config: dict, route_lock: dict) -> list[dict]:
    records: list[dict] = []
    dns_host = hostname_for_ip(config, config["dns_server"]) or "unknown"
    for hostname in sorted(config["hosts"]):
        host = config["hosts"][hostname]
        ip = host["ip"]
        if ip == "dhcp":
            continue
        target_ip = host_dns_target_ip(
            config,
            hostname,
            host,
            route_lock,
            PUBLIC_DOMAIN_PLACEHOLDER,
        )

        records.append(
            {
                "record": f"{hostname}.{config['domain']}",
                "kind": "host",
                "source_host": hostname,
                "target_ip": target_ip,
                "via_proxy": target_ip == config["dns_server"],
            }
        )

    for alias_record in proxy_alias_records(
        config,
        PUBLIC_DOMAIN_PLACEHOLDER,
        route_lock,
    ):
        records.append(
            {
                "record": f"{alias_record['alias']}.{config['domain']}",
                "kind": "alias",
                "source_host": alias_record["host"],
                "service": alias_record["service"],
                "target_ip": alias_record["ip"],
                "via_proxy": alias_record["ip"] == config["dns_server"],
            }
        )

    records.append(
        {
            "record": f"*.{PUBLIC_DOMAIN_PLACEHOLDER}",
            "kind": "wildcard_public",
            "source_host": dns_host,
            "target_ip": config["dns_server"],
            "via_proxy": True,
        }
    )
    return records


def build_mount_storage_map(config: dict) -> list[dict]:
    grouped: dict[str, dict] = {}
    for hostname in sorted(config["hosts"]):
        host = config["hosts"][hostname]
        for mount in host.get("mounts", []):
            host_path = mount["host"]
            entry = grouped.setdefault(
                host_path,
                {
                    "host_path": host_path,
                    "consumers": [],
                },
            )
            entry["consumers"].append(
                {
                    "host": hostname,
                    "group": host["group"],
                    "lxc_path": mount["lxc"],
                }
            )

    return [grouped[path] for path in sorted(grouped)]


def build_package_catalog(config: dict, route_lock: dict) -> list[dict]:
    routes_by_package: dict[tuple[str, str], list[str]] = {}
    for route in docker_app_route_entries(route_lock):
        routes_by_package.setdefault((route["host"], route["app"]), []).append(
            route_primary_url(route, str(config["domain"]), PUBLIC_DOMAIN_PLACEHOLDER)
        )

    packages: list[dict] = []
    packages_dir = REPO_ROOT / "packages"
    for hostname in sorted(config["hosts"]):
        host = config["hosts"][hostname]
        for package_ref in host.get("packages", []):
            package_name = package_ref["name"]
            metadata = load_package_metadata(packages_dir, package_name)
            values = load_package_values(packages_dir, package_name)
            version_values = {
                key: value
                for key, value in values.items()
                if str(key).endswith("_version") or str(key).endswith("_tag")
            }
            sso = metadata.get("sso", {}) if isinstance(metadata.get("sso"), dict) else {}
            persistence = metadata.get("persistence", [])
            if not isinstance(persistence, list):
                persistence = []
            packages.append(
                {
                    "host": hostname,
                    "package": package_name,
                    "description": metadata.get("description", ""),
                    "runtime": metadata.get("runtime", ""),
                    "source": metadata.get("source", {}),
                    "sso_mode": sso.get("mode", "none"),
                    "sso_provider": sso.get("provider"),
                    "secrets": metadata.get("secrets", []),
                    "persistence": persistence,
                    "versions": version_values,
                    "urls": sorted(routes_by_package.get((hostname, package_name), [])),
                }
            )
    return packages


def render_service_catalog_markdown(service_catalog: list[dict]) -> str:
    lines = [
        "# Generated Service Catalog",
        "",
        "> Auto-generated from `infrastructure.yml`. Public-domain entries use a placeholder because the real value lives in vault.",
        "",
        "| Host | Service | Protocol | Port | Route | URLs |",
        "|---|---|---|---|---|---|",
    ]
    for entry in service_catalog:
        route_source = entry.get("route_source", "service")
        route = "package" if route_source == "package" else (
            "proxied" if entry["proxy"] else "direct"
        )
        urls = "<br>".join(entry["urls"]) if entry["urls"] else "-"
        lines.append(
            f"| {entry['host']} | {entry['service']} | {entry['proto']} | {entry['port']} | {route} | {urls} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_package_catalog_markdown(package_catalog: list[dict]) -> str:
    lines = [
        "# Generated Package Catalog",
        "",
        "> Auto-generated from `infrastructure.yml` and `packages/`. Public-domain entries use a placeholder because the real value lives in vault.",
        "",
        "| Host | Package | Version(s) | SSO | Persistence | Secrets | URLs |",
        "|---|---|---|---|---|---|---|",
    ]
    for entry in package_catalog:
        versions = ", ".join(
            f"{key}={value}" for key, value in sorted(entry["versions"].items())
        ) or "-"
        persistence = "<br>".join(
            str(item.get("path", ""))
            for item in entry["persistence"]
            if isinstance(item, dict)
        ) or "-"
        secrets = "<br>".join(str(secret) for secret in entry["secrets"]) or "-"
        urls = "<br>".join(entry["urls"]) or "-"
        sso = entry["sso_mode"]
        if entry.get("sso_provider"):
            sso = f"{sso} ({entry['sso_provider']})"
        lines.append(
            f"| {entry['host']} | {entry['package']} | {versions} | {sso} | {persistence} | {secrets} | {urls} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_operator_runbook(config: dict, route_lock: dict) -> str:
    service_count = sum(len(host.get("services", {})) for host in config["hosts"].values())
    homepage_bookmark_count = len(config.get("homepage", {}).get("bookmarks", []))
    docker_hosts = sorted(
        hostname
        for hostname, host in config["hosts"].items()
        if host.get("packages")
    )
    docker_route_count = len(docker_app_route_entries(route_lock))
    return "\n".join(
        [
            "# Generated Operator Runbook",
            "",
            "> Auto-generated from `infrastructure.yml`. Regenerate with `make docs`.",
            "",
            "## Current Scope",
            "",
            f"- Managed hosts: {len(config['hosts'])}",
            f"- Declared services: {service_count}",
            f"- Docker routes: {docker_route_count}",
            f"- Homepage bookmarks: {homepage_bookmark_count}",
            f"- Docker app hosts: {', '.join(docker_hosts) if docker_hosts else 'none'}",
            "",
            "## Validation Workflow",
            "",
            "```bash",
            "make validate",
            "```",
            "",
            "This runs the canonical infrastructure validator, generated-doc freshness checks, `tofu validate`, Ansible inventory rendering, and Ansible syntax checks.",
            "GitHub Actions enforces the same contract on push and pull request runs.",
            "",
            "## Deploy Workflow",
            "",
            "```bash",
            "cd terraform && tofu plan && tofu apply",
            "cd ../ansible && ansible-playbook -i inventory.yml site.yml",
            "```",
            "",
            "For targeted runs, use tags such as `samba`, `opencloud`, `immich`, `garage`, `infra`, or `docker-app`.",
            "",
            "## Rollback And Debug",
            "",
            "```bash",
            "cd ansible && ansible-inventory -i inventory.yml --graph",
            "cd ansible && ansible-playbook -i inventory.yml site.yml --tags technitium",
            "docker compose ps  # run inside /opt/<app-name> on the target host",
            "systemctl status <service>",
            "```",
            "",
            "## Generated Artifacts",
            "",
            "- `generated/service-catalog.json`",
            "- `generated/host-inventory.json`",
            "- `generated/dns-proxy-map.json`",
            "- `generated/mount-storage-map.json`",
            "- `generated/package-catalog.json`",
            "- `generated/service-catalog.md`",
            "- `generated/package-catalog.md`",
            "- `generated/operator-runbook.md`",
            "",
            "These files are derived from `infrastructure.yml` and should not be edited manually.",
            "",
        ]
    )


def rendered_files(config: dict) -> dict[Path, str]:
    has_docker_apps = any(bool(host.get("packages")) for host in config["hosts"].values())
    route_lock = load_docker_app_route_lock() if has_docker_apps else empty_docker_app_route_lock()
    service_catalog = build_service_catalog(config, route_lock)
    host_inventory = build_host_inventory(config)
    dns_proxy_map = build_dns_proxy_map(config, route_lock)
    mount_storage_map = build_mount_storage_map(config)
    package_catalog = build_package_catalog(config, route_lock)

    return {
        GENERATED_DIR / "service-catalog.json": json.dumps(
            service_catalog, indent=2, sort_keys=True
        )
        + "\n",
        GENERATED_DIR / "host-inventory.json": json.dumps(
            host_inventory, indent=2, sort_keys=True
        )
        + "\n",
        GENERATED_DIR / "dns-proxy-map.json": json.dumps(
            dns_proxy_map, indent=2, sort_keys=True
        )
        + "\n",
        GENERATED_DIR / "mount-storage-map.json": json.dumps(
            mount_storage_map, indent=2, sort_keys=True
        )
        + "\n",
        GENERATED_DIR / "package-catalog.json": json.dumps(
            package_catalog, indent=2, sort_keys=True
        )
        + "\n",
        GENERATED_DIR / "service-catalog.md": render_service_catalog_markdown(
            service_catalog
        ),
        GENERATED_DIR / "package-catalog.md": render_package_catalog_markdown(
            package_catalog
        ),
        GENERATED_DIR / "operator-runbook.md": render_operator_runbook(
            config,
            route_lock,
        ),
    }


def write_files(files: dict[Path, str]) -> None:
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def check_files(files: dict[Path, str]) -> int:
    stale = []
    for path, expected in files.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != expected:
            stale.append(path)

    if stale:
        for path in stale:
            print(f"STALE: {path.relative_to(REPO_ROOT)}")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate operator and agent docs from infrastructure.yml."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated docs are up to date without writing files.",
    )
    parser.add_argument(
        "spec",
        nargs="?",
        default=str(REPO_ROOT / "infrastructure.yml"),
        help="Path to infrastructure.yml.",
    )
    args = parser.parse_args()

    config = load_config(Path(args.spec).resolve())
    files = rendered_files(config)

    if args.check:
        return check_files(files)

    write_files(files)
    print(f"Wrote {len(files)} generated files to {GENERATED_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

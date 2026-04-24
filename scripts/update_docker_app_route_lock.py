#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping

import yaml
from jinja2 import Environment, FileSystemLoader

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"
SCRIPTS_DIR = REPO_ROOT / "scripts"
TEMPLATES_DIR = ANSIBLE_DIR / "roles" / "docker-app" / "templates"
GROUP_VARS_PATH = ANSIBLE_DIR / "group_vars" / "all" / "vars.yml"

if str(ANSIBLE_DIR) not in sys.path:
    sys.path.insert(0, str(ANSIBLE_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from docker_app_routes import (  # pyright: ignore[reportMissingImports]
    DEFAULT_GIT_COMPOSE_CANDIDATES,
    DEFAULT_LOCK_PATH,
    DOCKER_APP_ROUTE_LOCK_VERSION,
    DockerAppRouteError,
    app_lock_entry,
    build_lock_entry_from_compose,
    compose_data_from_text,
    default_discovery_service,
    dump_lock,
    fetch_text,
    resolve_hostname_template,
    route_primary_url,
    sha256_text,
)
from infrastructure_helpers import (  # pyright: ignore[reportMissingImports]
    homepage_bookmarks,
    host_config,
    host_dns_target_ip,
    host_mount_path,
    host_mount_paths,
    host_mounts,
    host_service,
    hostname_for_ip,
    normalized_host_roles,
    primary_service_url,
    proxy_alias_records,
    service_alias_records,
    service_hostname,
    service_hostnames,
    service_urls,
)
from package_apps import (  # pyright: ignore[reportMissingImports]
    PackageAppError,
    host_package_app_specs,
    load_package_values,
)
from render_homelab_docs import load_config  # pyright: ignore[reportMissingImports]


def _homepage_hostnames(config: Mapping[str, Any]) -> list[str]:
    hosts: list[str] = []
    for hostname, host in config["hosts"].items():
        has_role = "homepage" in normalized_host_roles(host)
        has_app = any(
            isinstance(app, Mapping) and app.get("name") == "homepage"
            for app in host.get("packages", [])
        )
        if has_role or has_app:
            hosts.append(str(hostname))
    return sorted(set(hosts))


def load_group_vars() -> dict[str, Any]:
    raw = yaml.safe_load(GROUP_VARS_PATH.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise DockerAppRouteError(f"{GROUP_VARS_PATH} must contain a YAML mapping")
    return raw


def _template_environment(template_dir: Path = TEMPLATES_DIR) -> Environment:
    environment = Environment(
        loader=FileSystemLoader(str(template_dir)),
        keep_trailing_newline=True,
    )
    environment.filters.update(
        {
            "homelab_homepage_bookmarks": homepage_bookmarks,
            "homelab_host": host_config,
            "homelab_host_mount_path": host_mount_path,
            "homelab_host_mount_paths": host_mount_paths,
            "homelab_host_mounts": host_mounts,
            "homelab_host_service": host_service,
            "homelab_hostname_for_ip": hostname_for_ip,
            "homelab_host_dns_target_ip": host_dns_target_ip,
            "homelab_app_lock_entry": app_lock_entry,
            "homelab_proxy_alias_records": proxy_alias_records,
            "homelab_resolve_route_hostname": resolve_hostname_template,
            "homelab_route_primary_url": route_primary_url,
            "homelab_service_alias_records": service_alias_records,
            "homelab_service_hostname": service_hostname,
            "homelab_service_hostnames": service_hostnames,
            "homelab_service_url": primary_service_url,
            "homelab_service_urls": service_urls,
            "quote": shlex.quote,
        }
    )
    return environment


def render_homelab_template_compose(
    hostname: str,
    app_spec: Mapping[str, Any],
    config: Mapping[str, Any],
    group_vars: Mapping[str, Any],
) -> str:
    template_path = app_spec.get("compose_template_src")
    if template_path:
        resolved_template = Path(str(template_path))
        environment = _template_environment(resolved_template.parent)
        template = environment.get_template(resolved_template.name)
    else:
        environment = _template_environment()
        template = environment.get_template(str(app_spec["compose_template"]))
    package_values = {}
    if app_spec.get("package_dir"):
        package_values = load_package_values(Path(str(app_spec["package_dir"])).parent, str(app_spec["name"]))
    template_context = {
        **group_vars,
        **package_values,
        "docker_app_route_lock": {
            "version": DOCKER_APP_ROUTE_LOCK_VERSION,
            "apps": [],
        },
        "infrastructure_config": config,
        "inventory_hostname": hostname,
        "public_domain": "example.com",
    }
    return template.render(template_context)


def resolve_git_compose_path(
    repo_root: Path,
    app_spec: Mapping[str, Any],
    *,
    context: str,
) -> str:
    explicit_compose_path = app_spec.get("compose_path")
    if explicit_compose_path:
        candidate = repo_root / str(explicit_compose_path)
        if not candidate.is_file():
            raise DockerAppRouteError(
                f"{context} compose_path '{explicit_compose_path}' does not exist in the checked-out repository"
            )
        return str(explicit_compose_path)

    discovered = [
        candidate
        for candidate in DEFAULT_GIT_COMPOSE_CANDIDATES
        if (repo_root / candidate).is_file()
    ]
    if not discovered:
        raise DockerAppRouteError(
            f"{context} could not autodetect a compose file; "
            f"expected one of {', '.join(DEFAULT_GIT_COMPOSE_CANDIDATES)}"
        )
    if len(discovered) > 1:
        raise DockerAppRouteError(
            f"{context} found multiple compose candidates ({', '.join(discovered)}); "
            "set compose_path explicitly"
        )
    return discovered[0]


def _run_git(args: list[str], *, cwd: Path | None = None) -> None:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        error_text = result.stderr.strip() or result.stdout.strip()
        raise DockerAppRouteError(error_text or f"git {' '.join(args)} failed")


def build_lock_entry(
    hostname: str,
    app_spec: Mapping[str, Any],
    config: Mapping[str, Any],
    group_vars: Mapping[str, Any],
) -> dict[str, Any]:
    source = str(app_spec["source"])
    context = f"{hostname}/{app_spec['name']}"

    if source == "homelab_template":
        compose_text = render_homelab_template_compose(hostname, app_spec, config, group_vars)
        compose_data = compose_data_from_text(
            compose_text,
            f"{context}:{app_spec['compose_template']}",
        )
        return build_lock_entry_from_compose(
            hostname,
            app_spec,
            compose_data,
            f"{context}:{app_spec['compose_template']}",
        )

    if source == "compose_url":
        compose_text = fetch_text(str(app_spec["compose_url"]))
        actual_sha256 = sha256_text(compose_text)
        if actual_sha256 != str(app_spec["sha256"]):
            raise DockerAppRouteError(
                f"{context} sha256 mismatch for {app_spec['compose_url']}: "
                f"expected {app_spec['sha256']}, got {actual_sha256}"
            )
        compose_data = compose_data_from_text(
            compose_text,
            f"{context}:{app_spec['compose_url']}",
        )
        return build_lock_entry_from_compose(
            hostname,
            app_spec,
            compose_data,
            f"{context}:{app_spec['compose_url']}",
        )

    if source == "git":
        with tempfile.TemporaryDirectory(prefix=f"{hostname}-{app_spec['name']}-") as temp_dir:
            checkout_dir = Path(temp_dir) / "src"
            _run_git(["clone", str(app_spec["repo_url"]), str(checkout_dir)])
            _run_git(["checkout", str(app_spec["ref"])], cwd=checkout_dir)
            compose_path = resolve_git_compose_path(checkout_dir, app_spec, context=context)
            compose_file = checkout_dir / compose_path
            compose_data = compose_data_from_text(
                compose_file.read_text(encoding="utf-8"),
                f"{context}:{compose_path}",
            )
            return build_lock_entry_from_compose(
                hostname,
                app_spec,
                compose_data,
                f"{context}:{compose_path}",
                compose_path=compose_path,
            )

    raise DockerAppRouteError(f"{context} uses unsupported source '{source}'")


def generate_lock_data(config: Mapping[str, Any]) -> dict[str, Any]:
    group_vars = load_group_vars()
    entries: list[dict[str, Any]] = []
    for hostname, host in sorted(config["hosts"].items()):
        package_app_specs = host_package_app_specs(
            REPO_ROOT / "packages",
            host,
            context=f"infrastructure.yml.hosts.{hostname}",
        )
        for app_spec in package_app_specs:
            entries.append(build_lock_entry(hostname, app_spec, config, group_vars))
    return json.loads(dump_lock(entries))


def validate_lock_data(config: Mapping[str, Any], lock_data: Mapping[str, Any]) -> None:
    docker_hosts = [
        hostname
        for hostname, host in config["hosts"].items()
        if host.get("packages")
    ]
    if docker_hosts:
        homepage_hosts = _homepage_hostnames(config)
        if len(homepage_hosts) != 1:
            raise DockerAppRouteError(
                "Docker discovery requires exactly one Homepage host; "
                f"found {len(homepage_hosts)} ({', '.join(homepage_hosts) or 'none'})"
            )

    for hostname, host in config["hosts"].items():
        package_app_specs = host_package_app_specs(
            REPO_ROOT / "packages",
            host,
            context=f"infrastructure.yml.hosts.{hostname}",
        )
        for app_spec in package_app_specs:
            context = f"{hostname}/{app_spec['name']}"
            lock_entry = app_lock_entry(lock_data, hostname, str(app_spec["name"]))
            if lock_entry is None:
                raise DockerAppRouteError(
                    f"generated/docker-app-route-lock.json is missing {context}"
                )

            compose_services = lock_entry.get("compose_services", [])
            if not isinstance(compose_services, list):
                raise DockerAppRouteError(
                    f"generated/docker-app-route-lock.json {context}.compose_services must be a list"
                )

            if app_spec["source"] == "git" and not lock_entry.get("compose_path"):
                raise DockerAppRouteError(
                    f"generated/docker-app-route-lock.json {context} is missing resolved compose_path"
                )

            discovery_service = app_spec.get("discovery_service")
            if discovery_service is not None:
                if str(discovery_service) not in compose_services:
                    raise DockerAppRouteError(
                        f"{context}.discovery_service '{discovery_service}' is not a compose service"
                    )
            else:
                default_service = default_discovery_service(lock_entry)
                if lock_entry.get("routes") and default_service is None:
                    raise DockerAppRouteError(
                        f"{context} must declare discovery_service because it exposes multiple routed services"
                    )


def write_lock(lock_data: Mapping[str, Any], lock_path: Path) -> None:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(
        json.dumps(lock_data, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def check_lock(lock_data: Mapping[str, Any], lock_path: Path) -> int:
    current_text = lock_path.read_text(encoding="utf-8") if lock_path.exists() else None
    expected_text = json.dumps(lock_data, indent=2, sort_keys=True) + "\n"
    if current_text != expected_text:
        print(f"STALE: {lock_path.relative_to(REPO_ROOT)}")
        return 1
    print(f"OK: {lock_path.relative_to(REPO_ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate generated/docker-app-route-lock.json from infrastructure.yml."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated/docker-app-route-lock.json is up to date without writing it.",
    )
    parser.add_argument(
        "spec",
        nargs="?",
        default=str(REPO_ROOT / "infrastructure.yml"),
        help="Path to infrastructure.yml.",
    )
    args = parser.parse_args()

    lock_path = DEFAULT_LOCK_PATH

    try:
        config = load_config(Path(args.spec).resolve())
        lock_data = generate_lock_data(config)
        validate_lock_data(config, lock_data)
    except (DockerAppRouteError, PackageAppError) as exc:
        print(f"ERROR: {exc}")
        return 1

    if args.check:
        return check_lock(lock_data, lock_path)

    write_lock(lock_data, lock_path)
    print(f"Wrote {lock_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

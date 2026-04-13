#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"

SCRIPTS_DIR = REPO_ROOT / "scripts"

if str(ANSIBLE_DIR) not in sys.path:
    sys.path.insert(0, str(ANSIBLE_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from docker_app_routes import (  # pyright: ignore[reportMissingImports]
    DockerAppRouteError,
    app_lock_entry,
    docker_app_route_entries,
    load_docker_app_route_lock,
    lock_entry_identity,
)
from render_homelab_docs import load_config  # pyright: ignore[reportMissingImports]
def validate_lock(config: dict, lock_data: dict) -> None:
    expected_apps: dict[tuple[str, str], dict] = {}
    for hostname, host in config["hosts"].items():
        for app_spec in host.get("docker_app", []):
            key = (hostname, app_spec["name"])
            expected_apps[key] = app_spec
            entry = app_lock_entry(lock_data, hostname, app_spec["name"])
            if entry is None:
                raise DockerAppRouteError(
                    f"generated/docker-app-route-lock.json is missing {hostname}/{app_spec['name']}"
                )
            expected_identity = lock_entry_identity(hostname, app_spec)
            for identity_key, identity_value in expected_identity.items():
                if entry.get(identity_key) != identity_value:
                    raise DockerAppRouteError(
                        f"generated/docker-app-route-lock.json {hostname}/{app_spec['name']} "
                        f"has stale {identity_key}: expected {identity_value!r}, got {entry.get(identity_key)!r}"
                    )
            routes = entry.get("routes")
            if not isinstance(routes, list):
                raise DockerAppRouteError(
                    f"generated/docker-app-route-lock.json {hostname}/{app_spec['name']}.routes must be a list"
                )

    for entry in lock_data.get("apps", []):
        key = (entry.get("host"), entry.get("app"))
        if key not in expected_apps:
            raise DockerAppRouteError(
                f"generated/docker-app-route-lock.json contains stale app "
                f"{entry.get('host')}/{entry.get('app')}"
            )

    for route in docker_app_route_entries(lock_data):
        if not isinstance(route["published_port"], int) or route["published_port"] <= 0:
            raise DockerAppRouteError(
                f"route {route['host']}/{route['app']}:{route['router']} must declare a positive published_port"
            )
        if not isinstance(route["service_port"], int) or route["service_port"] <= 0:
            raise DockerAppRouteError(
                f"route {route['host']}/{route['app']}:{route['router']} must declare a positive service_port"
            )
        if not route["entrypoints"]:
            raise DockerAppRouteError(
                f"route {route['host']}/{route['app']}:{route['router']} must declare entrypoints"
            )
        if not route["hostnames"]:
            raise DockerAppRouteError(
                f"route {route['host']}/{route['app']}:{route['router']} must declare at least one hostname"
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate generated/docker-app-route-lock.json against infrastructure.yml."
    )
    parser.add_argument(
        "spec",
        nargs="?",
        default=str(REPO_ROOT / "infrastructure.yml"),
        help="Path to infrastructure.yml.",
    )
    args = parser.parse_args()

    try:
        config = load_config(Path(args.spec).resolve())
        lock_data = load_docker_app_route_lock()
        validate_lock(config, lock_data)
    except DockerAppRouteError as exc:
        print(f"ERROR: {exc}")
        return 1

    print("OK: generated/docker-app-route-lock.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

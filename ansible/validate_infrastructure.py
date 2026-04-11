#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def discover_available_roles(ansible_dir: Path) -> set[str]:
    roles_dir = ansible_dir / "roles"
    if not roles_dir.is_dir():
        return set()
    return {
        role_dir.name
        for role_dir in roles_dir.iterdir()
        if (role_dir / "tasks" / "main.yml").is_file()
    }


def validate_via_ansible_inventory(spec_path: Path, ansible_dir: Path) -> int:
    env = os.environ.copy()
    temp_root = Path(env.get("TMPDIR", ansible_dir.parent / ".tmp")).resolve()
    ansible_local_temp = Path(
        env.get("ANSIBLE_LOCAL_TEMP", temp_root / "ansible-local")
    ).resolve()
    temp_root.mkdir(parents=True, exist_ok=True)
    ansible_local_temp.mkdir(parents=True, exist_ok=True)
    env["TMPDIR"] = str(temp_root)
    env["ANSIBLE_LOCAL_TEMP"] = str(ansible_local_temp)

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".yml",
        dir=ansible_dir,
        delete=False,
    ) as temp_inventory:
        temp_inventory.write(
            "plugin: homelab_infrastructure\n"
            f"infrastructure_file: {spec_path}\n"
        )
        inventory_source = temp_inventory.name

    try:
        result = subprocess.run(
            ["ansible-inventory", "-i", inventory_source, "--graph"],
            cwd=ansible_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        Path(inventory_source).unlink(missing_ok=True)

    if result.returncode != 0:
        error_text = result.stderr.strip() or result.stdout.strip()
        print(f"ERROR: {error_text}")
        return result.returncode

    print(f"OK: {spec_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate the declarative homelab infrastructure spec."
    )
    parser.add_argument(
        "spec",
        nargs="?",
        default="infrastructure.yml",
        help="Path to infrastructure.yml. Relative paths are resolved from the cwd first, then the repo root.",
    )
    args = parser.parse_args()

    ansible_dir = Path(__file__).resolve().parent
    raw_spec_path = Path(args.spec)
    if raw_spec_path.is_absolute():
        spec_path = raw_spec_path
    else:
        candidates = [
            (Path.cwd() / raw_spec_path).resolve(),
            (ansible_dir / raw_spec_path).resolve(),
            (ansible_dir.parent / raw_spec_path).resolve(),
        ]
        spec_path = next((candidate for candidate in candidates if candidate.exists()), candidates[-1])

    try:
        from infrastructure_spec import (  # pyright: ignore[reportMissingImports]
            InfrastructureValidationError,
            load_infrastructure_config,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "yaml":
            raise
        return validate_via_ansible_inventory(spec_path, ansible_dir)

    try:
        load_infrastructure_config(
            spec_path,
            discover_available_roles(ansible_dir),
            ansible_dir / "roles" / "docker-app" / "templates",
        )
    except InfrastructureValidationError as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f"OK: {spec_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = REPO_ROOT / "nixos" / "modules" / "services" / "openchamber-version.txt"
PACKAGE_NAME = "@openchamber/web"
REGISTRY_URL = "https://registry.npmjs.org/%40openchamber%2Fweb"
SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def parse_semver(version: str) -> tuple[int, int, int]:
    match = SEMVER_RE.fullmatch(version)
    if match is None:
        raise ValueError(f"Invalid stable semver: {version}")
    return tuple(int(part) for part in match.groups())


def normalize_version(version: str) -> str:
    match = SEMVER_RE.fullmatch(version.strip())
    if match is None:
        raise ValueError(
            "Version must be 'latest', 'previous', or a stable semver like 1.10.4"
        )
    return ".".join(match.groups())


def fetch_package_metadata(url: str = REGISTRY_URL) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "homelab-openchamber-updater/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def stable_versions(package_metadata: dict[str, Any]) -> list[str]:
    versions = package_metadata.get("versions")
    if not isinstance(versions, dict):
        raise ValueError("NPM metadata is missing a versions map")

    stable: set[str] = set()
    for raw_version in versions:
        if SEMVER_RE.fullmatch(str(raw_version).strip()):
            stable.add(normalize_version(str(raw_version)))

    if not stable:
        raise ValueError(f"No stable {PACKAGE_NAME} releases found")

    return sorted(stable, key=parse_semver)


def latest_stable_version(package_metadata: dict[str, Any]) -> str:
    stable = stable_versions(package_metadata)
    dist_tags = package_metadata.get("dist-tags")
    if not isinstance(dist_tags, dict):
        return stable[-1]

    latest = dist_tags.get("latest")
    if isinstance(latest, str) and SEMVER_RE.fullmatch(latest.strip()):
        normalized_latest = normalize_version(latest)
        if normalized_latest in stable:
            return normalized_latest

    return stable[-1]


def select_target_version(package_metadata: dict[str, Any], selector: str) -> str:
    normalized_selector = selector.strip().lower()
    stable = stable_versions(package_metadata)
    latest = latest_stable_version(package_metadata)

    if normalized_selector == "latest":
        return latest

    if normalized_selector == "previous":
        latest_index = stable.index(latest)
        if latest_index == 0:
            raise ValueError(f"{PACKAGE_NAME} has no previous stable release to pin")
        return stable[latest_index - 1]

    requested = normalize_version(selector)
    if requested not in stable:
        raise ValueError(f"{PACKAGE_NAME} version {requested} is not published")
    return requested


def read_current_version(version_file: Path = VERSION_FILE) -> str:
    text = version_file.read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped
    return text.strip()


def write_version_file(version: str, version_file: Path = VERSION_FILE) -> None:
    existing = version_file.read_text(encoding="utf-8") if version_file.exists() else ""
    comment_lines = []
    for line in existing.splitlines():
        if line.strip().startswith("#"):
            comment_lines.append(line)
        else:
            break
    output = ""
    if comment_lines:
        output += "\n".join(comment_lines) + "\n"
    output += f"{version}\n"
    version_file.write_text(output, encoding="utf-8")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Update the pinned OpenChamber npm release version."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default="previous",
        help="'previous' (default), 'latest', or a stable semver like 1.10.4",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    package_metadata = fetch_package_metadata()
    target_version = select_target_version(package_metadata, args.target)
    previous_version = read_current_version()

    write_version_file(target_version)

    print("Updated OpenChamber release pin")
    print(f"  previous: {previous_version}")
    print(f"  current:  {target_version}")
    print()
    print("Next steps:")
    print("  1) cd nixos")
    print("  2) sudo nixos-rebuild switch --flake .#nixos")
    print("  3) systemctl status openchamber")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

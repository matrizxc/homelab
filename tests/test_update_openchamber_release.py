from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from update_openchamber_release import (  # pyright: ignore[reportMissingImports]
    latest_stable_version,
    normalize_version,
    select_target_version,
    stable_versions,
    write_version_file,
)


def test_stable_versions_ignore_prereleases_and_sort_semver():
    metadata = {
        "versions": {
            "1.10.0": {},
            "1.10.2-beta.1": {},
            "1.9.9": {},
            "v1.10.1": {},
        }
    }

    assert stable_versions(metadata) == ["1.9.9", "1.10.0", "1.10.1"]


def test_latest_stable_version_prefers_dist_tag_when_valid():
    metadata = {
        "versions": {
            "1.10.2": {},
            "1.10.3": {},
            "1.10.4": {},
        },
        "dist-tags": {"latest": "1.10.4"},
    }

    assert latest_stable_version(metadata) == "1.10.4"


def test_select_target_version_uses_previous_stable_by_default():
    metadata = {
        "versions": {
            "1.10.2": {},
            "1.10.3": {},
            "1.10.4": {},
        },
        "dist-tags": {"latest": "1.10.4"},
    }

    assert select_target_version(metadata, "previous") == "1.10.3"


def test_select_target_version_accepts_latest_and_explicit_semver():
    metadata = {
        "versions": {
            "1.10.2": {},
            "1.10.3": {},
            "1.10.4": {},
        },
        "dist-tags": {"latest": "1.10.4"},
    }

    assert select_target_version(metadata, "latest") == "1.10.4"
    assert select_target_version(metadata, "v1.10.2") == "1.10.2"


def test_select_target_version_rejects_previous_when_only_one_release():
    metadata = {
        "versions": {
            "1.10.4": {},
        },
        "dist-tags": {"latest": "1.10.4"},
    }

    with pytest.raises(ValueError, match="no previous stable release"):
        select_target_version(metadata, "previous")


def test_normalize_version_rejects_non_stable_semver():
    with pytest.raises(ValueError, match="stable semver"):
        normalize_version("1.10.4-beta.1")


def test_write_version_file_replaces_existing_value(tmp_path):
    version_file = tmp_path / "openchamber-version.txt"
    version_file.write_text("1.10.2\n", encoding="utf-8")

    write_version_file("1.10.3", version_file)

    assert version_file.read_text(encoding="utf-8") == "1.10.3\n"

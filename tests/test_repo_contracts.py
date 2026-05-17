from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
PACKAGES_DIR = REPO_ROOT / "packages"
VAULT_PATHS_FILE = REPO_ROOT / "ansible" / "group_vars" / "all" / "vault_paths.yml"

FLOATING_TAG_RE = re.compile(r":\s*\"?(latest(?:-[^\"\s]+)?|stable)\"?$")


def _load_script_module(module_name: str) -> ModuleType:
    module_path = SCRIPTS_DIR / f"{module_name}.py"
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load script module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_module_from_path(module_name: str, module_path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _normalize_vault_path(path: str) -> str:
    normalized = str(path).strip()
    if normalized.startswith("homelab/"):
        normalized = normalized[len("homelab/") :]
    if normalized.startswith("data/"):
        normalized = normalized[len("data/") :]
    return normalized


def test_vault_secret_map_matches_canonical_vault_paths() -> None:
    vault_secret_map = _load_script_module("vault_secret_map")
    check_vault_secrets = _load_script_module("check_vault_secrets")
    migrate_secrets_to_vault = _load_script_module("migrate_secrets_to_vault")

    raw = yaml.safe_load(VAULT_PATHS_FILE.read_text(encoding="utf-8")) or {}
    raw_paths = raw.get("vault_secret_paths", {})
    expected = {
        f"vault_{key}": _normalize_vault_path(path) for key, path in raw_paths.items()
    }

    loaded = vault_secret_map.load_fallback_secret_map(VAULT_PATHS_FILE)
    assert loaded == expected
    assert check_vault_secrets.SECRET_MAP == expected
    assert migrate_secrets_to_vault.SECRET_MAP == expected


def test_renovate_package_file_match_covers_current_values_tree() -> None:
    renovate = json.loads((REPO_ROOT / "renovate.json").read_text(encoding="utf-8"))
    managers = renovate.get("customManagers", [])
    package_manager = next(
        manager
        for manager in managers
        if any(
            "packages/(apps|platform)" in pattern
            for pattern in manager.get("fileMatch", [])
        )
    )
    patterns = [re.compile(pattern) for pattern in package_manager.get("fileMatch", [])]

    values_files = sorted(PACKAGES_DIR.glob("apps/*/values.yml")) + sorted(
        PACKAGES_DIR.glob("platform/*/values.yml")
    )
    assert values_files

    unmatched = []
    for file_path in values_files:
        relative_path = file_path.relative_to(REPO_ROOT).as_posix()
        if not any(pattern.fullmatch(relative_path) for pattern in patterns):
            unmatched.append(relative_path)

    assert not unmatched


def test_floating_values_tags_are_explicitly_justified() -> None:
    violations: list[str] = []
    for values_file in sorted(PACKAGES_DIR.glob("*/*/values.yml")):
        lines = values_file.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if not FLOATING_TAG_RE.search(stripped):
                continue

            comment_window = " ".join(
                comment.strip()
                for comment in lines[max(0, idx - 2) : idx]
                if comment.strip().startswith("#")
            )
            if "Intentional exception" in comment_window:
                continue

            relative_path = values_file.relative_to(REPO_ROOT).as_posix()
            violations.append(f"{relative_path}:{idx + 1}:{stripped}")

    assert not violations, (
        "Floating image tags must include an 'Intentional exception' comment:\n"
        + "\n".join(violations)
    )


def test_homelab_vault_lookup_normalizes_fallback_string_subclasses(
    monkeypatch,
) -> None:
    ansible_module = ModuleType("ansible")
    ansible_plugins_module = ModuleType("ansible.plugins")
    ansible_lookup_module = ModuleType("ansible.plugins.lookup")

    class LookupBase:
        pass

    setattr(ansible_lookup_module, "LookupBase", LookupBase)
    monkeypatch.setitem(sys.modules, "ansible", ansible_module)
    monkeypatch.setitem(sys.modules, "ansible.plugins", ansible_plugins_module)
    monkeypatch.setitem(sys.modules, "ansible.plugins.lookup", ansible_lookup_module)

    plugin = _load_module_from_path(
        "homelab_vault_lookup",
        REPO_ROOT / "ansible" / "plugins" / "lookup" / "homelab_vault.py",
    )

    class WrappedSecret(str):
        pass

    monkeypatch.setattr(
        plugin.LookupModule, "_fetch_secret_payload", lambda *args, **kwargs: None
    )

    result = plugin.LookupModule().run(
        ["data/apps/gitea/db_password"],
        token="test-token",
        url="http://vault.invalid",
        fallback=WrappedSecret("fallback-secret"),
    )

    assert result == ["fallback-secret"]
    assert type(result[0]) is str

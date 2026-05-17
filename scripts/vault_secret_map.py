from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
VAULT_PATHS_FILE = REPO_ROOT / "ansible" / "group_vars" / "all" / "vault_paths.yml"


def _normalize_vault_data_path(path: str, context: str) -> str:
    normalized = str(path).strip()
    if not normalized:
        raise RuntimeError(f"{context} must be a non-empty string")

    if normalized.startswith("homelab/"):
        normalized = normalized[len("homelab/") :]
    if normalized.startswith("data/"):
        normalized = normalized[len("data/") :]

    if not normalized:
        raise RuntimeError(f"{context} must resolve to a non-empty Vault path")
    return normalized


def load_fallback_secret_map(vault_paths_file: Path | None = None) -> dict[str, str]:
    mapping_path = (vault_paths_file or VAULT_PATHS_FILE).resolve()
    try:
        loaded = yaml.safe_load(mapping_path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Vault path mapping file not found: {mapping_path}"
        ) from exc
    except yaml.YAMLError as exc:
        raise RuntimeError(
            f"Vault path mapping file is not valid YAML: {mapping_path}"
        ) from exc

    if not isinstance(loaded, dict):
        raise RuntimeError(f"{mapping_path} must be a YAML mapping")

    raw_paths = loaded.get("vault_secret_paths")
    if not isinstance(raw_paths, dict):
        raise RuntimeError(
            f"{mapping_path} must contain a mapping under key 'vault_secret_paths'"
        )

    fallback_secret_map: dict[str, str] = {}
    for var_name, raw_path in raw_paths.items():
        if not isinstance(var_name, str) or not var_name.strip():
            raise RuntimeError(
                f"Invalid vault secret path key in {mapping_path}: {var_name!r}"
            )
        fallback_var_name = f"vault_{var_name.strip()}"
        if fallback_var_name in fallback_secret_map:
            raise RuntimeError(
                f"Duplicate fallback secret key generated: {fallback_var_name}"
            )
        fallback_secret_map[fallback_var_name] = _normalize_vault_data_path(
            str(raw_path),
            f"{mapping_path}: vault_secret_paths.{var_name}",
        )

    return fallback_secret_map

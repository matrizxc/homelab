from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import yaml


class PackageAppError(ValueError):
    """Raised when a package-backed Docker Compose declaration is invalid."""


def load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise PackageAppError(f"{path} does not exist") from exc
    except yaml.YAMLError as exc:
        raise PackageAppError(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise PackageAppError(f"{path} must contain a YAML mapping")
    return raw


def normalize_package_ref(raw_ref: Any, context: str) -> dict[str, Any]:
    if isinstance(raw_ref, str):
        name = raw_ref.strip()
        if not name:
            raise PackageAppError(f"{context} must be a non-empty package name")
        return {"name": name}
    if not isinstance(raw_ref, dict):
        raise PackageAppError(f"{context} must be a package name or mapping")
    name = str(raw_ref.get("name", "")).strip()
    if not name:
        raise PackageAppError(f"{context}.name must be a non-empty string")
    normalized = dict(raw_ref)
    normalized["name"] = name
    return normalized


def package_dir(packages_dir: str | Path, package_name: str) -> Path:
    root = Path(packages_dir).resolve()
    # Search platform/ first, then apps/ — categories are mutually exclusive.
    for subdir in ("platform", "apps"):
        candidate = root / subdir / package_name
        if candidate.is_dir():
            return candidate
    # Fallback: return the legacy flat path for a clear error message
    return root / package_name


def load_package_metadata(packages_dir: str | Path, package_name: str) -> dict[str, Any]:
    return load_yaml_mapping(package_dir(packages_dir, package_name) / "package.yml")


def load_package_values(packages_dir: str | Path, package_name: str) -> dict[str, Any]:
    values_path = package_dir(packages_dir, package_name) / "values.yml"
    if not values_path.exists():
        return {}
    return load_yaml_mapping(values_path)


def package_app_spec(
    packages_dir: str | Path,
    package_ref: Mapping[str, Any],
) -> dict[str, Any]:
    package_name = str(package_ref["name"])
    package_root = package_dir(packages_dir, package_name)
    metadata = load_package_metadata(packages_dir, package_name)

    declared_name = str(metadata.get("name", "")).strip()
    if declared_name and declared_name != package_name:
        raise PackageAppError(
            f"{package_root / 'package.yml'} declares name '{declared_name}', expected '{package_name}'"
        )

    source = metadata.get("source")
    if not isinstance(source, Mapping):
        raise PackageAppError(f"{package_root / 'package.yml'}.source must be a mapping")
    source_type = str(source.get("type", "")).strip()
    if not source_type:
        raise PackageAppError(f"{package_root / 'package.yml'}.source.type is required")

    app_spec: dict[str, Any] = {
        "name": package_name,
        "source": source_type,
        "package_dir": str(package_root),
    }

    for key in ("repo_url", "ref", "compose_path", "compose_url", "sha256"):
        if key in source:
            app_spec[key] = source[key]

    if source_type == "homelab_template":
        compose_template = str(metadata.get("compose_template", "compose.yml.j2")).strip()
        if not compose_template:
            raise PackageAppError(
                f"{package_root / 'package.yml'}.compose_template must be a non-empty string"
            )
        # Derive the subdir (platform or apps) from the resolved package_root path.
        # package_root looks like .../packages/apps/gitea, so parent.name is "apps".
        subdir = (
            package_root.parent.name
            if package_root.parent.name in ("platform", "apps")
            else ""
        )
        app_spec["compose_template"] = (
            f"packages/{subdir}/{package_name}/{compose_template}"
            if subdir
            else f"packages/{package_name}/{compose_template}"
        )
        app_spec["compose_template_src"] = str((package_root / compose_template).resolve())

    pre_deploy_tasks = package_root / "pre-deploy.yml"
    if pre_deploy_tasks.is_file():
        app_spec["pre_deploy_tasks"] = str(pre_deploy_tasks.resolve())

    post_deploy_tasks = package_root / "post-deploy.yml"
    if post_deploy_tasks.is_file():
        app_spec["post_deploy_tasks"] = str(post_deploy_tasks.resolve())

    for key in (
        "discovery_service",
        "homepage",
        "networks",
        "secrets",
        "sso",
        "volumes",
        "compose_flags",
    ):
        if key in metadata:
            app_spec[key] = metadata[key]

    env = {}
    if isinstance(metadata.get("env"), Mapping):
        env.update(metadata["env"])
    if isinstance(package_ref.get("env"), Mapping):
        env.update(package_ref["env"])
    if env:
        app_spec["env"] = env

    if "volumes" in package_ref:
        app_spec["volumes"] = package_ref["volumes"]
    if "compose_flags" in package_ref:
        app_spec["compose_flags"] = package_ref["compose_flags"]
    if "discovery_service" in package_ref:
        app_spec["discovery_service"] = package_ref["discovery_service"]

    return app_spec


def host_package_app_specs(
    packages_dir: str | Path,
    host: Mapping[str, Any],
    *,
    context: str,
) -> list[dict[str, Any]]:
    raw_packages = host.get("packages", [])
    if not raw_packages:
        return []
    if not isinstance(raw_packages, list):
        raise PackageAppError(f"{context}.packages must be a list")
    app_specs = []
    for index, raw_ref in enumerate(raw_packages):
        package_ref = normalize_package_ref(raw_ref, f"{context}.packages[{index}]")
        app_specs.append(package_app_spec(packages_dir, package_ref))
    return app_specs


def package_hosts(config: Mapping[str, Any], package_name: str) -> list[str]:
    hosts: list[str] = []
    for hostname, host in config.get("hosts", {}).items():
        if not isinstance(host, Mapping):
            continue
        for raw_ref in host.get("packages", []):
            try:
                package_ref = normalize_package_ref(
                    raw_ref, f"infrastructure.hosts.{hostname}.packages[]"
                )
            except PackageAppError:
                continue
            if package_ref["name"] == package_name:
                hosts.append(str(hostname))
    return sorted(hosts)


def _resolve_template_value(value: Any, config: Mapping[str, Any], public_domain: str) -> Any:
    if isinstance(value, str):
        return (
            value.replace("${PUBLIC_DOMAIN}", public_domain)
            .replace("${INTERNAL_DOMAIN}", str(config.get("domain", "")))
        )
    if isinstance(value, list):
        return [_resolve_template_value(item, config, public_domain) for item in value]
    if isinstance(value, dict):
        return {
            str(key): _resolve_template_value(item, config, public_domain)
            for key, item in value.items()
        }
    return value


def pocket_id_oidc_clients(
    packages_dir: str | Path,
    config: Mapping[str, Any],
    public_domain: str,
) -> list[dict[str, Any]]:
    clients: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for hostname in sorted(config.get("hosts", {})):
        host = config["hosts"][hostname]
        if not isinstance(host, Mapping):
            continue
        for app_spec in host_package_app_specs(
            packages_dir,
            host,
            context=f"infrastructure.hosts.{hostname}",
        ):
            sso = app_spec.get("sso")
            if not isinstance(sso, Mapping):
                continue
            if sso.get("provider") != "pocket-id":
                continue
            client = sso.get("client")
            if not isinstance(client, Mapping):
                continue

            client_id = str(client["id"])
            if client_id in seen_ids:
                raise PackageAppError(f"duplicate Pocket ID OIDC client id '{client_id}'")
            seen_ids.add(client_id)

            clients.append(
                {
                    "id": client_id,
                    "package": str(app_spec["name"]),
                    "name": str(client["name"]),
                    "callback_urls": _resolve_template_value(
                        list(client.get("callback_urls", [])), config, public_domain
                    ),
                    "logout_callback_urls": _resolve_template_value(
                        list(client.get("logout_callback_urls", [])), config, public_domain
                    ),
                    "launch_url": _resolve_template_value(
                        client.get("launch_url", ""), config, public_domain
                    ),
                    "is_public": bool(client.get("is_public", False)),
                    "pkce_enabled": bool(client.get("pkce_enabled", False)),
                    "requires_reauthentication": bool(
                        client.get("requires_reauthentication", False)
                    ),
                }
            )

    return clients

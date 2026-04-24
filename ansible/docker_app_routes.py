from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping
from urllib.request import urlopen

DOCKER_APP_ROUTE_LOCK_VERSION = 2
PUBLIC_DOMAIN_TOKEN = "${PUBLIC_DOMAIN}"
INTERNAL_DOMAIN_TOKEN = "${INTERNAL_DOMAIN}"
DEFAULT_LOCK_PATH = Path(__file__).resolve().parent.parent / "generated" / "docker-app-route-lock.json"
DEFAULT_GIT_COMPOSE_CANDIDATES = (
    "compose.yml",
    "compose.yaml",
    "docker-compose.yml",
    "docker-compose.yaml",
)

_HOST_RULE_RE = re.compile(r"^\s*Host\((?P<hosts>.+)\)\s*$")
_HOST_TOKEN_RE = re.compile(r"`([^`]+)`|\"([^\"]+)\"|'([^']+)'")


class DockerAppRouteError(ValueError):
    """Raised when docker app route metadata is invalid or unsupported."""


def empty_docker_app_route_lock() -> dict[str, Any]:
    return {"version": DOCKER_APP_ROUTE_LOCK_VERSION, "apps": []}


def load_docker_app_route_lock(path: str | Path = DEFAULT_LOCK_PATH) -> dict[str, Any]:
    lock_path = Path(path)
    if not lock_path.exists():
        raise DockerAppRouteError(
            f"{lock_path} does not exist; run make route-lock"
        )

    try:
        raw = json.loads(lock_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DockerAppRouteError(f"{lock_path} is not valid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise DockerAppRouteError(f"{lock_path} must contain a JSON object")
    if raw.get("version") != DOCKER_APP_ROUTE_LOCK_VERSION:
        raise DockerAppRouteError(
            f"{lock_path} version must be {DOCKER_APP_ROUTE_LOCK_VERSION}"
        )
    apps = raw.get("apps", [])
    if not isinstance(apps, list):
        raise DockerAppRouteError(f"{lock_path}.apps must be a list")
    for index, app in enumerate(apps):
        if not isinstance(app, dict):
            raise DockerAppRouteError(f"{lock_path}.apps[{index}] must be an object")
        compose_services = app.get("compose_services")
        if not isinstance(compose_services, list):
            raise DockerAppRouteError(
                f"{lock_path}.apps[{index}].compose_services must be a list"
            )
        for service_index, service_name in enumerate(compose_services):
            if not isinstance(service_name, str) or not service_name.strip():
                raise DockerAppRouteError(
                    f"{lock_path}.apps[{index}].compose_services[{service_index}] "
                    "must be a non-empty string"
                )
    return {"version": DOCKER_APP_ROUTE_LOCK_VERSION, "apps": apps}


def lock_entry_identity(
    hostname: str,
    app_spec: Mapping[str, Any],
    *,
    compose_path: str | None = None,
) -> dict[str, Any]:
    identity = {
        "host": hostname,
        "app": str(app_spec["name"]),
        "source": str(app_spec["source"]),
    }
    if isinstance(app_spec.get("sso"), Mapping):
        identity["sso"] = dict(app_spec["sso"])
    if app_spec["source"] == "git":
        identity["repo_url"] = str(app_spec["repo_url"])
        identity["ref"] = str(app_spec["ref"])
        resolved_compose_path = compose_path
        if resolved_compose_path is None and app_spec.get("compose_path"):
            resolved_compose_path = str(app_spec["compose_path"])
        if resolved_compose_path:
            identity["compose_path"] = str(resolved_compose_path)
    elif app_spec["source"] == "compose_url":
        identity["compose_url"] = str(app_spec["compose_url"])
        identity["sha256"] = str(app_spec["sha256"])
    elif app_spec["source"] == "homelab_template":
        identity["compose_template"] = str(app_spec["compose_template"])
    return identity


def app_lock_entry(
    lock_data: Mapping[str, Any], hostname: str, app_name: str
) -> Mapping[str, Any] | None:
    for entry in lock_data.get("apps", []):
        if entry.get("host") == hostname and entry.get("app") == app_name:
            return entry
    return None


def docker_app_route_entries(lock_data: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    entries: list[Mapping[str, Any]] = []
    for app in lock_data.get("apps", []):
        sso = app.get("sso", {})
        if not isinstance(sso, Mapping):
            sso = {}
        for route in app.get("routes", []):
            entries.append(
                {
                    "host": app["host"],
                    "app": app["app"],
                    "source": app["source"],
                    "compose_service": route["compose_service"],
                    "router": route["router"],
                    "service": route["service"],
                    "service_port": route["service_port"],
                    "published_port": route["published_port"],
                    "hostnames": route["hostnames"],
                    "entrypoints": route["entrypoints"],
                    "sso_mode": str(sso.get("mode", "none")),
                    "sso_provider": sso.get("provider"),
                    "tls": bool(route.get("tls", False)),
                }
            )
    return entries


def compose_service_names(compose_data: Mapping[str, Any], context: str) -> list[str]:
    services = compose_data.get("services", {})
    if not isinstance(services, dict):
        raise DockerAppRouteError(f"{context}.services must be a mapping")
    return sorted(str(service_name) for service_name in services.keys())


def lock_entry_compose_services(lock_entry: Mapping[str, Any]) -> list[str]:
    compose_services = lock_entry.get("compose_services", [])
    if not isinstance(compose_services, list):
        raise DockerAppRouteError("lock entry compose_services must be a list")
    return [str(service_name) for service_name in compose_services]


def routed_compose_services(lock_entry: Mapping[str, Any]) -> list[str]:
    compose_services = {
        str(route["compose_service"])
        for route in lock_entry.get("routes", [])
        if isinstance(route, Mapping) and route.get("compose_service")
    }
    return sorted(compose_services)


def default_discovery_service(lock_entry: Mapping[str, Any] | None) -> str | None:
    if not isinstance(lock_entry, Mapping):
        return None
    routed_services = routed_compose_services(lock_entry)
    if len(routed_services) == 1:
        return routed_services[0]
    return None


def resolve_hostname_template(
    hostname_template: str,
    internal_domain: str,
    public_domain: str,
) -> str:
    return (
        str(hostname_template)
        .replace(INTERNAL_DOMAIN_TOKEN, internal_domain)
        .replace(PUBLIC_DOMAIN_TOKEN, public_domain)
    )


def route_primary_url(
    route: Mapping[str, Any],
    internal_domain: str,
    public_domain: str,
) -> str:
    hostname = resolve_hostname_template(
        str(route["hostnames"][0]), internal_domain, public_domain
    )
    scheme = "https" if route.get("tls") else "http"
    return f"{scheme}://{hostname}"


def route_alias_records(
    lock_data: Mapping[str, Any],
    config: Mapping[str, Any],
    public_domain: str,
) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    seen_record_keys: set[tuple[str, str, str]] = set()
    for route in docker_app_route_entries(lock_data):
        host_name = str(route["host"])
        service_name = f"{route['app']}:{route['router']}"
        for hostname_template in route["hostnames"]:
            fqdn = resolve_hostname_template(
                hostname_template,
                str(config["domain"]),
                public_domain,
            )
            internal_suffix = f".{config['domain']}"
            if not fqdn.endswith(internal_suffix):
                continue
            alias = fqdn[: -len(internal_suffix)]
            if alias == host_name:
                continue

            record_key = (host_name, service_name, alias)
            if record_key in seen_record_keys:
                continue
            seen_record_keys.add(record_key)

            records.append(
                {
                    "alias": alias,
                    "host": host_name,
                    "service": service_name,
                    "ip": str(config["dns_server"]),
                }
            )
    return sorted(records, key=lambda record: (record["host"], record["service"], record["alias"]))


def normalize_compose_labels(raw_labels: Any, context: str) -> dict[str, str]:
    if raw_labels is None:
        return {}
    if isinstance(raw_labels, dict):
        return {str(key): str(value) for key, value in raw_labels.items()}
    if isinstance(raw_labels, list):
        normalized: dict[str, str] = {}
        for index, item in enumerate(raw_labels):
            if not isinstance(item, str) or "=" not in item:
                raise DockerAppRouteError(
                    f"{context}.labels[{index}] must be a KEY=VALUE string"
                )
            key, value = item.split("=", 1)
            normalized[key.strip()] = value.strip()
        return normalized
    raise DockerAppRouteError(f"{context}.labels must be a mapping or list")


def parse_compose_routes(compose_data: Mapping[str, Any], context: str) -> list[dict[str, Any]]:
    services = compose_data.get("services", {})
    if not isinstance(services, dict):
        raise DockerAppRouteError(f"{context}.services must be a mapping")

    routes: list[dict[str, Any]] = []
    for compose_service, service_data in sorted(services.items()):
        if not isinstance(service_data, dict):
            continue
        labels = normalize_compose_labels(
            service_data.get("labels"),
            f"{context}.services.{compose_service}",
        )
        if not _label_truthy(labels.get("traefik.enable")):
            continue
        router_names = sorted(
            {
                key.split(".")[3]
                for key in labels
                if key.startswith("traefik.http.routers.")
            }
        )
        for router in router_names:
            base = f"traefik.http.routers.{router}"
            if f"{base}.middlewares" in labels:
                raise DockerAppRouteError(
                    f"{context} router '{router}' uses unsupported middlewares"
                )
            rule = labels.get(f"{base}.rule")
            if not rule:
                raise DockerAppRouteError(
                    f"{context} router '{router}' is missing a Host(...) rule"
                )
            hostnames = _parse_host_rule(rule, context, router)
            entrypoints_text = labels.get(f"{base}.entrypoints", "")
            if not entrypoints_text.strip():
                raise DockerAppRouteError(
                    f"{context} router '{router}' must declare entrypoints"
                )
            entrypoints = [
                item.strip()
                for item in entrypoints_text.split(",")
                if item.strip()
            ]
            target_service = labels.get(f"{base}.service", router)
            port_text = labels.get(
                f"traefik.http.services.{target_service}.loadbalancer.server.port"
            )
            port_text_stripped = str(port_text).strip()
            if not port_text_stripped or not port_text_stripped.isdigit() or int(port_text_stripped) <= 0:
                raise DockerAppRouteError(
                    f"{context} router '{router}' must declare an explicit positive load balancer port"
                )
            service_port = int(port_text_stripped)
            tls = _label_truthy(labels.get(f"{base}.tls"))
            published_port = _find_published_port(
                service_data.get("ports"),
                service_port,
                context,
                str(compose_service),
                router,
            )
            routes.append(
                {
                    "compose_service": str(compose_service),
                    "router": router,
                    "service": target_service,
                    "service_port": service_port,
                    "published_port": published_port,
                    "hostnames": hostnames,
                    "entrypoints": entrypoints,
                    "tls": tls,
                }
            )

    return routes


def build_lock_entry_from_compose(
    hostname: str,
    app_spec: Mapping[str, Any],
    compose_data: Mapping[str, Any],
    context: str,
    *,
    compose_path: str | None = None,
) -> dict[str, Any]:
    routes = parse_compose_routes(compose_data, context)
    compose_services = compose_service_names(compose_data, context)
    return {
        **lock_entry_identity(hostname, app_spec, compose_path=compose_path),
        "compose_services": compose_services,
        "routes": routes,
    }


def compose_data_from_text(text: str, context: str) -> dict[str, Any]:
    import yaml

    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise DockerAppRouteError(f"{context} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise DockerAppRouteError(f"{context} must be a YAML mapping")
    return raw


def fetch_text(url: str) -> str:
    with urlopen(url, timeout=30) as response:  # noqa: S310 - caller provides pinned URLs intentionally
        return response.read().decode("utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dump_lock(entries: list[Mapping[str, Any]]) -> str:
    payload = {
        "version": DOCKER_APP_ROUTE_LOCK_VERSION,
        "apps": sorted(entries, key=lambda entry: (entry["host"], entry["app"])),
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _parse_host_rule(rule: str, context: str, router: str) -> list[str]:
    match = _HOST_RULE_RE.match(rule)
    if not match:
        raise DockerAppRouteError(
            f"{context} router '{router}' uses an unsupported rule; only Host(...) is supported"
        )
    host_tokens = [
        token
        for groups in _HOST_TOKEN_RE.findall(match.group("hosts"))
        for token in groups
        if token
    ]
    if not host_tokens:
        raise DockerAppRouteError(
            f"{context} router '{router}' must declare at least one hostname"
        )
    return host_tokens


def _label_truthy(value: Any) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() not in {"", "false", "0", "no"}


def _find_published_port(
    raw_ports: Any,
    target_port: int,
    context: str,
    compose_service: str,
    router: str,
) -> int:
    if not isinstance(raw_ports, list):
        raise DockerAppRouteError(
            f"{context} router '{router}' must expose host port {target_port}"
        )

    for index, raw_port in enumerate(raw_ports):
        parsed = _parse_port_mapping(raw_port, f"{context}.services.{compose_service}.ports[{index}]")
        if parsed is None:
            continue
        published_port, container_port = parsed
        if container_port == target_port:
            return published_port

    raise DockerAppRouteError(
        f"{context} router '{router}' must publish container port {target_port} to the host"
    )


def _parse_port_mapping(raw_port: Any, context: str) -> tuple[int, int] | None:
    if isinstance(raw_port, int):
        return (raw_port, raw_port)

    if isinstance(raw_port, str):
        value = raw_port.strip()
        if not value:
            raise DockerAppRouteError(f"{context} must be a non-empty port mapping")
        if "/" in value:
            value = value.split("/", 1)[0]
        segments = value.split(":")
        if len(segments) == 1 and segments[0].isdigit():
            port = int(segments[0])
            return (port, port)
        if len(segments) == 2 and all(segment.isdigit() for segment in segments):
            return (int(segments[0]), int(segments[1]))
        if len(segments) == 3 and segments[1].isdigit() and segments[2].isdigit():
            return (int(segments[1]), int(segments[2]))
        raise DockerAppRouteError(
            f"{context} uses an unsupported port format; only standard published port mappings are supported"
        )

    if isinstance(raw_port, Mapping):
        target = raw_port.get("target")
        published = raw_port.get("published")
        if not isinstance(target, int) or target <= 0:
            raise DockerAppRouteError(f"{context}.target must be a positive integer")
        if not isinstance(published, int) or published <= 0:
            raise DockerAppRouteError(
                f"{context}.published must be a positive integer"
            )
        return (published, target)

    raise DockerAppRouteError(
        f"{context} must be a string, integer, or mapping port definition"
    )

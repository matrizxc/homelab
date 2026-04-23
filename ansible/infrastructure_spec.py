from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Any

import yaml


class InfrastructureValidationError(ValueError):
    """Raised when the declarative infrastructure spec is invalid."""


ALLOWED_TOP_LEVEL_KEYS = {
    "dns_server",
    "domain",
    "gateway",
    "homepage",
    "hosts",
    "subnet",
}
REQUIRED_TOP_LEVEL_KEYS = {
    "dns_server",
    "domain",
    "gateway",
    "hosts",
    "subnet",
}
ALLOWED_HOMEPAGE_KEYS = {"bookmarks"}
ALLOWED_HOMEPAGE_BOOKMARK_KEYS = {
    "group",
    "host",
    "icon",
    "name",
    "service",
    "url",
}
REQUIRED_HOMEPAGE_BOOKMARK_KEYS = {"host", "service"}
ALLOWED_HOST_KEYS = {
    "ansible_common",
    "ansible_roles",
    "bridge",
    "cloud_init_user",
    "cpu_type",
    "cores",
    "datastore",
    "description",
    "disk",
    "dns_servers",
    "docker_app",
    "guest_type",
    "gateway",
    "group",
    "interface_name",
    "ip",
    "mounts",
    "nesting",
    "privileged",
    "ram",
    "services",
    "start_on_boot",
    "subnet",
    "swap",
    "tags",
    "template_vmid",
    "vmid",
}
REQUIRED_HOST_KEYS = {
    "description",
    "group",
    "ip",
    "services",
}
ALLOWED_MOUNT_KEYS = {"host", "lxc"}
ALLOWED_SERVICE_KEYS = {
    "description",
    "icon",
    "port",
    "proto",
    "proxy",
    "proxy_hostname",
    "tls",
}
REQUIRED_SERVICE_KEYS = {"description", "port", "proto"}
ALLOWED_SERVICE_PROTOCOLS = {"dns", "http", "https", "smb"}
ALLOWED_TLS_MODES = {"dns", "internal"}
ALLOWED_DOCKER_APP_KEYS = {
    "compose_flags",
    "compose_path",
    "compose_template",
    "compose_url",
    "discovery_service",
    "env",
    "homepage",
    "name",
    "ref",
    "repo_url",
    "sha256",
    "source",
    "volumes",
}
ALLOWED_DOCKER_APP_VOLUME_KEYS = {"group", "mode", "owner", "path"}
REQUIRED_DOCKER_APP_KEYS = {"name", "source"}
ALLOWED_DOCKER_APP_SOURCES = {"compose_url", "git", "homelab_template"}
ALLOWED_DOCKER_APP_HOMEPAGE_KEYS = {"description", "group", "icon", "name"}
ALLOWED_GUEST_TYPES = {"lxc", "vm"}


def load_infrastructure_config(
    path: str | Path,
    available_roles: set[str],
    docker_app_templates_dir: str | Path | None = None,
) -> dict[str, Any]:
    spec_path = Path(path)
    try:
        raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise InfrastructureValidationError(f"{spec_path} does not exist") from exc
    except yaml.YAMLError as exc:
        raise InfrastructureValidationError(
            f"{spec_path} is not valid YAML: {exc}"
        ) from exc

    return validate_infrastructure_config(
        raw,
        str(spec_path),
        available_roles,
        docker_app_templates_dir,
    )


def validate_infrastructure_config(
    raw: Any,
    source_path: str,
    available_roles: set[str],
    docker_app_templates_dir: str | Path | None = None,
) -> dict[str, Any]:
    data = _expect_mapping(raw, source_path)
    _reject_unknown_keys(data, ALLOWED_TOP_LEVEL_KEYS, source_path)
    _require_keys(data, REQUIRED_TOP_LEVEL_KEYS, source_path)

    data["domain"] = _require_non_empty_string(data["domain"], f"{source_path}.domain")
    global_gateway = _validate_ip_address(data["gateway"], f"{source_path}.gateway")
    data["gateway"] = global_gateway
    data["dns_server"] = _validate_ip_address(
        data["dns_server"], f"{source_path}.dns_server"
    )
    global_subnet = _validate_subnet(data["subnet"], f"{source_path}.subnet")
    data["subnet"] = global_subnet
    global_network = ipaddress.ip_network(global_subnet, strict=True)
    if ipaddress.ip_address(global_gateway) not in global_network:
        raise InfrastructureValidationError(
            f"{source_path}.gateway must be within {global_subnet}"
        )

    templates_dir = None
    if docker_app_templates_dir is not None:
        templates_dir = Path(docker_app_templates_dir).resolve()

    hosts = _expect_mapping(data["hosts"], f"{source_path}.hosts")
    static_ips: dict[str, str] = {}
    vmids: dict[int, str] = {}
    resolved_roles_by_host: dict[str, list[str]] = {}

    for hostname, raw_host in hosts.items():
        host_path = f"{source_path}.hosts.{hostname}"
        if not isinstance(hostname, str) or not hostname.strip():
            raise InfrastructureValidationError(
                f"{host_path} must use a non-empty string hostname"
            )

        host = _expect_mapping(raw_host, host_path)
        _reject_unknown_keys(host, ALLOWED_HOST_KEYS, host_path)
        _require_keys(host, REQUIRED_HOST_KEYS, host_path)

        host["description"] = _require_non_empty_string(
            host["description"], f"{host_path}.description"
        )
        group = _require_non_empty_string(host["group"], f"{host_path}.group")
        host["group"] = group
        ip_value = _validate_ip_or_dhcp(host["ip"], f"{host_path}.ip")
        host["ip"] = ip_value

        bridge_name = "vmbr0"
        if "bridge" in host:
            bridge_name = _require_non_empty_string(host["bridge"], f"{host_path}.bridge")
            host["bridge"] = bridge_name

        has_host_subnet = "subnet" in host
        has_host_gateway = "gateway" in host
        if has_host_subnet != has_host_gateway:
            raise InfrastructureValidationError(
                f"{host_path} must define subnet and gateway together"
            )

        host_subnet = global_subnet
        host_gateway = global_gateway
        if has_host_subnet:
            host_subnet = _validate_subnet(host["subnet"], f"{host_path}.subnet")
            host_gateway = _validate_ip_address(host["gateway"], f"{host_path}.gateway")
            host["subnet"] = host_subnet
            host["gateway"] = host_gateway

        if ip_value == "dhcp" and has_host_subnet:
            raise InfrastructureValidationError(
                f"{host_path}.subnet and {host_path}.gateway require a static ip"
            )

        if ip_value != "dhcp":
            host_network = ipaddress.ip_network(host_subnet, strict=True)
            host_ip = ipaddress.ip_address(ip_value)
            host_gateway_ip = ipaddress.ip_address(host_gateway)

            if host_ip not in host_network:
                raise InfrastructureValidationError(
                    f"{host_path}.ip must be within subnet {host_subnet}"
                )
            if host_gateway_ip not in host_network:
                raise InfrastructureValidationError(
                    f"{host_path}.gateway must be within subnet {host_subnet}"
                )
            if bridge_name != "vmbr0" and not has_host_subnet:
                raise InfrastructureValidationError(
                    f"{host_path} on bridge {bridge_name} must declare subnet and gateway"
                )

        guest_type = str(host.get("guest_type", "lxc")).strip().lower()
        if guest_type not in ALLOWED_GUEST_TYPES:
            raise InfrastructureValidationError(
                f"{host_path}.guest_type must be one of "
                f"{', '.join(sorted(ALLOWED_GUEST_TYPES))}"
            )
        host["guest_type"] = guest_type

        if ip_value != "dhcp":
            if ip_value in static_ips:
                raise InfrastructureValidationError(
                    f"{host_path}.ip duplicates {static_ips[ip_value]}"
                )
            static_ips[ip_value] = host_path

        if "vmid" in host:
            vmid = _validate_positive_int(host["vmid"], f"{host_path}.vmid")
            host["vmid"] = vmid
            if vmid in vmids:
                raise InfrastructureValidationError(
                    f"{host_path}.vmid duplicates {vmids[vmid]}"
                )
            vmids[vmid] = host_path

        if "template_vmid" in host:
            host["template_vmid"] = _validate_positive_int(
                host["template_vmid"], f"{host_path}.template_vmid"
            )

        if "ansible_common" in host:
            ansible_common = _validate_bool(
                host["ansible_common"], f"{host_path}.ansible_common"
            )
            host["ansible_common"] = ansible_common
            if (guest_type != "lxc" or group == "proxmox_host") and ansible_common:
                raise InfrastructureValidationError(
                    f"{host_path}.ansible_common can only be true for LXC hosts"
                )

        roles_are_explicit = "ansible_roles" in host
        configured_roles = []
        if roles_are_explicit:
            configured_roles = _normalize_roles(host["ansible_roles"], host_path)
            host["ansible_roles"] = configured_roles
            missing_roles = [
                role for role in configured_roles if role not in available_roles
            ]
            if missing_roles:
                raise InfrastructureValidationError(
                    f"{host_path}.ansible_roles references missing roles: "
                    f"{', '.join(sorted(missing_roles))}"
                )

        if group == "proxmox_host" and ip_value == "dhcp":
            raise InfrastructureValidationError(
                f"{host_path}.ip must be static for proxmox_host entries"
            )

        if ip_value == "dhcp":
            if host["services"]:
                raise InfrastructureValidationError(
                    f"{host_path}.services must be empty when ip is dhcp"
                )
            if configured_roles:
                raise InfrastructureValidationError(
                    f"{host_path}.ansible_roles requires a static ip"
                )
        elif group != "proxmox_host" and "vmid" not in host:
            raise InfrastructureValidationError(
                f"{host_path}.vmid is required for managed guest hosts"
            )

        if group == "proxmox_host" and "vmid" in host:
            raise InfrastructureValidationError(
                f"{host_path}.vmid is not valid for proxmox_host entries"
            )

        if group == "proxmox_host" and guest_type != "lxc":
            raise InfrastructureValidationError(
                f"{host_path}.guest_type must be lxc for proxmox_host entries"
            )

        if group == "proxmox_host" and "template_vmid" in host:
            raise InfrastructureValidationError(
                f"{host_path}.template_vmid is not valid for proxmox_host entries"
            )

        if guest_type != "vm" and "template_vmid" in host:
            raise InfrastructureValidationError(
                f"{host_path}.template_vmid is only valid for VM hosts"
            )

        if group != "proxmox_host" and guest_type == "vm" and "vmid" in host:
            if "template_vmid" not in host:
                raise InfrastructureValidationError(
                    f"{host_path}.template_vmid is required for VM hosts"
                )

        if "tags" in host:
            host["tags"] = _validate_string_list(host["tags"], f"{host_path}.tags")

        if "dns_servers" in host:
            dns_servers = _validate_string_list(
                host["dns_servers"], f"{host_path}.dns_servers"
            )
            host["dns_servers"] = dns_servers
            for index, server in enumerate(dns_servers):
                _validate_ip_address(server, f"{host_path}.dns_servers[{index}]")

        for field in ("cores", "disk", "ram", "swap"):
            if field in host:
                host[field] = _validate_positive_int(host[field], f"{host_path}.{field}")

        for field in ("start_on_boot",):
            if field in host:
                host[field] = _validate_bool(host[field], f"{host_path}.{field}")

        if guest_type == "lxc":
            for field in ("privileged", "nesting"):
                if field in host:
                    host[field] = _validate_bool(host[field], f"{host_path}.{field}")
        else:
            for field in ("privileged", "nesting"):
                if field in host:
                    raise InfrastructureValidationError(
                        f"{host_path}.{field} is only valid for LXC hosts"
                    )

        for field in ("datastore", "interface_name"):
            if field in host:
                host[field] = _require_non_empty_string(
                    host[field], f"{host_path}.{field}"
                )

        if "cloud_init_user" in host:
            host["cloud_init_user"] = _require_non_empty_string(
                host["cloud_init_user"], f"{host_path}.cloud_init_user"
            )
            if guest_type != "vm":
                raise InfrastructureValidationError(
                    f"{host_path}.cloud_init_user is only valid for VM hosts"
                )

        if "cpu_type" in host:
            host["cpu_type"] = _require_non_empty_string(
                host["cpu_type"], f"{host_path}.cpu_type"
            )
            if guest_type != "vm":
                raise InfrastructureValidationError(
                    f"{host_path}.cpu_type is only valid for VM hosts"
                )

        if "mounts" in host:
            if guest_type != "lxc":
                raise InfrastructureValidationError(
                    f"{host_path}.mounts is only valid for managed LXC hosts"
                )
            mounts = host["mounts"]
            if not isinstance(mounts, list):
                raise InfrastructureValidationError(
                    f"{host_path}.mounts must be a list"
                )
            for index, mount in enumerate(mounts):
                mount_path = f"{host_path}.mounts[{index}]"
                mount_spec = _expect_mapping(mount, mount_path)
                _reject_unknown_keys(mount_spec, ALLOWED_MOUNT_KEYS, mount_path)
                _require_keys(mount_spec, ALLOWED_MOUNT_KEYS, mount_path)
                mount_spec["host"] = _require_non_empty_string(
                    mount_spec["host"], f"{mount_path}.host"
                )
                mount_spec["lxc"] = _require_non_empty_string(
                    mount_spec["lxc"], f"{mount_path}.lxc"
                )

        if "docker_app" in host:
            if group == "proxmox_host":
                raise InfrastructureValidationError(
                    f"{host_path}.docker_app is not valid for proxmox_host entries"
                )
            if guest_type == "vm":
                raise InfrastructureValidationError(
                    f"{host_path}.docker_app is not valid for VM hosts"
                )
            if ip_value == "dhcp":
                raise InfrastructureValidationError(
                    f"{host_path}.docker_app requires a static ip"
                )
            docker_apps = host["docker_app"]
            if not isinstance(docker_apps, list):
                raise InfrastructureValidationError(
                    f"{host_path}.docker_app must be a list"
                )
            if not docker_apps:
                raise InfrastructureValidationError(
                    f"{host_path}.docker_app must not be empty"
                )
            seen_app_names: set[str] = set()
            for app_index, app in enumerate(docker_apps):
                app_path = f"{host_path}.docker_app[{app_index}]"
                app_spec = _expect_mapping(app, app_path)
                _reject_unknown_keys(app_spec, ALLOWED_DOCKER_APP_KEYS, app_path)
                _require_keys(app_spec, REQUIRED_DOCKER_APP_KEYS, app_path)

                app_name = _require_non_empty_string(
                    app_spec["name"], f"{app_path}.name"
                )
                app_spec["name"] = app_name
                if app_name in seen_app_names:
                    raise InfrastructureValidationError(
                        f"{app_path}.name '{app_name}' duplicates another app on this host"
                    )
                seen_app_names.add(app_name)

                source = _require_non_empty_string(
                    app_spec["source"], f"{app_path}.source"
                )
                app_spec["source"] = source
                if source not in ALLOWED_DOCKER_APP_SOURCES:
                    raise InfrastructureValidationError(
                        f"{app_path}.source must be one of "
                        f"{', '.join(sorted(ALLOWED_DOCKER_APP_SOURCES))}"
                    )

                if "repo_url" in app_spec:
                    repo_url = _require_non_empty_string(
                        app_spec["repo_url"], f"{app_path}.repo_url"
                    )
                    app_spec["repo_url"] = repo_url
                    if not (
                        repo_url.startswith("https://")
                        or repo_url.startswith("ssh://")
                        or repo_url.startswith("git@")
                    ):
                        raise InfrastructureValidationError(
                            f"{app_path}.repo_url must be an https://, ssh://, or git@ URL"
                        )

                if source == "git":
                    _require_keys(
                        app_spec,
                        {"ref", "repo_url"},
                        app_path,
                    )
                    if "compose_path" in app_spec:
                        app_spec["compose_path"] = _validate_relative_compose_path(
                            _require_non_empty_string(
                                app_spec["compose_path"], f"{app_path}.compose_path"
                            ),
                            f"{app_path}.compose_path",
                        )
                    app_spec["ref"] = _require_non_empty_string(
                        app_spec["ref"], f"{app_path}.ref"
                    )
                    _reject_source_conflicts(
                        app_spec,
                        {"compose_template", "compose_url", "sha256"},
                        app_path,
                    )

                if source == "compose_url":
                    _require_keys(app_spec, {"compose_url", "sha256"}, app_path)
                    compose_url = _require_non_empty_string(
                        app_spec["compose_url"], f"{app_path}.compose_url"
                    )
                    app_spec["compose_url"] = compose_url
                    if not compose_url.startswith("https://"):
                        raise InfrastructureValidationError(
                            f"{app_path}.compose_url must be a full HTTPS URL"
                        )
                    app_spec["sha256"] = _validate_sha256(
                        app_spec["sha256"], f"{app_path}.sha256"
                    )
                    _reject_source_conflicts(
                        app_spec,
                        {"compose_path", "compose_template", "ref"},
                        app_path,
                    )

                if source == "homelab_template":
                    _require_keys(app_spec, {"compose_template"}, app_path)
                    compose_template = _require_non_empty_string(
                        app_spec["compose_template"], f"{app_path}.compose_template"
                    )
                    app_spec["compose_template"] = compose_template
                    if templates_dir is not None:
                        _validate_relative_template_path(
                            compose_template,
                            templates_dir,
                            f"{app_path}.compose_template",
                        )
                    _reject_source_conflicts(
                        app_spec,
                        {"compose_path", "compose_url", "ref", "sha256"},
                        app_path,
                    )

                if "env" in app_spec:
                    env = app_spec["env"]
                    if not isinstance(env, dict):
                        raise InfrastructureValidationError(
                            f"{app_path}.env must be a mapping"
                        )
                    for env_key in env:
                        if not isinstance(env_key, str) or not env_key.strip():
                            raise InfrastructureValidationError(
                                f"{app_path}.env keys must be non-empty strings"
                            )
                    for env_key, env_value in env.items():
                        _validate_env_value(
                            env_value,
                            f"{app_path}.env.{env_key}",
                        )

                if "volumes" in app_spec:
                    app_spec["volumes"] = _validate_docker_app_volumes(
                        app_spec["volumes"], f"{app_path}.volumes"
                    )

                if "compose_flags" in app_spec:
                    app_spec["compose_flags"] = _require_non_empty_string(
                        app_spec["compose_flags"], f"{app_path}.compose_flags"
                    )

                if "discovery_service" in app_spec:
                    app_spec["discovery_service"] = _require_non_empty_string(
                        app_spec["discovery_service"],
                        f"{app_path}.discovery_service",
                    )

                if "homepage" in app_spec:
                    homepage_config = _expect_mapping(
                        app_spec["homepage"], f"{app_path}.homepage"
                    )
                    _reject_unknown_keys(
                        homepage_config,
                        ALLOWED_DOCKER_APP_HOMEPAGE_KEYS,
                        f"{app_path}.homepage",
                    )
                    for field_name, field_value in homepage_config.items():
                        homepage_config[field_name] = _require_non_empty_string(
                            field_value, f"{app_path}.homepage.{field_name}"
                        )

        services = host["services"]
        if not isinstance(services, dict):
            raise InfrastructureValidationError(
                f"{host_path}.services must be a mapping"
            )
        for service_name, raw_service in services.items():
            service_path = f"{host_path}.services.{service_name}"
            service = _expect_mapping(raw_service, service_path)
            _reject_unknown_keys(service, ALLOWED_SERVICE_KEYS, service_path)
            _require_keys(service, REQUIRED_SERVICE_KEYS, service_path)

            service["description"] = _require_non_empty_string(
                service["description"], f"{service_path}.description"
            )
            proto = _require_non_empty_string(service["proto"], f"{service_path}.proto")
            service["proto"] = proto
            if proto not in ALLOWED_SERVICE_PROTOCOLS:
                raise InfrastructureValidationError(
                    f"{service_path}.proto must be one of "
                    f"{', '.join(sorted(ALLOWED_SERVICE_PROTOCOLS))}"
                )
            service["port"] = _validate_positive_int(
                service["port"], f"{service_path}.port"
            )

            proxy = False
            if "proxy" in service:
                proxy = _validate_bool(service["proxy"], f"{service_path}.proxy")
                service["proxy"] = proxy

            if "icon" in service:
                service["icon"] = _require_non_empty_string(
                    service["icon"], f"{service_path}.icon"
                )

            if "proxy_hostname" in service:
                service["proxy_hostname"] = _require_non_empty_string(
                    service["proxy_hostname"], f"{service_path}.proxy_hostname"
                )
                if not proxy:
                    raise InfrastructureValidationError(
                        f"{service_path}.proxy_hostname requires proxy: true"
                    )

            if "tls" in service:
                tls_mode = _require_non_empty_string(
                    service["tls"], f"{service_path}.tls"
                )
                service["tls"] = tls_mode
                if tls_mode not in ALLOWED_TLS_MODES:
                    raise InfrastructureValidationError(
                        f"{service_path}.tls must be one of "
                        f"{', '.join(sorted(ALLOWED_TLS_MODES))}"
                    )
                if not proxy:
                    raise InfrastructureValidationError(
                        f"{service_path}.tls requires proxy: true"
                    )

            if proxy and proto not in {"http", "https"}:
                raise InfrastructureValidationError(
                    f"{service_path}.proxy is only supported for http/https services"
                )

        if ip_value != "dhcp":
            resolved_roles = configured_roles
            if not roles_are_explicit and hostname in available_roles:
                resolved_roles = [hostname]

            if group == "proxmox_host" and not resolved_roles:
                raise InfrastructureValidationError(
                    f"{host_path} must declare ansible_roles for proxmox_host entries"
                )

            if (
                guest_type == "lxc"
                and group != "proxmox_host"
                and not resolved_roles
                and not bool(host.get("ansible_common", True))
            ):
                raise InfrastructureValidationError(
                    f"{host_path} resolves to no Ansible work; declare ansible_roles "
                    "or set ansible_common: true"
                )
            resolved_roles_by_host[hostname] = resolved_roles

    proxmox_hosts = sorted(
        hostname
        for hostname, host in hosts.items()
        if isinstance(host, dict) and host.get("group") == "proxmox_host"
    )
    if len(proxmox_hosts) > 1:
        raise InfrastructureValidationError(
            "Infrastructure must declare at most one proxmox_host entry; "
            f"found {len(proxmox_hosts)} ({', '.join(proxmox_hosts)})"
        )

    docker_hosts = [
        hostname for hostname, host in hosts.items() if bool(host.get("docker_app"))
    ]
    if docker_hosts:
        homepage_hosts = sorted(
            hostname
            for hostname, roles in resolved_roles_by_host.items()
            if "homepage" in roles
            or any(
                isinstance(app, dict) and app.get("name") == "homepage"
                for app in hosts[hostname].get("docker_app", [])
            )
        )
        if len(homepage_hosts) != 1:
            raise InfrastructureValidationError(
                "Docker discovery requires exactly one Homepage host; "
                f"found {len(homepage_hosts)} ({', '.join(homepage_hosts) or 'none'})"
            )

    if "homepage" in data:
        homepage = _expect_mapping(data["homepage"], f"{source_path}.homepage")
        _reject_unknown_keys(homepage, ALLOWED_HOMEPAGE_KEYS, f"{source_path}.homepage")

        if "bookmarks" in homepage:
            bookmarks = homepage["bookmarks"]
            if not isinstance(bookmarks, list):
                raise InfrastructureValidationError(
                    f"{source_path}.homepage.bookmarks must be a list"
                )

            for index, raw_bookmark in enumerate(bookmarks):
                bookmark_path = f"{source_path}.homepage.bookmarks[{index}]"
                bookmark = _expect_mapping(raw_bookmark, bookmark_path)
                _reject_unknown_keys(
                    bookmark,
                    ALLOWED_HOMEPAGE_BOOKMARK_KEYS,
                    bookmark_path,
                )
                _require_keys(
                    bookmark,
                    REQUIRED_HOMEPAGE_BOOKMARK_KEYS,
                    bookmark_path,
                )

                bookmark_host = _require_non_empty_string(
                    bookmark["host"], f"{bookmark_path}.host"
                )
                bookmark["host"] = bookmark_host
                if bookmark_host not in hosts:
                    raise InfrastructureValidationError(
                        f"{bookmark_path}.host references unknown host '{bookmark_host}'"
                    )

                bookmark_service = _require_non_empty_string(
                    bookmark["service"], f"{bookmark_path}.service"
                )
                bookmark["service"] = bookmark_service
                host_services = _expect_mapping(
                    hosts[bookmark_host]["services"],
                    f"{source_path}.hosts.{bookmark_host}.services",
                )
                if bookmark_service not in host_services:
                    raise InfrastructureValidationError(
                        f"{bookmark_path}.service references unknown service "
                        f"'{bookmark_service}' on host '{bookmark_host}'"
                    )

                selected_service = _expect_mapping(
                    host_services[bookmark_service],
                    f"{source_path}.hosts.{bookmark_host}.services.{bookmark_service}",
                )
                if not bool(selected_service.get("proxy")) and selected_service[
                    "proto"
                ] not in {"http", "https"}:
                    raise InfrastructureValidationError(
                        f"{bookmark_path}.service must reference an http/https service "
                        "or a proxied service"
                    )

                for field in ("group", "icon", "name", "url"):
                    if field in bookmark:
                        bookmark[field] = _require_non_empty_string(
                            bookmark[field], f"{bookmark_path}.{field}"
                        )

    return data


def _expect_mapping(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InfrastructureValidationError(f"{context} must be a mapping")
    return value


def _reject_unknown_keys(
    mapping: dict[str, Any], allowed_keys: set[str], context: str
) -> None:
    unknown_keys = sorted(set(mapping.keys()) - allowed_keys)
    if unknown_keys:
        raise InfrastructureValidationError(
            f"{context} contains unsupported keys: {', '.join(unknown_keys)}"
        )


def _require_keys(
    mapping: dict[str, Any], required_keys: set[str], context: str
) -> None:
    missing_keys = sorted(key for key in required_keys if key not in mapping)
    if missing_keys:
        raise InfrastructureValidationError(
            f"{context} is missing required keys: {', '.join(missing_keys)}"
        )


def _require_non_empty_string(value: Any, context: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InfrastructureValidationError(f"{context} must be a non-empty string")
    return value.strip()


def _validate_positive_int(value: Any, context: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise InfrastructureValidationError(f"{context} must be a positive integer")
    return value


def _validate_bool(value: Any, context: str) -> bool:
    if not isinstance(value, bool):
        raise InfrastructureValidationError(f"{context} must be true or false")
    return value


def _validate_ip_address(value: Any, context: str) -> str:
    ip_text = _require_non_empty_string(str(value), context)
    try:
        ipaddress.ip_address(ip_text)
    except ValueError as exc:
        raise InfrastructureValidationError(
            f"{context} must be a valid IP address"
        ) from exc
    return ip_text


def _validate_ip_or_dhcp(value: Any, context: str) -> str:
    ip_text = _require_non_empty_string(str(value), context)
    if ip_text == "dhcp":
        return ip_text
    return _validate_ip_address(ip_text, context)


def _validate_subnet(value: Any, context: str) -> str:
    subnet = _require_non_empty_string(str(value), context)
    try:
        ipaddress.ip_network(subnet, strict=True)
    except ValueError as exc:
        raise InfrastructureValidationError(
            f"{context} must be a valid CIDR subnet"
        ) from exc
    return subnet


def _validate_string_list(value: Any, context: str) -> list[str]:
    if not isinstance(value, list):
        raise InfrastructureValidationError(f"{context} must be a list")
    return [
        _require_non_empty_string(item, f"{context}[{index}]")
        for index, item in enumerate(value)
    ]


def _validate_docker_app_volumes(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise InfrastructureValidationError(f"{context} must be a list")
    validated = []
    for index, item in enumerate(value):
        item_path = f"{context}[{index}]"
        if isinstance(item, str):
            validated.append(_require_non_empty_string(item, item_path))
        elif isinstance(item, dict):
            _reject_unknown_keys(item, ALLOWED_DOCKER_APP_VOLUME_KEYS, item_path)
            _require_keys(item, {"path"}, item_path)
            volume_spec = {
                "path": _require_non_empty_string(
                    item["path"], f"{item_path}.path"
                ),
            }
            for key in ("owner", "group", "mode"):
                if key in item:
                    volume_spec[key] = _require_non_empty_string(
                        item[key], f"{item_path}.{key}"
                    )
            validated.append(volume_spec)
        else:
            raise InfrastructureValidationError(
                f"{item_path} must be a non-empty string or a mapping with "
                f"keys {', '.join(sorted(ALLOWED_DOCKER_APP_VOLUME_KEYS))}"
            )
    return validated


def _validate_env_value(value: Any, context: str) -> Any:
    if isinstance(value, (dict, list)):
        raise InfrastructureValidationError(f"{context} must be a scalar value")
    return value


def _validate_relative_compose_path(value: str, context: str) -> str:
    compose_path = Path(value)
    if compose_path.is_absolute():
        raise InfrastructureValidationError(f"{context} must be a relative path")
    if any(part == ".." for part in compose_path.parts):
        raise InfrastructureValidationError(
            f"{context} must stay within the checked-out repository"
        )
    normalized = compose_path.as_posix()
    if normalized in {"", ".", "./"}:
        raise InfrastructureValidationError(f"{context} must be a relative file path")
    return normalized


def _validate_sha256(value: Any, context: str) -> str:
    digest = _require_non_empty_string(value, context).lower()
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise InfrastructureValidationError(
            f"{context} must be a 64-character lowercase sha256 digest"
        )
    return digest


def _validate_relative_template_path(
    value: str, templates_dir: Path, context: str
) -> Path:
    template_path = (templates_dir / value).resolve()
    try:
        template_path.relative_to(templates_dir)
    except ValueError as exc:
        raise InfrastructureValidationError(
            f"{context} must stay within {templates_dir}"
        ) from exc

    if not template_path.is_file():
        raise InfrastructureValidationError(
            f"{context} references missing template '{value}'"
        )
    return template_path


def _reject_source_conflicts(
    mapping: dict[str, Any],
    disallowed_keys: set[str],
    context: str,
) -> None:
    conflicting = sorted(key for key in disallowed_keys if key in mapping)
    if conflicting:
        raise InfrastructureValidationError(
            f"{context} source-specific settings conflict with: "
            f"{', '.join(conflicting)}"
        )


def _normalize_roles(value: Any, context: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [_require_non_empty_string(value, f"{context}.ansible_roles")]
    if not isinstance(value, list):
        raise InfrastructureValidationError(
            f"{context}.ansible_roles must be a string or list of strings"
        )

    normalized_roles = []
    seen_roles = set()
    for index, role in enumerate(value):
        role_name = _require_non_empty_string(role, f"{context}.ansible_roles[{index}]")
        if role_name in seen_roles:
            raise InfrastructureValidationError(
                f"{context}.ansible_roles contains duplicate role '{role_name}'"
            )
        normalized_roles.append(role_name)
        seen_roles.add(role_name)
    return normalized_roles

from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Any

import yaml
from package_apps import PackageAppError, normalize_package_ref, package_dir


class InfrastructureValidationError(ValueError):
    """Raised when the declarative infrastructure spec is invalid."""


ALLOWED_TOP_LEVEL_KEYS = {
    "bridges",
    "dns_server",
    "domain",
    "gateway",
    "homepage",
    "hosts",
    "public_domain",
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
    "bios",
    "ansible_roles",
    "bridge",
    "cloud_init_datastore",
    "cloud_init_user",
    "cpu_type",
    "cores",
    "datastore",
    "description",
    "disk_interface",
    "disk",
    "dns_servers",
    "floating_ram",
    "guest_type",
    "gateway",
    "group",
    "interface_name",
    "ip",
    "machine",
    "mounts",
    "packages",
    "nesting",
    "privileged",
    "ram",
    "services",
    "started",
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
    "sso",
    "tls",
}
REQUIRED_SERVICE_KEYS = {"description", "port", "proto"}
ALLOWED_SERVICE_PROTOCOLS = {"dns", "http", "https", "smb"}
ALLOWED_TLS_MODES = {"dns", "internal"}
ALLOWED_DOCKER_APP_VOLUME_KEYS = {"group", "mode", "owner", "path"}
ALLOWED_DOCKER_APP_NETWORK_KEYS = {"aliases", "external", "name"}
ALLOWED_DOCKER_APP_SOURCES = {"compose_url", "git", "homelab_template"}
ALLOWED_DOCKER_APP_HOMEPAGE_KEYS = {"description", "group", "icon", "name"}
ALLOWED_PACKAGE_REF_KEYS = {
    "compose_flags",
    "discovery_service",
    "env",
    "name",
    "volumes",
}
ALLOWED_PACKAGE_METADATA_KEYS = {
    "compose_template",
    "description",
    "discovery_service",
    "env",
    "homepage",
    "name",
    "networks",
    "persistence",
    "runtime",
    "secrets",
    "source",
    "sso",
    "volumes",
}
ALLOWED_PACKAGE_SOURCE_KEYS = {
    "compose_path",
    "compose_url",
    "ref",
    "repo_url",
    "sha256",
    "type",
}
ALLOWED_PACKAGE_SSO_KEYS = {"client", "mode", "provider"}
ALLOWED_PACKAGE_SSO_CLIENT_KEYS = {
    "callback_urls",
    "id",
    "is_public",
    "launch_url",
    "logout_callback_urls",
    "name",
    "pkce_enabled",
    "requires_reauthentication",
}
ALLOWED_PACKAGE_SSO_MODES = {"forward_auth", "native_oidc", "none"}
ALLOWED_PACKAGE_PERSISTENCE_KEYS = {"class", "path", "required"}
ALLOWED_GUEST_TYPES = {"lxc", "vm"}


def load_infrastructure_config(
    path: str | Path,
    available_roles: set[str],
    packages_dir: str | Path | None = None,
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
        packages_dir,
    )


def validate_infrastructure_config(
    raw: Any,
    source_path: str,
    available_roles: set[str],
    packages_dir: str | Path | None = None,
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

    # Validate bridges section (optional)
    if "bridges" in data:
        bridges = _expect_mapping(data["bridges"], f"{source_path}.bridges")
        _reject_unknown_keys(bridges, {"uplink", "guest"}, f"{source_path}.bridges")
        for key, value in bridges.items():
            _require_non_empty_string(value, f"{source_path}.bridges.{key}")

    package_catalog_dir = None
    if packages_dir is not None:
        package_catalog_dir = Path(packages_dir).resolve()
    else:
        package_catalog_dir = Path(source_path).resolve().parent / "packages"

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
            bridge_name = _require_non_empty_string(
                host["bridge"], f"{host_path}.bridge"
            )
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
                host[field] = _validate_positive_int(
                    host[field], f"{host_path}.{field}"
                )

        if "floating_ram" in host:
            host["floating_ram"] = _validate_positive_int(
                host["floating_ram"], f"{host_path}.floating_ram"
            )
            if guest_type != "vm":
                raise InfrastructureValidationError(
                    f"{host_path}.floating_ram is only valid for VM hosts"
                )

        for field in ("start_on_boot", "started"):
            if field in host:
                host[field] = _validate_bool(host[field], f"{host_path}.{field}")

        if guest_type != "vm" and "started" in host:
            raise InfrastructureValidationError(
                f"{host_path}.started is only valid for VM hosts"
            )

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

        for field in ("bios", "machine", "disk_interface", "cloud_init_datastore"):
            if field in host:
                host[field] = _require_non_empty_string(
                    host[field], f"{host_path}.{field}"
                )
                if guest_type != "vm":
                    raise InfrastructureValidationError(
                        f"{host_path}.{field} is only valid for VM hosts"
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

        if "packages" in host:
            if group == "proxmox_host":
                raise InfrastructureValidationError(
                    f"{host_path}.packages is not valid for proxmox_host entries"
                )
            if guest_type == "vm":
                raise InfrastructureValidationError(
                    f"{host_path}.packages is not valid for VM hosts"
                )
            if ip_value == "dhcp":
                raise InfrastructureValidationError(
                    f"{host_path}.packages requires a static ip"
                )
            if package_catalog_dir is None:
                raise InfrastructureValidationError(
                    f"{host_path}.packages requires a package catalog directory"
                )
            host["packages"] = _validate_host_packages(
                host["packages"],
                host_path,
                package_catalog_dir,
            )
            _validate_required_package_persistence(
                host["packages"],
                host.get("mounts", []),
                host_path,
                package_catalog_dir,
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

            if "sso" in service:
                sso = _validate_bool(service["sso"], f"{service_path}.sso")
                service["sso"] = sso
                if not proxy:
                    raise InfrastructureValidationError(
                        f"{service_path}.sso requires proxy: true"
                    )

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
        hostname for hostname, host in hosts.items() if bool(host.get("packages"))
    ]
    if docker_hosts:
        homepage_hosts = sorted(
            hostname
            for hostname, roles in resolved_roles_by_host.items()
            if "homepage" in roles
            or any(
                isinstance(app, dict) and app.get("name") == "homepage"
                for app in hosts[hostname].get("packages", [])
            )
        )
        if len(homepage_hosts) != 1:
            raise InfrastructureValidationError(
                "Docker discovery requires exactly one Homepage host; "
                f"found {len(homepage_hosts)} ({', '.join(homepage_hosts) or 'none'})"
            )
        _validate_forward_auth_gateway(hosts, package_catalog_dir, source_path)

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


def _validate_app_volumes(value: Any, context: str) -> list[Any]:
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
                "path": _require_non_empty_string(item["path"], f"{item_path}.path"),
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


def _validate_app_networks(value: Any, context: str) -> dict[str, Any]:
    networks = _expect_mapping(value, context)
    if not networks:
        raise InfrastructureValidationError(f"{context} must not be empty")
    validated: dict[str, Any] = {}
    for raw_name, raw_config in networks.items():
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise InfrastructureValidationError(
                f"{context} keys must be non-empty strings"
            )
        network_name = raw_name.strip()
        network_path = f"{context}.{network_name}"
        network_config = _expect_mapping(raw_config, network_path)
        _reject_unknown_keys(
            network_config,
            ALLOWED_DOCKER_APP_NETWORK_KEYS,
            network_path,
        )
        network_spec: dict[str, Any] = {}
        if "aliases" in network_config:
            network_spec["aliases"] = _validate_string_list(
                network_config["aliases"], f"{network_path}.aliases"
            )
        if "external" in network_config:
            network_spec["external"] = _validate_bool(
                network_config["external"], f"{network_path}.external"
            )
        if "name" in network_config:
            network_spec["name"] = _require_non_empty_string(
                network_config["name"], f"{network_path}.name"
            )
        validated[network_name] = network_spec
    return validated


def _validate_host_packages(
    value: Any,
    host_path: str,
    packages_dir: Path,
) -> list[dict[str, Any]]:
    context = f"{host_path}.packages"
    if not isinstance(value, list):
        raise InfrastructureValidationError(f"{context} must be a list")
    if not value:
        raise InfrastructureValidationError(f"{context} must not be empty")

    validated = []
    seen_names: set[str] = set()
    for index, raw_ref in enumerate(value):
        ref_path = f"{context}[{index}]"
        try:
            package_ref = normalize_package_ref(raw_ref, ref_path)
        except PackageAppError as exc:
            raise InfrastructureValidationError(str(exc)) from exc
        _reject_unknown_keys(package_ref, ALLOWED_PACKAGE_REF_KEYS, ref_path)

        package_name = package_ref["name"]
        if package_name in seen_names:
            raise InfrastructureValidationError(
                f"{ref_path}.name '{package_name}' duplicates another package on this host"
            )
        seen_names.add(package_name)

        package_root = package_dir(packages_dir, package_name)
        metadata_path = package_root / "package.yml"
        values_path = package_root / "values.yml"
        if not metadata_path.is_file():
            raise InfrastructureValidationError(
                f"{ref_path}.name references missing package '{package_name}'"
            )
        if not values_path.is_file():
            raise InfrastructureValidationError(
                f"{ref_path}.name package '{package_name}' is missing values.yml"
            )

        metadata = _load_package_metadata(metadata_path)
        _validate_package_metadata(metadata, metadata_path, package_name, package_root)

        if "env" in package_ref:
            env = package_ref["env"]
            if not isinstance(env, dict):
                raise InfrastructureValidationError(f"{ref_path}.env must be a mapping")
            for env_key, env_value in env.items():
                if not isinstance(env_key, str) or not env_key.strip():
                    raise InfrastructureValidationError(
                        f"{ref_path}.env keys must be non-empty strings"
                    )
                _validate_env_value(env_value, f"{ref_path}.env.{env_key}")

        if "volumes" in package_ref:
            package_ref["volumes"] = _validate_app_volumes(
                package_ref["volumes"], f"{ref_path}.volumes"
            )
        if "compose_flags" in package_ref:
            package_ref["compose_flags"] = _require_non_empty_string(
                package_ref["compose_flags"], f"{ref_path}.compose_flags"
            )
        if "discovery_service" in package_ref:
            package_ref["discovery_service"] = _require_non_empty_string(
                package_ref["discovery_service"], f"{ref_path}.discovery_service"
            )

        validated.append(package_ref)
    return validated


def _load_package_metadata(path: Path) -> dict[str, Any]:
    try:
        metadata = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise InfrastructureValidationError(f"{path} is not valid YAML: {exc}") from exc
    return _expect_mapping(metadata, str(path))


def _validate_package_metadata(
    metadata: dict[str, Any],
    metadata_path: Path,
    package_name: str,
    package_root: Path,
) -> None:
    context = str(metadata_path)
    _reject_unknown_keys(metadata, ALLOWED_PACKAGE_METADATA_KEYS, context)
    _require_keys(
        metadata,
        {"description", "name", "persistence", "runtime", "secrets", "source", "sso"},
        context,
    )

    declared_name = _require_non_empty_string(metadata["name"], f"{context}.name")
    if declared_name != package_name:
        raise InfrastructureValidationError(
            f"{context}.name must be '{package_name}', got '{declared_name}'"
        )
    runtime = _require_non_empty_string(metadata["runtime"], f"{context}.runtime")
    if runtime != "docker-compose":
        raise InfrastructureValidationError(f"{context}.runtime must be docker-compose")
    metadata["description"] = _require_non_empty_string(
        metadata["description"], f"{context}.description"
    )

    source = _expect_mapping(metadata["source"], f"{context}.source")
    _reject_unknown_keys(source, ALLOWED_PACKAGE_SOURCE_KEYS, f"{context}.source")
    _require_keys(source, {"type"}, f"{context}.source")
    source_type = _require_non_empty_string(source["type"], f"{context}.source.type")
    if source_type not in ALLOWED_DOCKER_APP_SOURCES:
        raise InfrastructureValidationError(
            f"{context}.source.type must be one of {', '.join(sorted(ALLOWED_DOCKER_APP_SOURCES))}"
        )
    if "repo_url" in source:
        repo_url = _require_non_empty_string(
            source["repo_url"], f"{context}.source.repo_url"
        )
        if not (
            repo_url.startswith("https://")
            or repo_url.startswith("ssh://")
            or repo_url.startswith("git@")
        ):
            raise InfrastructureValidationError(
                f"{context}.source.repo_url must be an https://, ssh://, or git@ URL"
            )

    if source_type == "homelab_template":
        compose_template = _require_non_empty_string(
            metadata.get("compose_template", "compose.yml.j2"),
            f"{context}.compose_template",
        )
        _validate_relative_package_path(
            compose_template,
            package_root,
            f"{context}.compose_template",
        )
        _reject_source_conflicts(
            source,
            {"compose_path", "compose_url", "ref", "sha256"},
            f"{context}.source",
        )
    elif source_type == "git":
        _require_keys(source, {"ref", "repo_url"}, f"{context}.source")
        source["ref"] = _require_non_empty_string(
            source["ref"], f"{context}.source.ref"
        )
        if "compose_path" in source:
            _validate_relative_compose_path(
                _require_non_empty_string(
                    source["compose_path"], f"{context}.source.compose_path"
                ),
                f"{context}.source.compose_path",
            )
        _reject_source_conflicts(source, {"compose_url", "sha256"}, f"{context}.source")
    elif source_type == "compose_url":
        _require_keys(source, {"compose_url", "sha256"}, f"{context}.source")
        compose_url = _require_non_empty_string(
            source["compose_url"], f"{context}.source.compose_url"
        )
        if not compose_url.startswith("https://"):
            raise InfrastructureValidationError(
                f"{context}.source.compose_url must be a full HTTPS URL"
            )
        _validate_sha256(source["sha256"], f"{context}.source.sha256")
        _reject_source_conflicts(source, {"compose_path", "ref"}, f"{context}.source")

    if "homepage" in metadata:
        homepage_config = _expect_mapping(metadata["homepage"], f"{context}.homepage")
        _reject_unknown_keys(
            homepage_config,
            ALLOWED_DOCKER_APP_HOMEPAGE_KEYS,
            f"{context}.homepage",
        )
        for field_name, field_value in homepage_config.items():
            homepage_config[field_name] = _require_non_empty_string(
                field_value, f"{context}.homepage.{field_name}"
            )

    if "discovery_service" in metadata:
        metadata["discovery_service"] = _require_non_empty_string(
            metadata["discovery_service"], f"{context}.discovery_service"
        )

    if "networks" in metadata:
        if "discovery_service" not in metadata:
            raise InfrastructureValidationError(
                f"{context}.networks requires discovery_service"
            )
        metadata["networks"] = _validate_app_networks(
            metadata["networks"], f"{context}.networks"
        )

    if "sso" in metadata:
        sso = _expect_mapping(metadata["sso"], f"{context}.sso")
        _reject_unknown_keys(sso, ALLOWED_PACKAGE_SSO_KEYS, f"{context}.sso")
        _require_keys(sso, {"mode"}, f"{context}.sso")
        mode = _require_non_empty_string(sso["mode"], f"{context}.sso.mode")
        if mode not in ALLOWED_PACKAGE_SSO_MODES:
            raise InfrastructureValidationError(
                f"{context}.sso.mode must be one of {', '.join(sorted(ALLOWED_PACKAGE_SSO_MODES))}"
            )
        if mode != "none":
            sso["provider"] = _require_non_empty_string(
                sso.get("provider"), f"{context}.sso.provider"
            )
        if mode == "native_oidc" and "client" not in sso:
            raise InfrastructureValidationError(
                f"{context}.sso.client is required when sso.mode is native_oidc"
            )
        if "client" in sso:
            client = _expect_mapping(sso["client"], f"{context}.sso.client")
            _reject_unknown_keys(
                client,
                ALLOWED_PACKAGE_SSO_CLIENT_KEYS,
                f"{context}.sso.client",
            )
            _require_keys(
                client,
                {"callback_urls", "id", "name"},
                f"{context}.sso.client",
            )
            client["id"] = _require_non_empty_string(
                client["id"], f"{context}.sso.client.id"
            )
            client["name"] = _require_non_empty_string(
                client["name"], f"{context}.sso.client.name"
            )
            client["callback_urls"] = _validate_string_list(
                client["callback_urls"], f"{context}.sso.client.callback_urls"
            )
            if "logout_callback_urls" in client:
                client["logout_callback_urls"] = _validate_string_list(
                    client["logout_callback_urls"],
                    f"{context}.sso.client.logout_callback_urls",
                )
            if "launch_url" in client:
                client["launch_url"] = _require_non_empty_string(
                    client["launch_url"], f"{context}.sso.client.launch_url"
                )
            for bool_key in (
                "is_public",
                "pkce_enabled",
                "requires_reauthentication",
            ):
                if bool_key in client:
                    client[bool_key] = _validate_bool(
                        client[bool_key], f"{context}.sso.client.{bool_key}"
                    )

    if "secrets" in metadata:
        metadata["secrets"] = _validate_string_list(
            metadata["secrets"], f"{context}.secrets"
        )

    if "persistence" in metadata:
        _validate_package_persistence(metadata["persistence"], f"{context}.persistence")

    if "volumes" in metadata:
        metadata["volumes"] = _validate_app_volumes(
            metadata["volumes"], f"{context}.volumes"
        )
    if "env" in metadata:
        env = metadata["env"]
        if not isinstance(env, dict):
            raise InfrastructureValidationError(f"{context}.env must be a mapping")
        for env_key, env_value in env.items():
            if not isinstance(env_key, str) or not env_key.strip():
                raise InfrastructureValidationError(
                    f"{context}.env keys must be non-empty strings"
                )
            _validate_env_value(env_value, f"{context}.env.{env_key}")


def _validate_package_persistence(value: Any, context: str) -> None:
    if not isinstance(value, list):
        raise InfrastructureValidationError(f"{context} must be a list")
    for index, item in enumerate(value):
        item_path = f"{context}[{index}]"
        spec = _expect_mapping(item, item_path)
        _reject_unknown_keys(spec, ALLOWED_PACKAGE_PERSISTENCE_KEYS, item_path)
        _require_keys(spec, {"path"}, item_path)
        spec["path"] = _require_non_empty_string(spec["path"], f"{item_path}.path")
        if "required" in spec:
            spec["required"] = _validate_bool(spec["required"], f"{item_path}.required")
        if "class" in spec:
            spec["class"] = _require_non_empty_string(
                spec["class"], f"{item_path}.class"
            )


def _validate_required_package_persistence(
    package_refs: list[dict[str, Any]],
    mounts: Any,
    host_path: str,
    packages_dir: Path,
) -> None:
    mount_paths = []
    if isinstance(mounts, list):
        for mount in mounts:
            if isinstance(mount, dict) and isinstance(mount.get("lxc"), str):
                mount_paths.append(mount["lxc"].rstrip("/"))

    for package_ref in package_refs:
        package_name = str(package_ref["name"])
        metadata = _load_package_metadata(
            package_dir(packages_dir, package_name) / "package.yml"
        )
        for index, persistence in enumerate(metadata.get("persistence", [])):
            if not isinstance(persistence, dict):
                continue
            if not bool(persistence.get("required", False)):
                continue
            path = str(persistence.get("path", "")).rstrip("/")
            if any(
                path == mount_path or path.startswith(f"{mount_path}/")
                for mount_path in mount_paths
            ):
                continue
            raise InfrastructureValidationError(
                f"{host_path}.packages[{package_name}].persistence[{index}] requires '{path}' "
                "to be backed by a host mount"
            )


def _validate_forward_auth_gateway(
    hosts: dict[str, Any],
    packages_dir: Path,
    source_path: str,
) -> None:
    forward_auth_refs: list[str] = []
    oauth2_proxy_hosts: list[str] = []
    for hostname, host in hosts.items():
        if not isinstance(host, dict):
            continue
        for package_ref in host.get("packages", []):
            if not isinstance(package_ref, dict):
                continue
            package_name = str(package_ref.get("name", ""))
            if package_name == "oauth2-proxy":
                oauth2_proxy_hosts.append(str(hostname))
            metadata = _load_package_metadata(
                package_dir(packages_dir, package_name) / "package.yml"
            )
            sso = metadata.get("sso", {})
            if isinstance(sso, dict) and sso.get("mode") == "forward_auth":
                forward_auth_refs.append(f"{hostname}/{package_name}")

    if forward_auth_refs and not oauth2_proxy_hosts:
        raise InfrastructureValidationError(
            f"{source_path} packages use forward_auth ({', '.join(forward_auth_refs)}) "
            "but no host declares package 'oauth2-proxy'"
        )
    if len(oauth2_proxy_hosts) > 1:
        raise InfrastructureValidationError(
            "forward_auth requires exactly one oauth2-proxy package host; "
            f"found {len(oauth2_proxy_hosts)} ({', '.join(sorted(oauth2_proxy_hosts))})"
        )


def _validate_relative_package_path(
    value: str, package_root: Path, context: str
) -> Path:
    relative_path = Path(value)
    if relative_path.is_absolute() or any(part == ".." for part in relative_path.parts):
        raise InfrastructureValidationError(
            f"{context} must stay within {package_root}"
        )
    resolved = (package_root / relative_path).resolve()
    try:
        resolved.relative_to(package_root.resolve())
    except ValueError as exc:
        raise InfrastructureValidationError(
            f"{context} must stay within {package_root}"
        ) from exc
    if not resolved.is_file():
        raise InfrastructureValidationError(
            f"{context} references missing file '{value}'"
        )
    return resolved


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

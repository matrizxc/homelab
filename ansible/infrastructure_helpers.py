from __future__ import annotations

from typing import Any, Mapping

from docker_app_routes import (
    docker_app_route_entries,
    resolve_hostname_template,
    route_alias_records,
)


def normalized_host_roles(host: Mapping[str, Any]) -> list[str]:
    raw_roles = host.get("ansible_roles", [])
    if isinstance(raw_roles, str):
        role = raw_roles.strip()
        return [role] if role else []
    if isinstance(raw_roles, list):
        normalized = []
        for role in raw_roles:
            role_name = str(role).strip()
            if role_name:
                normalized.append(role_name)
        return normalized
    return []


def proxmox_hostnames(config: Mapping[str, Any]) -> list[str]:
    return sorted(
        str(hostname)
        for hostname, host in config["hosts"].items()
        if isinstance(host, Mapping) and host.get("group") == "proxmox_host"
    )


def proxmox_hostname(config: Mapping[str, Any]) -> str:
    hostnames = proxmox_hostnames(config)
    if len(hostnames) != 1:
        raise KeyError(
            "expected exactly one proxmox_host entry, "
            f"found {len(hostnames)} ({', '.join(hostnames) or 'none'})"
        )
    return hostnames[0]


def proxmox_host(config: Mapping[str, Any]) -> Mapping[str, Any]:
    return host_config(config, proxmox_hostname(config))


def service_hostname(hostname: str, service: Mapping[str, Any]) -> str:
    proxy_hostname = str(service.get("proxy_hostname", "")).strip()
    return proxy_hostname or hostname


def host_config(config: Mapping[str, Any], hostname: str) -> Mapping[str, Any]:
    return config["hosts"][hostname]


def host_service(
    config: Mapping[str, Any], hostname: str, service_name: str
) -> Mapping[str, Any]:
    return host_config(config, hostname)["services"][service_name]


def host_mounts(config: Mapping[str, Any], hostname: str) -> list[Mapping[str, Any]]:
    return list(host_config(config, hostname).get("mounts", []))


def host_mount_paths(config: Mapping[str, Any], hostname: str) -> list[str]:
    return [str(mount["lxc"]) for mount in host_mounts(config, hostname)]


def host_mount_path(
    config: Mapping[str, Any],
    hostname: str,
    lxc_path: str | None = None,
) -> str:
    mounts = host_mounts(config, hostname)
    if lxc_path is None:
        if not mounts:
            raise KeyError(f"host '{hostname}' has no declared mounts")
        return str(mounts[0]["lxc"])

    for mount in mounts:
        if str(mount["lxc"]) == lxc_path:
            return str(mount["lxc"])

    raise KeyError(f"host '{hostname}' has no mount with lxc path '{lxc_path}'")


def service_hostnames(
    config: Mapping[str, Any],
    hostname: str,
    service: Mapping[str, Any],
    public_domain: str,
) -> list[str]:
    route_hostname = service_hostname(hostname, service)
    if service.get("proxy"):
        if service.get("tls") == "dns":
            return [f"{route_hostname}.{public_domain}"]
        return [f"{route_hostname}.{config['domain']}"]
    return [f"{hostname}.{config['domain']}"]


def service_urls(
    config: Mapping[str, Any],
    hostname: str,
    service: Mapping[str, Any],
    public_domain: str,
) -> list[str]:
    if service.get("proxy"):
        hostnames = service_hostnames(config, hostname, service, public_domain)
        if service.get("tls") in {"dns", "internal"}:
            return [f"https://{hostnames[0]}"]
        return [f"http://{hostnames[0]}"]

    proto = service["proto"]
    port = service["port"]
    hostname_fqdn = service_hostnames(config, hostname, service, public_domain)[0]
    if proto == "https":
        return [f"https://{hostname_fqdn}:{port}"]
    if proto == "http":
        return [f"http://{hostname_fqdn}:{port}"]
    if proto == "smb":
        return [f"smb://{hostname_fqdn}"]
    if proto == "dns":
        return [
            f"{hostname_fqdn}:{port}/udp",
            f"{hostname_fqdn}:{port}/tcp",
        ]
    return []


def primary_service_url(
    config: Mapping[str, Any],
    hostname: str,
    service: Mapping[str, Any],
    public_domain: str,
) -> str | None:
    if not service.get("proxy") and service["proto"] not in {"http", "https"}:
        return None
    urls = service_urls(config, hostname, service, public_domain)
    return urls[0] if urls else None


def host_dns_target_ip(
    config: Mapping[str, Any],
    hostname: str,
    host: Mapping[str, Any],
    lock_data: Mapping[str, Any] | None = None,
    public_domain: str = "",
) -> str:
    services = host.get("services", {})
    for service in services.values():
        if service.get("proxy") and service_hostname(hostname, service) == hostname:
            return str(config["dns_server"])
    if lock_data is not None and public_domain:
        for route in docker_app_route_entries(lock_data):
            if str(route["host"]) != hostname:
                continue
            for hostname_template in route["hostnames"]:
                fqdn = resolve_hostname_template(
                    str(hostname_template),
                    str(config["domain"]),
                    public_domain,
                )
                if fqdn == f"{hostname}.{config['domain']}":
                    return str(config["dns_server"])
    return str(host["ip"])


def service_alias_records(config: Mapping[str, Any]) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    for hostname in sorted(config["hosts"]):
        host = host_config(config, hostname)
        ip = host.get("ip")
        if ip == "dhcp":
            continue

        for service_name in sorted(host.get("services", {})):
            service = host_service(config, hostname, service_name)
            alias = service_hostname(hostname, service)
            if alias == hostname:
                continue
            records.append(
                {
                    "alias": alias,
                    "host": hostname,
                    "service": service_name,
                    "ip": str(config["dns_server"]) if service.get("proxy") else str(ip),
                }
            )
    return records


def proxy_alias_records(
    config: Mapping[str, Any],
    public_domain: str,
    lock_data: Mapping[str, Any] | None = None,
) -> list[dict[str, str]]:
    records = list(service_alias_records(config))
    if lock_data is not None:
        records.extend(route_alias_records(lock_data, config, public_domain))
    return sorted(
        records,
        key=lambda record: (record["host"], record["service"], record["alias"]),
    )


def hostname_for_ip(config: Mapping[str, Any], ip: str) -> str | None:
    target_ip = str(ip)
    for hostname in sorted(config["hosts"]):
        host_ip = str(host_config(config, hostname).get("ip", ""))
        if host_ip == target_ip:
            return hostname
    return None


def homepage_bookmarks(
    config: Mapping[str, Any],
    public_domain: str,
) -> list[dict[str, str]]:
    bookmarks: list[dict[str, str]] = []
    for bookmark in config.get("homepage", {}).get("bookmarks", []):
        host_name = bookmark["host"]
        service_name = bookmark["service"]
        service = host_service(config, host_name, service_name)
        url_override = bookmark.get("url")
        bookmarks.append(
            {
                "group": bookmark.get("group", "Management"),
                "name": bookmark.get("name", service["description"]),
                "icon": bookmark.get("icon", service.get("icon", "mdi-server")),
                "url": url_override
                or primary_service_url(
                    config,
                    host_name,
                    service,
                    public_domain,
                )
                or "",
            }
        )
    return bookmarks


def homepage_hosts(config: Mapping[str, Any]) -> list[str]:
    hosts: list[str] = []
    for hostname, host in config["hosts"].items():
        ansible_roles = normalized_host_roles(host)
        if "homepage" in ansible_roles:
            hosts.append(str(hostname))
            continue
        if any(
            isinstance(app, Mapping) and app.get("name") == "homepage"
            for app in host.get("docker_app", [])
        ):
            hosts.append(str(hostname))
    return sorted(set(hosts))


def zfs_datasets_from_mounts(dataset_names: Any) -> list[dict[str, Any]]:
    """Convert a list of ZFS dataset names (e.g. 'tank-nvme/gitea') to dataset dicts."""
    if not isinstance(dataset_names, (list, tuple)):
        return []
    return [
        {"name": str(name), "mountpoint": f"/mnt/{name}", "compression": "lz4"}
        for name in dataset_names
        if isinstance(name, str) and name.strip()
    ]


def unprivileged_mount_hosts(config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return list of host items (from dict2items) that have mounts and are unprivileged."""
    hosts = config.get("hosts", {})
    result = []
    for name, host_data in hosts.items():
        if not isinstance(host_data, dict):
            continue
        if "mounts" not in host_data:
            continue
        if host_data.get("privileged", False):
            continue
        result.append({"key": name, "value": host_data})
    return result


def bind_mount_ownership(paths: Any) -> list[dict[str, Any]]:
    """Convert a list of host paths to bind-mount ownership dicts for unprivileged LXCs."""
    if not isinstance(paths, (list, tuple)):
        return []
    return [
        {"path": str(path), "uid": 101000, "gid": 101000}
        for path in paths
        if isinstance(path, str) and path.strip()
    ]

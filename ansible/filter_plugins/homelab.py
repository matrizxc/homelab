from __future__ import annotations

import os
import sys

PLUGIN_ANSIBLE_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if PLUGIN_ANSIBLE_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ANSIBLE_ROOT)

from infrastructure_helpers import (  # noqa: E402
    bind_mount_ownership,
    homepage_bookmarks,
    homepage_hosts,
    host_config,
    host_mount_path,
    host_mount_paths,
    host_mounts,
    host_service,
    hostname_for_ip,
    host_dns_target_ip,
    primary_service_url,
    proxmox_host,
    proxmox_hostname,
    proxy_alias_records,
    service_alias_records,
    service_hostname,
    service_hostnames,
    service_urls,
    unprivileged_mount_hosts,
    zfs_datasets_from_mounts,
)
from docker_app_routes import (  # noqa: E402
    app_lock_entry,
    default_discovery_service,
    docker_app_route_entries,
    resolve_hostname_template,
    route_primary_url,
)
from package_apps import (  # noqa: E402
    load_package_values,
    package_app_spec,
    package_hosts,
    pocket_id_oidc_clients,
)


class FilterModule:
    def filters(self) -> dict[str, object]:
        return {
            "homelab_homepage_bookmarks": homepage_bookmarks,
            "homelab_homepage_hosts": homepage_hosts,
            "homelab_host": host_config,
            "homelab_host_mount_path": host_mount_path,
            "homelab_host_mount_paths": host_mount_paths,
            "homelab_host_mounts": host_mounts,
            "homelab_host_service": host_service,
            "homelab_hostname_for_ip": hostname_for_ip,
            "homelab_host_dns_target_ip": host_dns_target_ip,
            "homelab_app_lock_entry": app_lock_entry,
            "homelab_app_default_discovery_service": default_discovery_service,
            "homelab_docker_route_entries": docker_app_route_entries,
            "homelab_proxmox_host": proxmox_host,
            "homelab_proxmox_hostname": proxmox_hostname,
            "homelab_proxy_alias_records": proxy_alias_records,
            "homelab_resolve_route_hostname": resolve_hostname_template,
            "homelab_route_primary_url": route_primary_url,
            "homelab_service_alias_records": service_alias_records,
            "homelab_service_hostname": service_hostname,
            "homelab_service_hostnames": service_hostnames,
            "homelab_service_url": primary_service_url,
            "homelab_service_urls": service_urls,
            "homelab_unprivileged_mount_hosts": unprivileged_mount_hosts,
            "homelab_zfs_datasets": zfs_datasets_from_mounts,
            "homelab_bind_mount_ownership": bind_mount_ownership,
            "homelab_package_app_spec": package_app_spec,
            "homelab_package_hosts": package_hosts,
            "homelab_package_values": load_package_values,
            "homelab_pocket_id_oidc_clients": pocket_id_oidc_clients,
        }

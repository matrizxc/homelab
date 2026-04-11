from __future__ import annotations

import os
import sys

PLUGIN_ANSIBLE_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if PLUGIN_ANSIBLE_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ANSIBLE_ROOT)

from infrastructure_helpers import (  # noqa: E402
    homepage_bookmarks,
    host_config,
    host_mount_path,
    host_mount_paths,
    host_mounts,
    host_service,
    hostname_for_ip,
    host_dns_target_ip,
    primary_service_url,
    service_alias_records,
    service_hostname,
    service_hostnames,
    service_urls,
)


class FilterModule:
    def filters(self) -> dict[str, object]:
        return {
            "homelab_homepage_bookmarks": homepage_bookmarks,
            "homelab_host": host_config,
            "homelab_host_mount_path": host_mount_path,
            "homelab_host_mount_paths": host_mount_paths,
            "homelab_host_mounts": host_mounts,
            "homelab_host_service": host_service,
            "homelab_hostname_for_ip": hostname_for_ip,
            "homelab_host_dns_target_ip": host_dns_target_ip,
            "homelab_service_alias_records": service_alias_records,
            "homelab_service_hostname": service_hostname,
            "homelab_service_hostnames": service_hostnames,
            "homelab_service_url": primary_service_url,
            "homelab_service_urls": service_urls,
        }

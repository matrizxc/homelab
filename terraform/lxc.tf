# =============================================================================
# LXC Containers (driven by infrastructure.yml)
# =============================================================================

locals {
  lxc_hosts = {
    for hostname, host in local.infrastructure.hosts :
    hostname => host
    if try(host.vmid, null) != null
    # Deliberate: DHCP guests (for example tailscale) are treated as
    # externally managed and are excluded from OpenTofu lifecycle.
    && try(lower(tostring(host.ip)), "") != "dhcp"
    && try(lower(tostring(host.group)), "") != "proxmox_host"
    && try(lower(tostring(try(host.guest_type, "lxc"))), "lxc") != "vm"
  }

  default_dns_servers = try([local.infrastructure.dns_server, "1.1.1.1"], ["1.1.1.1"])
}

# Preserve existing state addresses when migrating from per-container resources.
moved {
  from = proxmox_virtual_environment_container.samba
  to   = proxmox_virtual_environment_container.lxc["samba"]
}

moved {
  from = proxmox_virtual_environment_container.opencloud
  to   = proxmox_virtual_environment_container.lxc["opencloud"]
}

moved {
  from = proxmox_virtual_environment_container.immich
  to   = proxmox_virtual_environment_container.lxc["immich"]
}

moved {
  from = proxmox_virtual_environment_container.garage
  to   = proxmox_virtual_environment_container.lxc["garage"]
}

moved {
  from = proxmox_virtual_environment_container.infra
  to   = proxmox_virtual_environment_container.lxc["infra"]
}

moved {
  from = proxmox_virtual_environment_container.lxc["bifrost"]
  to   = proxmox_virtual_environment_container.lxc["ai"]
}

moved {
  from = proxmox_virtual_environment_container.lxc["tailscale-migrate"]
  to   = proxmox_virtual_environment_container.lxc["proxmox-tailscale"]
}

resource "proxmox_virtual_environment_container" "lxc" {
  for_each = local.lxc_hosts

  node_name   = var.node_name
  vm_id       = each.value.vmid
  description = try(each.value.description, "Managed by OpenTofu")
  tags        = try([for tag in each.value.tags : tostring(tag)], [])

  unprivileged  = !try(each.value.privileged, false)
  start_on_boot = try(each.value.start_on_boot, true)

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = try(each.value.datastore, "tank-fast")
    size         = try(each.value.disk, "4G")
  }

  cpu {
    cores = try(each.value.cores, 1)
  }

  memory {
    dedicated = try(each.value.ram, 512)
    swap = try(
      each.value.swap,
      min(1024, max(256, floor(try(each.value.ram, 512) / 2)))
    )
  }

  network_interface {
    name   = try(each.value.interface_name, "eth0")
    bridge = try(each.value.bridge, "vmbr0")
  }

  initialization {
    hostname = each.key

    ip_config {
      ipv4 {
        address = "${each.value.ip}/${try(split("/", tostring(try(each.value.subnet, local.infrastructure.subnet)))[1], "24")}"
        gateway = try(each.value.gateway, local.infrastructure.gateway, null)
      }
    }

    dns {
      servers = try(
        each.value.dns_servers,
        local.default_dns_servers
      )
    }
  }

  dynamic "mount_point" {
    for_each = try(each.value.mounts, [])
    content {
      volume = try(mount_point.value.host, "")
      path   = try(mount_point.value.lxc, "")
    }
  }

  features {
    nesting = try(each.value.nesting, true)
  }

  lifecycle {
    prevent_destroy = true
    ignore_changes = [
      operating_system[0].template_file_id,
    ]
  }
}

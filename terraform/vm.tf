# =============================================================================
# Virtual Machines (driven by infrastructure.yml)
# =============================================================================

locals {
  vm_hosts = {
    for hostname, host in local.infrastructure.hosts :
    hostname => host
    if try(host.vmid, null) != null
    && try(lower(tostring(host.ip)), "") != "dhcp"
    && try(lower(tostring(host.group)), "") != "proxmox_host"
    && try(lower(tostring(try(host.guest_type, "lxc"))), "lxc") == "vm"
  }
}

resource "proxmox_virtual_environment_vm" "vm" {
  for_each = local.vm_hosts

  name        = each.key
  description = try(each.value.description, "Managed by OpenTofu")
  tags        = try([for tag in each.value.tags : tostring(tag)], [])

  node_name = var.node_name
  vm_id     = each.value.vmid

  on_boot = try(each.value.start_on_boot, true)
  bios    = try(each.value.bios, "ovmf")
  machine = try(each.value.machine, "q35")

  dynamic "efi_disk" {
    for_each = lower(try(each.value.bios, "ovmf")) == "ovmf" ? [1] : []

    content {
      datastore_id      = try(each.value.datastore, "tank-fast")
      pre_enrolled_keys = false
      type              = "4m"
    }
  }

  clone {
    vm_id = each.value.template_vmid
    full  = true
  }

  cpu {
    cores = try(each.value.cores, 2)
    type  = try(each.value.cpu_type, "x86-64-v2-AES")
  }

  memory {
    dedicated = try(each.value.ram, 2048)
    floating  = try(each.value.ram, 2048)
  }

  disk {
    datastore_id = try(each.value.datastore, "tank-fast")
    interface    = try(each.value.disk_interface, "virtio0")
    size         = try(each.value.disk, 32)
    discard      = "on"
    iothread     = true
  }

  network_device {
    bridge = try(each.value.bridge, "vmbr0")
    model  = "virtio"
  }

  operating_system {
    type = "l26"
  }

  scsi_hardware = "virtio-scsi-single"

  serial_device {}

  vga {
    type = "serial0"
  }

  agent {
    enabled = true
    trim    = true

    wait_for_ip {
      ipv4 = true
    }
  }

  initialization {
    datastore_id = try(each.value.cloud_init_datastore, try(each.value.datastore, "tank-fast"))

    ip_config {
      ipv4 {
        address = "${each.value.ip}/${split("/", tostring(try(each.value.subnet, local.infrastructure.subnet)))[1]}"
        gateway = tostring(try(each.value.gateway, local.infrastructure.gateway))
      }
    }

    dns {
      servers = try(
        each.value.dns_servers,
        [local.infrastructure.dns_server, "1.1.1.1"]
      )
    }

    user_account {
      username = try(each.value.cloud_init_user, "coder")
      keys = [
        trimspace(file(pathexpand(var.ssh_public_key_path)))
      ]
    }
  }

  lifecycle {
    precondition {
      condition     = fileexists(pathexpand(var.ssh_public_key_path))
      error_message = "SSH public key not found at ${var.ssh_public_key_path}"
    }
  }
}

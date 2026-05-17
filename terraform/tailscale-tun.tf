# TUN device passthrough for Tailscale subnet router
# Tailscale needs /dev/net/tun to create its VPN interface.
# This is added to the LXC config file on the Proxmox host after container creation.

locals {
  _tun_infrastructure = yamldecode(file(
    var.infrastructure_spec_path != "" ? var.infrastructure_spec_path : "${path.module}/../infrastructure.yml"
  ))

  # Optional break-glass fallback router.
  # This stays no-op unless infrastructure.yml explicitly declares
  # proxmox-tailscale as a managed LXC host.
  _tun_secondary_lxc_hosts = {
    for name, host in local._tun_infrastructure.hosts : name => host
    if name == "proxmox-tailscale"
    && try(lower(tostring(host.group)), "") != "proxmox_host"
    && try(lower(tostring(try(host.guest_type, "lxc"))), "lxc") == "lxc"
    && try(host.vmid, null) != null
  }

  _tun_proxmox_hostname = try(keys({
    for name, host in local._tun_infrastructure.hosts : name => host
    if host.group == "proxmox_host"
  })[0], "")

  _tun_proxmox_ip = try(local._tun_infrastructure.hosts.pve.ip, "")

  # Derive Proxmox host exactly as the provider endpoint is computed in main.tf
  _tun_proxmox_endpoint = (
    var.proxmox_endpoint != "" ? var.proxmox_endpoint :
    var.public_domain != "" ? "https://${local._tun_proxmox_hostname}.${var.public_domain}" :
    local._tun_proxmox_ip != "" ? "https://${local._tun_proxmox_ip}:8006" :
    ""
  )

  _tun_proxmox_host = regex("https?://([^/:]+)", local._tun_proxmox_endpoint)[0]
}

resource "terraform_data" "tailscale_tun" {
  triggers_replace = [
    proxmox_virtual_environment_container.lxc["tailscale"].id
  ]

  connection {
    type     = "ssh"
    user     = "root"
    host     = local._tun_proxmox_host
    password = var.proxmox_password
    timeout  = "30s"
  }

  provisioner "remote-exec" {
    inline = [
      # Idempotent: only add lines if not already present
      "grep -q 'lxc.cgroup2.devices.allow: c 10:200 rwm' /etc/pve/lxc/100.conf || echo 'lxc.cgroup2.devices.allow: c 10:200 rwm' >> /etc/pve/lxc/100.conf",
      "grep -q 'lxc.mount.entry: /dev/net/tun' /etc/pve/lxc/100.conf || echo 'lxc.mount.entry: /dev/net/tun dev/net/tun none bind,create=file' >> /etc/pve/lxc/100.conf",
      # Reboot container so kernel picks up the new device rules
      "pct reboot 100 || true"
    ]
  }
}

resource "terraform_data" "tailscale_tun_migrate" {
  for_each = local._tun_secondary_lxc_hosts

  triggers_replace = [
    proxmox_virtual_environment_container.lxc[each.key].id
  ]

  connection {
    type     = "ssh"
    user     = "root"
    host     = local._tun_proxmox_host
    password = var.proxmox_password
    timeout  = "30s"
  }

  provisioner "remote-exec" {
    inline = [
      # Idempotent: only add lines if not already present
      "grep -q 'lxc.cgroup2.devices.allow: c 10:200 rwm' /etc/pve/lxc/${each.value.vmid}.conf || echo 'lxc.cgroup2.devices.allow: c 10:200 rwm' >> /etc/pve/lxc/${each.value.vmid}.conf",
      "grep -q 'lxc.mount.entry: /dev/net/tun' /etc/pve/lxc/${each.value.vmid}.conf || echo 'lxc.mount.entry: /dev/net/tun dev/net/tun none bind,create=file' >> /etc/pve/lxc/${each.value.vmid}.conf",
      # Reboot migration container so kernel picks up the new device rules
      "pct reboot ${each.value.vmid} || true"
    ]
  }
}

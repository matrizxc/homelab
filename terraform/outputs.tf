locals {
  lxc_ips = {
    for hostname, container in proxmox_virtual_environment_container.lxc :
    hostname => split("/", container.initialization[0].ip_config[0].ipv4[0].address)[0]
  }

  lxc_vmids = {
    for hostname, container in proxmox_virtual_environment_container.lxc :
    hostname => container.vm_id
  }

  vm_ips = {
    for hostname, vm in proxmox_virtual_environment_vm.vm :
    hostname => split("/", vm.initialization[0].ip_config[0].ipv4[0].address)[0]
  }

  vm_vmids = {
    for hostname, vm in proxmox_virtual_environment_vm.vm :
    hostname => vm.vm_id
  }
}

output "lxc_ips" {
  description = "LXC IP addresses keyed by hostname"
  value       = local.lxc_ips
}

output "lxc_vmids" {
  description = "LXC VMIDs keyed by hostname"
  value       = local.lxc_vmids
}

output "vm_ips" {
  description = "VM IP addresses keyed by hostname"
  value       = local.vm_ips
}

output "vm_vmids" {
  description = "VM VMIDs keyed by hostname"
  value       = local.vm_vmids
}

# Backward-compatible outputs
output "samba_ip" {
  description = "Samba LXC IP address"
  value       = try(local.lxc_ips.samba, null)
}

output "opencloud_ip" {
  description = "OpenCloud LXC IP address"
  value       = try(local.lxc_ips.opencloud, null)
}

output "immich_ip" {
  description = "Immich LXC IP address"
  value       = try(local.lxc_ips.immich, null)
}

output "garage_ip" {
  description = "Garage S3 LXC IP address"
  value       = try(local.lxc_ips.garage, null)
}

output "infra_ip" {
  description = "Infrastructure LXC IP address"
  value       = try(local.lxc_ips.infra, null)
}

output "samba_vmid" {
  description = "Samba LXC VMID"
  value       = try(local.lxc_vmids.samba, null)
}

output "opencloud_vmid" {
  description = "OpenCloud LXC VMID"
  value       = try(local.lxc_vmids.opencloud, null)
}

output "immich_vmid" {
  description = "Immich LXC VMID"
  value       = try(local.lxc_vmids.immich, null)
}

output "garage_vmid" {
  description = "Garage S3 LXC VMID"
  value       = try(local.lxc_vmids.garage, null)
}

output "infra_vmid" {
  description = "Infrastructure LXC VMID"
  value       = try(local.lxc_vmids.infra, null)
}

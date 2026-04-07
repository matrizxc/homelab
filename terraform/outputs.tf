output "samba_ip" {
  description = "Samba LXC IP address"
  value       = split("/", proxmox_virtual_environment_container.samba.initialization[0].ip_config[0].ipv4[0].address)[0]
}

output "opencloud_ip" {
  description = "OpenCloud LXC IP address"
  value       = split("/", proxmox_virtual_environment_container.opencloud.initialization[0].ip_config[0].ipv4[0].address)[0]
}

output "immich_ip" {
  description = "Immich LXC IP address"
  value       = split("/", proxmox_virtual_environment_container.immich.initialization[0].ip_config[0].ipv4[0].address)[0]
}

output "garage_ip" {
  description = "Garage S3 LXC IP address"
  value       = split("/", proxmox_virtual_environment_container.garage.initialization[0].ip_config[0].ipv4[0].address)[0]
}

output "samba_vmid" {
  description = "Samba LXC VMID"
  value       = proxmox_virtual_environment_container.samba.vm_id
}

output "opencloud_vmid" {
  description = "OpenCloud LXC VMID"
  value       = proxmox_virtual_environment_container.opencloud.vm_id
}

output "immich_vmid" {
  description = "Immich LXC VMID"
  value       = proxmox_virtual_environment_container.immich.vm_id
}

output "garage_vmid" {
  description = "Garage S3 LXC VMID"
  value       = proxmox_virtual_environment_container.garage.vm_id
}

output "infra_ip" {
  description = "Infrastructure LXC IP address"
  value       = split("/", proxmox_virtual_environment_container.infra.initialization[0].ip_config[0].ipv4[0].address)[0]
}

output "infra_vmid" {
  description = "Infrastructure LXC VMID"
  value       = proxmox_virtual_environment_container.infra.vm_id
}


variable "proxmox_endpoint" {
  description = "Proxmox API endpoint"
  type        = string
  default     = "https://192.168.1.100:8006"
}

variable "proxmox_password" {
  description = "Proxmox root password"
  type        = string
  sensitive   = true
}

variable "node_name" {
  description = "Proxmox node name"
  type        = string
  default     = "pve"
}

variable "ssh_public_key_path" {
  description = "Path to SSH public key for VM cloud-init user"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

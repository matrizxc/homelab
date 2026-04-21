variable "public_domain" {
  description = "Public domain for Traefik-routed services (e.g. example.com). When set, the Proxmox endpoint defaults to https://pve.<public_domain> for valid TLS."
  type        = string
  default     = ""
}

variable "proxmox_endpoint" {
  description = "Override the Proxmox API endpoint. If empty, defaults to https://pve.<public_domain>."
  type        = string
  default     = ""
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

variable "infrastructure_spec_path" {
  description = "Path to the infrastructure.yml spec file. If empty, defaults to ../infrastructure.yml relative to the Terraform module."
  type        = string
  default     = ""
}

variable "ssh_public_key_path" {
  description = "Path to SSH public key for VM cloud-init user"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

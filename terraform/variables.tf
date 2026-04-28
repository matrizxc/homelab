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

  validation {
    condition     = length(var.proxmox_password) > 0
    error_message = "proxmox_password must not be empty."
  }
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

  validation {
    condition     = fileexists(pathexpand(var.ssh_public_key_path))
    error_message = "SSH public key not found at ${var.ssh_public_key_path}."
  }
}

variable "vault_addr" {
  description = "HashiCorp Vault address. If empty, defaults to http://192.168.1.120:8200"
  type        = string
  default     = ""
}

variable "vault_token" {
  description = "HashiCorp Vault token for Terraform provider"
  type        = string
  sensitive   = true
  default     = ""
}

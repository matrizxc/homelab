terraform {
  required_version = ">= 1.6.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = ">= 0.70.0"
    }
    vault = {
      source  = "hashicorp/vault"
      version = ">= 4.0.0"
    }
  }
}

# =============================================================================
# Single source of truth — infrastructure.yml
# =============================================================================
# Guest resources in lxc.tf and vm.tf are generated directly from this data.
# Add/update host VMIDs, IPs, resources, mounts, tags, and service metadata here.
locals {
  infrastructure = yamldecode(file(
    var.infrastructure_spec_path != "" ? var.infrastructure_spec_path : "${path.module}/../infrastructure.yml"
  ))

  proxmox_hosts = {
    for name, host in local.infrastructure.hosts : name => host
    if host.group == "proxmox_host"
  }
  proxmox_hostname = try(keys(local.proxmox_hosts)[0], "")
  proxmox_ip       = try(local.infrastructure.hosts.pve.ip, "")

  proxmox_endpoint = (
    var.proxmox_endpoint != "" ? var.proxmox_endpoint :
    var.public_domain != "" ? "https://${local.proxmox_hostname}.${var.public_domain}" :
    local.proxmox_ip != "" ? "https://${local.proxmox_ip}:8006" :
    ""
  )
}

resource "terraform_data" "proxmox_host_validation" {
  lifecycle {
    precondition {
      condition     = length(local.proxmox_hosts) == 1
      error_message = "infrastructure.yml must declare exactly one proxmox_host entry."
    }
  }
}

provider "proxmox" {
  endpoint = local.proxmox_endpoint
  insecure = can(regex("^https://\\d+\\.\\d+\\.\\d+\\.\\d+", local.proxmox_endpoint))
  username = "root@pam"
  password = var.proxmox_password
  # TLS is validated — use Traefik-routed domain endpoint for valid certs.
  # To bypass during bootstrapping, set TF_VAR_proxmox_endpoint explicitly.

  ssh {
    agent    = true
    username = "root"
  }
}

provider "vault" {
  address = var.vault_addr != "" ? var.vault_addr : "http://192.168.1.120:8200"
  token   = var.vault_token
}

# Download Debian 13 template
resource "proxmox_download_file" "debian_13" {
  content_type = "vztmpl"
  datastore_id = "local"
  node_name    = var.node_name
  url          = "http://download.proxmox.com/images/system/debian-13-standard_13.1-2_amd64.tar.zst"
}

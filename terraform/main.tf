terraform {
  required_version = ">= 1.6.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = ">= 0.70.0"
    }
  }
}

provider "proxmox" {
  endpoint = var.proxmox_endpoint
  username = "root@pam"
  password = var.proxmox_password
  insecure = true # Self-signed cert

  ssh {
    agent    = true
    username = "root"
  }
}

# =============================================================================
# Single source of truth — infrastructure.yml
# =============================================================================
# Guest resources in lxc.tf and vm.tf are generated directly from this data.
# Add/update host VMIDs, IPs, resources, mounts, tags, and service metadata here.
locals {
  infrastructure = yamldecode(file("${path.module}/../infrastructure.yml"))
}

# Download Debian 13 template
resource "proxmox_download_file" "debian_13" {
  content_type = "vztmpl"
  datastore_id = "local"
  node_name    = var.node_name
  url          = "http://download.proxmox.com/images/system/debian-13-standard_13.1-2_amd64.tar.zst"
}

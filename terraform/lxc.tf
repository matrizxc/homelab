# =============================================================================
# LXC Containers
# =============================================================================

# --- Samba File Server ---
resource "proxmox_virtual_environment_container" "samba" {
  node_name   = var.node_name
  vm_id       = 110
  description = "Samba file server with shadow_copy2 + ZFS snapshots"
  tags        = ["nas", "samba"]

  unprivileged = true
  start_on_boot = true

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = "tank-fast"
    size         = 4
  }

  cpu {
    cores = 1
  }

  memory {
    dedicated = 512
    swap      = 256
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  initialization {
    hostname = "samba"

    ip_config {
      ipv4 {
        address = "192.168.1.110/24"
        gateway = var.gateway
      }
    }

    dns {
      servers = ["192.168.1.120", "1.1.1.1"]
    }
  }

  # Bind mounts — requires root@pam auth (not API token)
  mount_point {
    volume = "/mnt/tank-nvme/files"
    path   = "/data/files"
  }

  mount_point {
    volume = "/mnt/tank-nvme/media"
    path   = "/data/media"
  }

  features {
    nesting = true
  }
}

# --- OpenCloud ---
resource "proxmox_virtual_environment_container" "opencloud" {
  node_name   = var.node_name
  vm_id       = 111
  description = "OpenCloud file sync server (oCIS fork)"
  tags        = ["nas", "opencloud"]

  unprivileged = true
  start_on_boot = true

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = "tank-fast"
    size         = 8
  }

  cpu {
    cores = 2
  }

  memory {
    dedicated = 1024
    swap      = 512
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  initialization {
    hostname = "opencloud"

    ip_config {
      ipv4 {
        address = "192.168.1.111/24"
        gateway = var.gateway
      }
    }

    dns {
      servers = ["192.168.1.120", "1.1.1.1"]
    }
  }

  mount_point {
    volume = "/mnt/tank-nvme/opencloud"
    path   = "/data/opencloud"
  }

  # Shared media directory (read-only view for now — Syncthing/S3Drive uploads here)
  mount_point {
    volume = "/mnt/tank-nvme/media"
    path   = "/data/media"
  }

  features {
    nesting = true
  }
}

# --- Immich ---
# NOTE: Docker inside LXC requires privileged mode or keyctl apparmor workaround.
# Using privileged here because Immich needs Docker + nested containers.
resource "proxmox_virtual_environment_container" "immich" {
  node_name   = var.node_name
  vm_id       = 112
  description = "Immich photo management (Google Photos replacement)"
  tags        = ["media", "immich"]

  unprivileged = false
  start_on_boot = true

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = "tank-fast"
    size         = 16
  }

  cpu {
    cores = 4
  }

  memory {
    dedicated = 4096
    swap      = 1024
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  initialization {
    hostname = "immich"

    ip_config {
      ipv4 {
        address = "192.168.1.112/24"
        gateway = var.gateway
      }
    }

    dns {
      servers = ["192.168.1.120", "1.1.1.1"]
    }
  }

  mount_point {
    volume = "/mnt/tank-nvme/immich"
    path   = "/data/immich"
  }

  # Shared media directory (Immich external library RW — scans for photos/videos)
  mount_point {
    volume = "/mnt/tank-nvme/media"
    path   = "/data/media"
  }

  features {
    nesting = true
  }
}

# --- Garage (S3-compatible storage) ---
resource "proxmox_virtual_environment_container" "garage" {
  node_name   = var.node_name
  vm_id       = 113
  description = "Garage S3-compatible object storage"
  tags        = ["nas", "s3", "garage"]

  unprivileged = true
  start_on_boot = true

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = "tank-fast"
    size         = 4
  }

  cpu {
    cores = 1
  }

  memory {
    dedicated = 256
    swap      = 256
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  initialization {
    hostname = "garage"

    ip_config {
      ipv4 {
        address = "192.168.1.114/24"
        gateway = var.gateway
      }
    }

    dns {
      servers = ["192.168.1.120", "1.1.1.1"]
    }
  }

  mount_point {
    volume = "/mnt/tank-nvme/garage"
    path   = "/data/garage"
  }

  features {
    nesting = true
  }
}

# --- Infrastructure (DNS + Dashboard) ---
# Technitium DNS + Homepage dashboard via Docker Compose
# Privileged LXC required for Docker
resource "proxmox_virtual_environment_container" "infra" {
  node_name   = var.node_name
  vm_id       = 120
  description = "Infrastructure services — Technitium DNS + Homepage dashboard"
  tags        = ["infra", "dns", "dashboard"]

  unprivileged = false
  start_on_boot = true

  operating_system {
    template_file_id = proxmox_download_file.debian_13.id
    type             = "debian"
  }

  disk {
    datastore_id = "tank-fast"
    size         = 4
  }

  cpu {
    cores = 2
  }

  memory {
    dedicated = 1024
    swap      = 512
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  initialization {
    hostname = "infra"

    ip_config {
      ipv4 {
        address = "192.168.1.120/24"
        gateway = var.gateway
      }
    }

    dns {
      servers = ["1.1.1.1", "8.8.8.8"]
    }
  }

  features {
    nesting = true
  }
}

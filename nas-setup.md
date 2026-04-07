# NAS Setup Guide: Samba LXC with ZFS Snapshots

*Last updated: 2026-04-05*

Debian 12 LXC + Samba + `shadow_copy2` (Windows "Previous Versions") + `sanoid` (automatic ZFS snapshots).
Based on 2026 r/Proxmox community consensus — simple, lightweight, no extra frameworks.

---

## 1. Download Debian 12 Template (on Proxmox host)

```bash
pveam update
pveam download local debian-12-standard_12.7-1_amd64.tar.zst
```

## 2. Create the LXC

```bash
pct create <VMID> local:vztmpl/debian-12-standard_12.7-1_amd64.tar.zst \
  --hostname samba \
  --storage tank-fast \
  --rootfs tank-fast:4 \
  --cores 1 \
  --memory 512 \
  --swap 256 \
  --net0 name=eth0,bridge=vmbr0,ip=192.168.1.120/24,gw=192.168.1.254 \
  --unprivileged 1 \
  --features nesting=1 \
  --onboot 1 \
  --timezone Asia/Singapore
```

## 3. Configure Bind Mounts (on Proxmox host)

Edit `/etc/pve/lxc/<VMID>.conf` and append:

```
# Bind mount ZFS datasets into the LXC
mp0: /mnt/tank-nvme/files,mp=/data/files
mp1: /mnt/tank-nvme/media,mp=/data/media
```

### UID/GID Mapping for Unprivileged LXC

In unprivileged LXCs, UIDs are offset by 100000.
- UID 1000 inside LXC → UID 101000 on the host
- Files on the host ZFS dataset must be owned by the mapped UID

On the Proxmox host, set ownership of the ZFS dataset directories:

```bash
# Match the Samba user UID inside LXC (e.g., 1000) + 100000 offset
chown -R 101000:101000 /mnt/tank-nvme/files
chown -R 101000:101000 /mnt/tank-nvme/media
```

## 4. Install Samba (inside LXC)

```bash
pct start <VMID>
pct enter <VMID>

apt update && apt upgrade -y
apt install -y samba
```

## 5. Create Samba User (inside LXC)

```bash
# Create system user for file ownership
useradd -u 1000 -M -s /usr/sbin/nologin nasuser
groupadd -g 1000 nasgroup 2>/dev/null
usermod -g nasgroup nasuser

# Set Samba password
smbpasswd -a nasuser
```

## 6. Configure Samba (inside LXC)

Edit `/etc/samba/smb.conf`:

```ini
[global]
    security = user
    map to guest = Never
    server role = standalone server
    server min protocol = SMB2_10
    server smb encrypt = desired

    # File permissions
    create mask = 0660
    force create mode = 0660
    directory mask = 0770
    force directory mode = 2770

[Files]
    path = /data/files
    valid users = nasuser
    force user = nasuser
    force group = nasgroup
    writeable = yes
    browseable = yes

    # ZFS snapshot integration (Windows "Previous Versions")
    vfs objects = shadow_copy2 catia
    shadow: snapdir = /data/files/.zfs/snapshot
    shadow: sort = desc
    shadow: format = autosnap_%Y-%m-%d_%H:%M:%S--daily
    shadow: localtime = no

[Media]
    path = /data/media
    valid users = nasuser
    force user = nasuser
    force group = nasgroup
    writeable = yes
    browseable = yes

    vfs objects = shadow_copy2 catia
    shadow: snapdir = /data/media/.zfs/snapshot
    shadow: sort = desc
    shadow: format = autosnap_%Y-%m-%d_%H:%M:%S--daily
    shadow: localtime = no
```

### Validate and restart:

```bash
testparm
systemctl restart smbd
systemctl enable smbd
```

## 7. Install Sanoid for ZFS Snapshot Automation (on Proxmox host)

Sanoid manages automatic ZFS snapshots. Install on the **host**, not the LXC.

```bash
apt install -y sanoid
```

Edit `/etc/sanoid/sanoid.conf`:

```ini
[tank-nvme/files]
    use_template = production
    recursive = no

[tank-nvme/media]
    use_template = production
    recursive = no

[tank-nvme/nextcloud]
    use_template = production
    recursive = no

[template_production]
    hourly = 24
    daily = 30
    weekly = 4
    monthly = 12
    yearly = 0
    autosnap = yes
    autoprune = yes
```

Enable the sanoid timer:

```bash
systemctl enable --now sanoid.timer
```

## 8. Verify shadow_copy2

After sanoid creates snapshots, Windows clients can right-click files → **Properties** → **Previous Versions** to see/restore old versions.

Note: The `shadow: format` in smb.conf must match sanoid's snapshot naming. Sanoid default format is `autosnap_YYYY-MM-DD_HH:MM:SS--{type}`. Adjust the `shadow: format` regex pattern if needed:

```ini
# Match sanoid's naming convention
shadow: format = autosnap_%Y-%m-%d_%H:%M:%S--
```

## 9. Connect from Clients

### Windows
- File Explorer → `\\192.168.1.120\Files` or `\\192.168.1.120\Media`
- Map Network Drive for persistent access

### macOS
- Finder → Go → Connect to Server → `smb://192.168.1.120/Files`

### Linux
```bash
# One-time mount
mount -t cifs //192.168.1.120/Files /mnt/nas -o username=nasuser

# Persistent (add to /etc/fstab)
//192.168.1.120/Files /mnt/nas cifs credentials=/etc/samba-creds,iocharset=utf8,nofail,x-systemd.automount 0 0
```

---

## Notes

- **Unprivileged LXC**: More secure. UID mapping (host = LXC + 100000) handles permissions.
- **shadow_copy2**: Native Samba VFS module — no extra tools needed beyond sanoid for snapshots.
- **ZFS .zfs/snapshot**: By default ZFS exposes snapshots at `<dataset>/.zfs/snapshot/`. This is what shadow_copy2 reads.
- **sanoid snapshot format**: Must match the `shadow: format` pattern in smb.conf for Previous Versions to work.

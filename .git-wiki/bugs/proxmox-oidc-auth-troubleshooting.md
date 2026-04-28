---
title: "Proxmox OIDC Auth Failure Troubleshooting Guide"
type: bug
status: active
updated_at: "2026-04-21"
resolved_at: "2026-04-21"
page_id: troubleshooting-proxmox-oidc-auth
source_paths: ["ansible/roles/proxmox-host/tasks/main.yml"]
related:
  - page: features/proxmox-host.md
    relation: affects
  - page: concepts/pocket-id-oidc.md
    relation: affects
  - page: bugs/traefik-proxmox-tls-backend.md
    relation: related
tags: [proxmox, oidc, pocket-id, authentication, troubleshooting]
quality_score: "0.68"
---

# Proxmox OIDC Auth Failure Troubleshooting Guide

This page documents a complete troubleshooting session where Proxmox OIDC authentication via Pocket ID broke after a Proxmox IP change, revealing multiple underlying issues.

## Initial Symptom

After moving Proxmox from `192.168.1.100` to `192.168.1.234`:
- `https://pve.1110836.xyz` returned "Internal Server Error"
- Direct access to `https://192.168.1.234:8006` showed "Invalid callback URL"
- Could not authenticate via Pocket ID

## Root Causes Discovered (in order)

### 1. Printer Stole Proxmox IP via DHCP

A printer obtained `192.168.1.100` via DHCP, causing Proxmox to lose network connectivity.

**Fix:**
```bash
# Edit /etc/network/interfaces on Proxmox
sed -i 's/192.168.1.100/192.168.1.234/' /etc/network/interfaces
ifdown vmbr0 && ifup vmbr0
```

**Prevention:** Move Proxmox to a static IP outside the DHCP pool (e.g., `.234`).

---

### 2. LXCs Lost Bridge Attachment During Network Restart

When `vmbr0` was restarted, all `.1.x` LXC containers lost their bridge attachment.

**Symptom:**
```bash
bridge link show | grep veth100
# No "master vmbr0" shown
```

**Fix:**
```bash
pct stop 100 && pct start 100  # Tailscale
pct stop 110 && pct start 110  # Samba
pct stop 120 && pct start 120  # Infra/DNS
```

**Prevention:** Prefer `systemctl restart networking` over `ifdown/ifup` on bridges with running containers.

---

### 3. Tailscale Subnet Router Went Offline

Tailscale LXC (VMID 100) lost internet access, causing the subnet router to go offline. Remote devices could no longer reach `192.168.1.x`.

**Fix:**
```bash
pct exec 100 -- tailscale up --advertise-routes=192.168.1.0/24,192.168.2.0/24 --accept-dns=false --reset
```

---

### 4. Proxmox Certificate Contained Old IP

After IP change, Proxmox's HTTPS cert still had `192.168.1.100` in SANs, causing Traefik TLS verification to fail.

**Symptom:**
```
tls: failed to verify certificate: x509: certificate is valid for 127.0.0.1, ::1, 192.168.1.100, not 192.168.1.234
```

**Fix:**
```bash
# Update /etc/hosts first!
sed -i 's/192.168.1.100 pve/192.168.1.234 pve/' /etc/hosts
pvecm updatecerts --force
systemctl restart pveproxy
```

---

### 5. Traefik Didn't Trust Proxmox's Self-Signed CA

Traefik's backend TLS verification rejected Proxmox's internal CA.

**Symptom:**
```
certificate signed by unknown authority
```

**Fix:** Copy Proxmox CA to Traefik and configure `serversTransport`:
```bash
# From Proxmox
cat /etc/pve/pve-root-ca.pem

# Store in repo: ansible/roles/traefik/files/proxmox-ca.crt
# Deploy via Ansible role
```

**Traefik dynamic config:**
```yaml
http:
  services:
    svc-pve-proxmox-ui:
      loadBalancer:
        serversTransport: proxmox-ca
        servers:
          - url: "https://192.168.1.234:8006"
  serversTransports:
    proxmox-ca:
      rootCAs:
        - /etc/traefik/proxmox-ca.crt
```

**Critical:** In Traefik v3, `serversTransports` must be inside the `http` block, NOT at root level.

---

### 6. OIDC Realm Had Stale Configuration

After deleting the broken realm, the playbook recreated it but the drift detection didn't check `client-key` changes.

**Symptom:**
```
invalid client secret
```

**Root Cause:** `proxmox-host/tasks/main.yml` drift detection originally did not check `client-key`. This was fixed — drift detection now includes `client-key` in the comparison. However, the playbook still requires a full realm recreate if other non-updatable fields drift.

**Fix:** Regenerate secret in Pocket ID UI, update vault, then let the playbook update or recreate the realm:
```bash
# Step 1: In Pocket ID admin UI, go to OIDC Clients → Proxmox → Regenerate Secret
# Step 2: Copy the new secret

# Step 3: Update Ansible vault
ansible-vault edit ansible/group_vars/all/vault.yml
# Update: vault_proxmox_oidc_client_secret: "NEW_SECRET_HERE"

# Step 4: Delete old realm and recreate
pveum realm delete pocket-id
systemctl restart pveproxy

# Step 5: Run playbook
ansible-playbook -i inventory.yml site.yml --limit pve
```

**Important:** If `pveum realm modify` fails to update the secret in place, delete and recreate the realm.

---

### 7. Pocket ID Database Got Corrupted

Manual SQLite edits to fix the secret mismatch corrupted the Pocket ID database.

**Symptom:**
```
database disk image is malformed (11)
```

**Fix:**
```bash
# Stop Pocket ID
docker stop pocket-id

# Restore from clean backup (Apr 19 in this case)
cp /opt/pocket-id/data/pocket-id.db.bak-20260419155506 /opt/pocket-id/data/pocket-id.db
rm -f /opt/pocket-id/data/pocket-id.db-shm /opt/pocket-id/data/pocket-id.db-wal

# Restart
docker start pocket-id
```

**Critical Lesson:** Pocket ID stores client secrets as **bcrypt hashes** (`$2a$10$...`). You cannot directly insert plaintext secrets via SQLite. Always use Pocket ID's API/UI or restore from a clean backup.

---

## Complete Recovery Sequence

```bash
# Phase 1: Fix Proxmox network
sed -i 's/192.168.1.100/192.168.1.234/' /etc/network/interfaces
ifdown vmbr0 && ifup vmbr0

# Phase 2: Fix LXCs
pct stop 100 && pct start 100
pct stop 110 && pct start 110
pct stop 120 && pct start 120

# Phase 3: Fix Proxmox certificate
pvecm updatecerts --force
systemctl restart pveproxy

# Phase 4: Fix Tailscale
pct exec 100 -- tailscale up --advertise-routes=192.168.1.0/24,192.168.2.0/24 --accept-dns=false

# Phase 5: Fix Pocket ID DB (if corrupted)
docker stop pocket-id
cp /opt/pocket-id/data/pocket-id.db.bak-20260419155506 /opt/pocket-id/data/pocket-id.db
rm -f /opt/pocket-id/data/pocket-id.db-shm /opt/pocket-id/data/pocket-id.db-wal
docker start pocket-id

# Phase 6: Recreate OIDC realm
pveum realm delete pocket-id
systemctl restart pveproxy

# Phase 7: Run Ansible playbook (from management machine)
ansible-playbook -i inventory.yml site.yml --limit pve
```

---

## Final Resolution

After restoring the clean Pocket ID database from backup (which contained the original bcrypt-hashed secret), the working solution was:

1. **Restore Pocket ID DB** from the last known-good backup (Apr 19, 2026)
2. **Regenerate the client secret** via Pocket ID admin UI (OIDC Clients → Proxmox → Regenerate Secret)
3. **Update the Ansible vault** with the new secret
4. **Delete and recreate the Proxmox OIDC realm** via playbook
5. **Clear browser cache** to remove stale authorize URLs with old client IDs

**Key lesson:** Never manually edit Pocket ID's SQLite database for secrets. Always use the Pocket ID UI/API to regenerate secrets, then update the consuming service's configuration.

## Updating Other OIDC Clients After Pocket ID DB Restore

Restoring the Pocket ID database from backup resets **all client secrets** to their old bcrypt hashes. Any app using OIDC (Gitea, OpenCloud, Immich) will get "Invalid client secret" until updated.

### Generic Fix Workflow

1. **Regenerate secret** in Pocket ID UI for each affected client
2. **Update Ansible vault** with new secrets
3. **Run playbook** for the affected host:
   ```bash
   ansible-playbook -i inventory.yml site.yml --limit gitea
   ```

### When Gitea Init Fails to Update Existing Auth Source

If the `gitea-init` container prints:
```
Pocket ID auth source already exists, updating...
```

But login still fails with "Invalid client secret", the init script may not actually persist the update. Use Gitea CLI directly:

```bash
# Find the auth source ID
pct exec 115 -- docker exec gitea gitea admin auth list

# Update the secret directly
pct exec 115 -- docker exec gitea gitea admin auth update-oauth \
  --id 3 \
  --secret "NEW_SECRET_HERE"

# Restart Gitea
pct exec 115 -- docker restart gitea
```

**Note:** You cannot delete an auth source if users have already logged in with it. The `--secret` flag on `update-oauth` is the only way to fix the mismatch.

---

## Prevention Checklist

- [ ] Proxmox uses static IP outside DHCP pool
- [ ] Router has DHCP reservation for Proxmox (if possible)
- [ ] `/etc/hosts` on Proxmox maps `pve` to correct IP
- [ ] Traefik has Proxmox CA cert deployed
- [x] OIDC realm drift detection checks `client-key` (fixed in proxmox-host role)
- [ ] Pocket ID DB backups exist before any manual edits
- [ ] Never edit Pocket ID SQLite directly for secrets

---

## Key Insights

1. **Changing a hypervisor's IP is a cascading event** — it affects certs, DNS, routing, and all dependent services
2. **Pveproxy is fragile with OIDC** — any realm misconfiguration causes the entire web UI to 500
3. **Pocket ID secrets are bcrypt-hashed** — direct SQLite manipulation corrupts auth
4. **Always test the full chain** — Browser → Traefik → Proxmox → Pocket ID → back to Proxmox
5. **Keep DB backups** — The `.bak-*` files saved the day

---
title: "Traefik 500 Error When Proxying to Proxmox HTTPS Backend After IP Change"
type: bug
status: archived
updated_at: "2026-04-21"
resolved_at: "2026-04-21"
page_id: bug-traefik-proxmox-tls-backend
source_paths:
  - ansible/roles/traefik/templates/dynamic.yml.j2
  - ansible/roles/traefik/tasks/main.yml
  - ansible/roles/traefik/files/proxmox-ca.crt
related:
  - page: features/traefik-proxy.md
    relation: affects
  - page: features/proxmox-host.md
    relation: affects
tags: [traefik, tls, proxmox, certificate, backend]
quality_score: "0.68"
---

# Traefik 500 Error When Proxying to Proxmox HTTPS Backend After IP Change

## Symptom

Traefik returns HTTP 500 for `https://pve.<domain>/` with log error:

```
tls: failed to verify certificate: x509: certificate is valid for 127.0.0.1, ::1, 192.168.1.100, not 192.168.1.234
```

Or after regenerating the certificate:

```
tls: failed to verify certificate: x509: certificate signed by unknown authority
```

## Cause

When Proxmox's IP changes (e.g., moved from `192.168.1.100` to `192.168.1.234`), three things break the Traefik → Proxmox TLS connection:

1. **Proxmox certificate contains old IP in SANs**: Proxmox auto-generates its HTTPS certificate based on its resolved hostname. If `/etc/hosts` still maps `pve` to the old IP, `pvecm updatecerts` regenerates a cert with the stale IP.

2. **Traefik doesn't trust Proxmox's internal CA**: Proxmox uses a self-signed CA (`/etc/pve/pve-root-ca.pem`). Traefik, acting as a reverse proxy, validates backend certificates by default and rejects unknown CAs.

3. **Client-side cert (Cloudflare) is unrelated**: The browser → Traefik connection uses a valid Cloudflare certificate. The 500 occurs at the Traefik → Proxmox backend hop, which is a separate TLS connection.

## Additional Gotcha: Traefik v3 YAML Nesting

After fixing the CA trust, Traefik returned 404 with:

```
error building proxy: servers transport not found proxmox-ca@file
```

**Cause:** In Traefik v3, `serversTransports` must be nested inside the `http` block, not at the root level of the dynamic config.

**Incorrect (root level):**
```yaml
http:
  routers:
    ...
  services:
    ...

# WRONG - Traefik can't find this
serversTransports:
  proxmox-ca:
    rootCAs:
      - /etc/traefik/proxmox-ca.crt
```

**Correct (inside http):**
```yaml
http:
  routers:
    ...
  services:
    ...
  serversTransports:
    proxmox-ca:
      rootCAs:
        - /etc/traefik/proxmox-ca.crt
```

## Fix

### 1. Update `/etc/hosts` on Proxmox

Ensure the Proxmox hostname resolves to its current IP before regenerating certificates:

```bash
sed -i 's/192.168.1.100 pve/192.168.1.234 pve/' /etc/hosts
```

### 2. Regenerate Proxmox certificate

```bash
pvecm updatecerts --force
systemctl restart pveproxy
```

Verify the new cert contains the correct IP:

```bash
openssl x509 -in /etc/pve/nodes/pve/pve-ssl.pem -text -noout | grep "IP Address"
```

### 3. Copy Proxmox CA to Traefik

Fetch the CA certificate from Proxmox:

```bash
cat /etc/pve/pve-root-ca.pem
```

Store it in the repo at `ansible/roles/traefik/files/proxmox-ca.crt` so the Traefik role can deploy it.

### 4. Configure Traefik to trust the CA

In `ansible/roles/traefik/templates/dynamic.yml.j2`, define a custom `serversTransport`:

```yaml
serversTransports:
  proxmox-ca:
    rootCAs:
      - /etc/traefik/proxmox-ca.crt
```

Reference it for HTTPS backends:

```yaml
services:
  svc-pve-proxmox-ui:
    loadBalancer:
      passHostHeader: true
      serversTransport: proxmox-ca
      servers:
        - url: "https://192.168.1.234:8006"
```

### 5. Deploy the CA file

In `ansible/roles/traefik/tasks/main.yml`, copy the CA before deploying configs:

```yaml
- name: Deploy Proxmox CA certificate for backend TLS trust
  copy:
    src: proxmox-ca.crt
    dest: "{{ traefik_config_dir }}/proxmox-ca.crt"
    mode: "0644"
  notify: restart traefik
```

Run the playbook:

```bash
ansible-playbook -i inventory.yml site.yml --limit infra
```

## Prevention

- The `proxmox-host` role now copies the CA certificate and configures Traefik automatically.
- If you ever move Proxmox to a new IP, always update `/etc/hosts` first, then regenerate certs.

## Do Not Use `insecureSkipVerify`

While setting `insecureSkipVerify: true` on a serversTransport is a quick workaround, it disables ALL backend TLS verification. For a homelab with a single HTTPS backend, trusting the specific CA is cleaner and preserves security for other backends.

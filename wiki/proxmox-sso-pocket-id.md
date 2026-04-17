# Proxmox VE SSO with Pocket ID (OpenID Connect)

## Prerequisites

- Pocket ID running and accessible (e.g., `https://auth.1110836.xyz`)
- Proxmox VE host can resolve and reach the Pocket ID instance over HTTPS

## DNS Setup

PVE must use Technitium DNS (192.168.1.120) to resolve internal hostnames. Without this, DNS queries go to public resolvers which return Cloudflare IPs, causing 521 errors.

```bash
# Temporary fix (lost on reboot)
echo "nameserver 192.168.1.120" > /etc/resolv.conf

# Persistent fix — add to /etc/network/interfaces on vmbr0:
dns-nameservers 192.168.1.120
dns-search 1110836.xyz
```

Verify:
```bash
nslookup auth.1110836.xyz
# Should return 192.168.1.120

curl -s https://auth.1110836.xyz/.well-known/openid-configuration | head -1
# Should return JSON, not a 521
```

## Hostname

PVE's hostname determines the OIDC callback URL. Set it to the FQDN used to access the UI:

```bash
hostnamectl set-hostname pve.1110836.xyz
```

## Pocket ID Client Setup

1. Log into Pocket ID admin panel (`https://auth.1110836.xyz`)
2. Create a new OIDC Client:
   - **Name**: `Proxmox VE`
   - **Callback URL**: `https://pve.1110836.xyz` (just the base URL, no path)
   - Copy the **Client ID** and **Client Secret**

> **Important**: The callback URL is just the base URL (e.g., `https://pve.1110836.xyz`), NOT the full path like `https://pve.1110836.xyz/api2/extjs/openid-connect-auth`. Pocket ID handles the redirect path internally.

## Proxmox Realm Setup

```bash
pveum realm add pocket-id --type openid \
  --issuer-url https://auth.1110836.xyz \
  --client-id <CLIENT_ID> \
  --client-key <CLIENT_SECRET> \
  --username-claim username \
  --autocreate 1
```

Key flags:
- `--username-claim username` — uses Pocket ID username instead of random `sub` claim
- `--autocreate 1` — auto-creates PVE users on first SSO login

If realm already exists, delete first:
```bash
pveum realm delete pocket-id
```

## User Permissions

After first SSO login, assign permissions to the auto-created user:

```bash
# See created users
pveum user list

# Grant admin access
pveum acl modify / -user '<username>@pocket-id' -role Administrator
```

### Group-based Permissions (optional)

1. In Pocket ID, create groups (e.g., `Proxmox Users`, `Proxmox Admins`)
2. Assign users to groups
3. In Pocket ID, enable those groups for the Proxmox OIDC client under "Allowed User Groups"
4. Edit the PVE realm to add group mapping:
   ```bash
   pveum realm modify pocket-id --scopes "openid profile email groups" --groups-claim groups
   ```
5. Assign group permissions in PVE:
   ```bash
   pveum acl modify / -group 'Proxmox Admins@pocket-id' -role Administrator
   pveum acl modify / -group 'Proxmox Users@pocket-id' -role PVEAuditor
   ```

## Troubleshooting

### 521 Error
- **Cause**: PVE can't reach Pocket ID (usually DNS resolving to public/Cloudflare IPs)
- **Fix**: Ensure PVE uses Technitium DNS (`192.168.1.120`) in `/etc/resolv.conf`

### "Invalid callback URL"
- **Cause**: Redirect URI in Pocket ID doesn't match what Proxmox sends
- **Fix**: Set callback URL in Pocket ID to just the base URL (`https://pve.1110836.xyz`)

### "authentication failure (401)"
- **Cause**: Username claim mismatch or user not registered in Pocket ID
- **Fix**: Use `--username-claim username` and ensure the user exists in Pocket ID

### Realm config options
```bash
# View realm config
pveum realm list

# Delete and recreate
pveum realm delete pocket-id
pveum realm add pocket-id --type openid ...
```

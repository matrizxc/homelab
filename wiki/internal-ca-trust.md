# Internal CA Trust Guide

Traefik serves `.internal` endpoints with a wildcard cert (`*.internal`) issued by the private root CA `homelab-internal-ca`.

Browsers will keep showing TLS warnings until each client device trusts that root CA.

## 1) Export the CA certificate

Source file on the infra host:

- `/opt/traefik/config/certs/homelab-internal-ca.crt`

From your workstation:

```bash
scp -o ProxyJump=root@192.168.1.100 root@192.168.1.120:/opt/traefik/config/certs/homelab-internal-ca.crt ./homelab-internal-ca.crt
```

Optional sanity check:

```bash
openssl x509 -in ./homelab-internal-ca.crt -noout -subject -issuer -fingerprint -sha256
```

Expected pattern:

- `subject=CN = homelab-internal-ca`
- `issuer=CN = homelab-internal-ca`

## 2) Trust the CA on each client

### macOS

```bash
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain ./homelab-internal-ca.crt
```

Then fully restart browsers.

### Windows (PowerShell as Administrator)

```powershell
certutil -addstore -f "Root" .\homelab-internal-ca.crt
```

### Debian / Ubuntu

```bash
sudo cp ./homelab-internal-ca.crt /usr/local/share/ca-certificates/homelab-internal-ca.crt
sudo update-ca-certificates
```

### Fedora / RHEL / Rocky / Alma

```bash
sudo cp ./homelab-internal-ca.crt /etc/pki/ca-trust/source/anchors/homelab-internal-ca.crt
sudo update-ca-trust
```

### iOS / iPadOS

1. Send `homelab-internal-ca.crt` to the device (AirDrop, Files, or email).
2. Open the file and install the profile.
3. Enable trust at: `Settings -> General -> About -> Certificate Trust Settings`.

### Android

1. Copy `homelab-internal-ca.crt` to the device.
2. Install at: `Settings -> Security -> Encryption & credentials -> Install a certificate -> CA certificate`.

Note: many Android apps do not trust user-installed CAs by default, but browsers usually do.

## 3) Verify

From a trusted client:

```bash
curl -I https://home.internal
```

You should get a normal HTTP response without certificate errors.

Optional cert check:

```bash
openssl s_client -connect home.internal:443 -servername home.internal </dev/null 2>/dev/null | openssl x509 -noout -subject -issuer
```

Expected issuer:

- `issuer=CN = homelab-internal-ca`

## 4) Rotation notes

- If the internal CA is regenerated, all client devices must trust the new CA certificate.
- If only the wildcard leaf cert is renewed under the same CA, no client action is needed.

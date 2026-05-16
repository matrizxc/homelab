# Android Private DNS + Tailscale Access

This note documents the working remote-access path for Android phones that need both system-wide Private DNS and access to homelab service names under `1110836.xyz`.

## Problem

Android Private DNS (DoT) prefers its configured public resolver and does not behave like a normal Tailscale split-DNS client. When Private DNS is enabled, relying on Technitium or Tailscale DNS directly on the phone is brittle.

## Working Design

```text
Android phone
  -> Private DNS: AdGuard DNS (cloud)
  -> wildcard rewrite: *.1110836.xyz -> 192.168.1.120
  -> Tailscale connected
  -> subnet route reaches infra host
  -> Traefik routes by explicit Host(...) rules
```

The rewrite target `192.168.1.120` is the existing ingress host that runs Technitium and Traefik.

## AdGuard DNS Rule

Configured in the AdGuard DNS dashboard under the homelab server profile:

```text
||*.1110836.xyz^$dnsrewrite=192.168.1.120
```

This domain is reserved for homelab services, so the wildcard rewrite does not collide with unrelated public sites.

## Why This Is Safer Than Public AdGuard Home

- No public recursive DNS service is exposed from the homelab.
- DNS handling stays in AdGuard's infrastructure.
- The homelab only receives HTTPS traffic for names that already terminate on Traefik.
- Unknown hostnames still fail closed if Traefik has no matching router.

## Validated Behavior

Live checks on 2026-05-16:

- `home.1110836.xyz` -> `401` with redirect to `auth.1110836.xyz`
- `dns.1110836.xyz` -> `401` with redirect to `auth.1110836.xyz`
- `idontexist.1110836.xyz` -> `404`
- `home.internal` -> `200`
- `dns.internal` -> `200`

The public-name path is therefore protected by Traefik + Pocket ID. Internal `.internal` names remain directly reachable for trusted clients that trust the internal CA.

## Operational Notes

- Browser-level Secure DNS can bypass the Android system resolver; disable it when troubleshooting.
- Without Tailscale connected, DNS may still resolve `*.1110836.xyz` to `192.168.1.120`, but the phone will not be able to reach the homelab.
- The wildcard DNS rewrite does not create wildcard app exposure. Traefik still needs an explicit router for each service hostname.
- If internal `.internal` routes should also require auth, review the live Traefik deployment and route-lock output before changing user expectations.

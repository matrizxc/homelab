# Circles Proxy

## Status

Planned enhancement: expose Circles Proxy via Traefik with a public URL.

## Context

Circles Proxy currently runs on the `ai` host as a git-sourced Docker package with no Traefik labels. It communicates over the internal `ai-shared` Docker network and is consumed by Bifrost at `http://circles-proxy:4141`.

## Next Steps

1. Convert `packages/apps/circles-proxy` from `source.type: git` to `source.type: homelab_template`.
2. Create `packages/apps/circles-proxy/compose.yml.j2` based on the upstream compose with added Traefik labels:
   ```yaml
   labels:
     - traefik.enable=true
     - traefik.http.routers.circles.rule=Host(`circles.${PUBLIC_DOMAIN}`)
     - traefik.http.routers.circles.entrypoints=websecure
     - traefik.http.routers.circles.tls=true
     - traefik.http.services.circles.loadbalancer.server.port=4141
   ```
3. Ensure the `ai-shared` network attachment is preserved.
4. Bifrost internal routing to `http://circles-proxy:4141` should remain unchanged.

## Target URL

`https://circles.1110836.xyz`

## Notes

- Circles Proxy has `sso.mode: none` in its package metadata; if exposed publicly, consider adding forward-auth via Traefik middleware or native Pocket ID support.
- Secrets (`circles_local_api_keys`, `circles_session_cookie`, `circles_refresh_cookie`) are already declared in `package.yml`.

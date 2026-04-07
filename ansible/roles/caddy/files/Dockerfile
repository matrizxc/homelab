# Caddy with Cloudflare DNS plugin for DNS-01 challenge
FROM caddy:2-builder AS builder

RUN xcaddy build \
    --with github.com/caddy-dns/cloudflare \
    --with github.com/caddyserver/caddy/v2/modules/standard

FROM caddy:2

COPY --from=builder /usr/bin/caddy /usr/bin/caddy

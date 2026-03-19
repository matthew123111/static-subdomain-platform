FROM caddy:2-builder-alpine AS builder

RUN xcaddy build \
    --with github.com/caddy-dns/cloudflare

FROM caddy:2.9.1-alpine

COPY --from=builder /usr/bin/caddy /usr/bin/caddy
COPY entrypoint.sh /usr/local/bin/render-caddyfile

RUN apk add --no-cache python3 \
    && chmod +x /usr/local/bin/render-caddyfile

ENTRYPOINT ["/bin/sh", "-c", "/usr/local/bin/render-caddyfile && exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile"]

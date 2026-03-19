# Cloudflare Setup

Cloudflare is optional. If your domain is already on Cloudflare, you can use it in two different ways.

## Option 1: DNS-only Cloudflare

This is the simplest path if you do not want Cloudflare proxy features.

Create these DNS records in Cloudflare and leave them as DNS-only:

- `manage` A record -> your server IP
- `pages` A record -> your server IP
- `* .pages` A record -> your server IP

In the Cloudflare UI, that means:

- gray cloud, not orange cloud
- no Cloudflare caching or proxying required

Then choose one of these TLS modes in `.env`:

- `TLS_MODE=file`
- `TLS_MODE=http`
- `TLS_MODE=internal` for testing only

This mode uses Cloudflare only as DNS hosting.

## Option 2: Cloudflare DNS challenge with Caddy

If you want Caddy to request certificates through Cloudflare DNS:

1. Create a Cloudflare API token with DNS edit access for the target zone.
2. Set:

   ```env
   ENABLE_CLOUDFLARE_MODE=true
   ENABLE_GENERIC_DNS_MODE=false
   TLS_MODE=cloudflare
   ACME_EMAIL=you@example.com
   CLOUDFLARE_API_TOKEN=your-token
   ```

3. Start the stack with:

   ```bash
   docker compose up -d --build
   ```

The included Caddy image already contains the Cloudflare DNS plugin.

## Important

If you do not want to use Cloudflare beyond DNS hosting for `beanscool.com`, keep the Cloudflare records DNS-only and do not enable `TLS_MODE=cloudflare`.

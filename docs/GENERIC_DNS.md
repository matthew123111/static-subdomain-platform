# Generic DNS Setup

This repo does not require Cloudflare.

Any DNS provider that supports normal records plus wildcard DNS can work.

## Required records

Assuming:

- `PANEL_DOMAIN=manage.example.com`
- `SITES_DOMAIN=pages.example.com`

Create:

- `manage` -> A or AAAA record to your server
- `pages` -> A or AAAA record to your server
- `*.pages` -> wildcard A or AAAA record to your server

## TLS choices

### 1. Manual certificate files

Use this when your DNS provider does not have a supported automated Caddy DNS plugin.

Set:

```env
ENABLE_GENERIC_DNS_MODE=true
TLS_MODE=file
PANEL_TLS_CERT_FILE=/certs/panel.crt
PANEL_TLS_KEY_FILE=/certs/panel.key
SITES_TLS_CERT_FILE=/certs/sites.crt
SITES_TLS_KEY_FILE=/certs/sites.key
```

Mount the certificate files in `./caddy/certs/`.

This is the most generic production option.

### 2. Upstream TLS termination

If another reverse proxy already handles certificates:

```env
ENABLE_GENERIC_DNS_MODE=true
TLS_MODE=http
```

Then terminate TLS upstream and proxy plain HTTP to the Caddy container.

### 3. Internal Caddy CA

For local or LAN testing only:

```env
ENABLE_GENERIC_DNS_MODE=true
TLS_MODE=internal
```

This is useful before going public.

## Wildcard certificate note

Wildcard HTTPS for `*.pages.example.com` usually requires DNS-based certificate validation. That is not specific to Cloudflare or Caddy. If your provider does not support automated DNS challenge with your chosen tooling, use manual wildcard certificate files.

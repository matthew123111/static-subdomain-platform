# Setup

## Requirements

- Docker
- Docker Compose
- A public IP or reverse proxy path to the host
- DNS control for your domain

## 1. Choose your domains

Example layout:

- `BASE_DOMAIN=beanscool.com`
- `PANEL_DOMAIN=manage.beanscool.com`
- `SITES_DOMAIN=pages.beanscool.com`

## 2. Prepare `.env`

Copy the example file:

```bash
cp .env.example .env
```

Set at least:

- `APP_NAME`
- `BASE_DOMAIN`
- `SITES_DOMAIN`
- `PANEL_DOMAIN`
- `SECRET_KEY`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`

For storage:

- `SQLITE_PATH=/data/platform.sqlite`
- `STORAGE_ROOT=/storage`

For uploads:

- `MAX_UPLOAD_MB`
- `MAX_TOTAL_MB_PER_USER`

If your host has many Docker networks already allocated, you can also pin:

- `DOCKER_SUBNET=192.168.48.0/20`

## 3. Pick a TLS mode

Supported modes:

- `TLS_MODE=cloudflare`
  - optional
  - uses the Caddy Cloudflare DNS plugin
- `TLS_MODE=file`
  - use manually obtained certificate files
- `TLS_MODE=internal`
  - good for local or LAN testing only
- `TLS_MODE=http`
  - use when another reverse proxy or TLS terminator sits in front of Caddy
  - if you are testing directly over plain HTTP, set `SESSION_COOKIE_SECURE=false`

## 4. Prepare directories

```bash
./scripts/bootstrap.sh
```

This creates:

- `data/sqlite/`
- `data/storage/`
- `caddy/certs/`

## 5. Start the stack

```bash
docker compose up -d --build
```

## 6. Log in as admin

Open:

- `https://PANEL_DOMAIN`

Or, if you are testing with direct ports:

- `http://server-ip:CADDY_HTTP_PORT`
- `https://server-ip:CADDY_HTTPS_PORT`

Use the bootstrap admin credentials from `.env`.

## 7. Test the full flow

Manual flow:

1. Sign up a normal user
2. Log in as admin
3. Approve the user
4. Log in as the user
5. Claim a slug
6. Upload `index.html` or a ZIP archive
7. Visit `slug.SITES_DOMAIN`

Automated smoke test:

```bash
python3 scripts/smoke_test.py \
  --base-url http://127.0.0.1:8080 \
  --panel-host manage.example.com \
  --sites-domain pages.example.com \
  --admin-email admin@example.com \
  --admin-password change-me
```

## Notes on `TRUST_PROXY`

Set `TRUST_PROXY=true` when Flask is behind Caddy or another reverse proxy that sends the standard `X-Forwarded-*` headers.

Set `TRUST_PROXY=false` only for direct non-proxied development.

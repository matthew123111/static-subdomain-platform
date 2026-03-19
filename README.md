# Static Subdomain Platform

Production-ready starter repo for a self-hosted static website subdomain platform.

Approved users can sign up, wait for admin approval, claim a subdomain slug such as `matthew`, upload a static site, and have it served on `matthew.pages.example.com`. The control panel runs on a fixed hostname such as `manage.example.com`.

This stack uses:

- Flask
- SQLite
- Caddy
- Docker Compose
- Plain server-rendered HTML, CSS, and JavaScript

Cloudflare is optional. The platform is designed to work with wildcard DNS from Cloudflare or any other normal DNS provider.

## Features

- User signup and login/logout
- Bootstrap admin account from environment variables
- Manual user approval flow
- Account states: `pending`, `approved`, `denied`, `suspended`
- One site per user for v1
- User-selected subdomain slug with strict validation
- Reserved slug blocking
- Upload either:
  - single `index.html`
  - ZIP archive with `index.html` at the archive root
- Static files only
- No PHP, Python, Node, or other user code execution
- Wildcard subdomain serving through Caddy
- Admin enable, disable, suspend, deny, and delete actions
- Audit log for signup, approval, subdomain claim, publish, suspend, and delete
- Basic rate limiting for signup and login
- CSRF protection for forms
- Safe ZIP extraction and path traversal protection

## Quick Start

1. Copy the example environment file.

   ```bash
   cp .env.example .env
   ```

2. Edit `.env` for your domain, secrets, and admin bootstrap credentials.

3. Create the persistent data directories.

   ```bash
   ./scripts/bootstrap.sh
   ```

4. Start the stack.

   ```bash
   docker compose up -d --build
   ```

5. Open the control panel on `https://manage.your-domain.tld` or on the mapped HTTP/HTTPS ports you configured in `.env`.

6. Log in with `ADMIN_EMAIL` and `ADMIN_PASSWORD`.

Detailed docs:

- [Setup](docs/SETUP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Cloudflare](docs/CLOUDFLARE.md)
- [Generic DNS](docs/GENERIC_DNS.md)
- [Forking](docs/FORKING.md)
- [Codexhome deploy](docs/CODEXHOME_DEPLOY.md)

## Domain Model

- Panel domain: `manage.example.com`
- Sites domain: `pages.example.com`
- User enters only the left-most slug, for example `matthew`
- Final published domain becomes `matthew.pages.example.com`

## Environment Variables

Main application variables:

- `APP_NAME`
- `BASE_DOMAIN`
- `SITES_DOMAIN`
- `PANEL_DOMAIN`
- `REQUIRE_APPROVAL`
- `MAX_UPLOAD_MB`
- `MAX_TOTAL_MB_PER_USER`
- `SECRET_KEY`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `SQLITE_PATH`
- `STORAGE_ROOT`
- `ALLOWED_EXTENSIONS`
- `TRUST_PROXY`
- `ENABLE_CLOUDFLARE_MODE`
- `ENABLE_GENERIC_DNS_MODE`

Optional TLS and deployment variables:

- `DATABASE_URL`
- `FLASK_ENV`
- `TLS_MODE`
- `SESSION_COOKIE_SECURE`
- `ACME_EMAIL`
- `CLOUDFLARE_API_TOKEN`
- `PANEL_TLS_CERT_FILE`
- `PANEL_TLS_KEY_FILE`
- `SITES_TLS_CERT_FILE`
- `SITES_TLS_KEY_FILE`
- `CADDY_HTTP_PORT`
- `CADDY_HTTPS_PORT`
- `DOCKER_SUBNET`

See [.env.example](.env.example) for the full example values.

## Architecture Summary

- Caddy receives panel and wildcard site traffic.
- Caddy proxies both the panel domain and `*.SITES_DOMAIN` to the Flask app.
- Flask uses host-based routing:
  - panel host serves the dashboard and admin UI
  - wildcard site hosts serve static files from isolated user storage folders
- SQLite stores users, site state, audit logs, and rate-limit events.
- User site files live under `STORAGE_ROOT/users/<public_id>/site/current`.

More detail: [Architecture](docs/ARCHITECTURE.md)

## Repository Layout

```text
.
├── README.md
├── LICENSE
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── app/
├── caddy/
├── data/
├── docs/
└── scripts/
```

## Storage Layout

Published files are isolated per user:

```text
STORAGE_ROOT/
└── users/
    └── <user-public-id>/
        ├── incoming/
        └── site/
            ├── current/
            └── previous/
```

## Local Development

For a non-Docker development run:

```bash
./scripts/dev.sh
```

That creates a local virtual environment, installs dependencies, and starts the Flask dev server on port `5000`.

## Smoke Test

The repo includes a black-box smoke test for the approval and publish flow:

```bash
python3 scripts/smoke_test.py \
  --base-url http://127.0.0.1:8080 \
  --panel-host manage.example.com \
  --sites-domain pages.example.com \
  --admin-email admin@example.com \
  --admin-password change-me
```

It signs up a user, approves the user as admin, claims a slug, uploads `index.html`, replaces it with a ZIP upload, and verifies the wildcard site response using the appropriate `Host` header.

## v1 Limitations

- One site per user
- SQLite only in the default configuration
- No object storage backend
- No background job queue
- No automatic wildcard TLS for every DNS provider; provider-specific DNS plugins or manual wildcard certificates may still be required
- No CDN cache invalidation controls
- No per-user custom domains in v1

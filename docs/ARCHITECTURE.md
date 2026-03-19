# Architecture

## Overview

The platform is a single Flask application behind Caddy.

- `manage.example.com` serves the dashboard and admin control panel.
- `*.pages.example.com` serves user-uploaded static content.
- SQLite stores state.
- The filesystem stores published site content.

This keeps the deployment simple for homelab or small self-hosted environments while still separating:

- control plane traffic
- static site traffic
- persistent app state

## Request Flow

### Panel requests

1. Caddy receives a request for `PANEL_DOMAIN`.
2. Caddy reverse proxies the request to Flask.
3. Flask serves the server-rendered dashboard, signup, login, and admin pages.

### Site requests

1. Caddy receives a request for `slug.SITES_DOMAIN`.
2. Caddy reverse proxies the request to Flask.
3. Flask extracts the left-most slug from the `Host` header.
4. Flask checks the database:
   - site exists
   - site is `active`
   - owner account is `approved`
5. Flask serves the requested file from the user’s `site/current` directory.

If the site is disabled, deleted, missing, or the user is suspended, Flask returns `404`.

## Data Model

### `users`

- identity and login fields
- `status`
- admin flag
- storage usage

### `sites`

- one-to-one with user in v1
- `slug`
- site publish status
- upload metadata
- storage path

### `audit_logs`

- actor
- event type
- target
- message
- source IP
- timestamp

### `rate_limit_events`

- action
- key
- success/failure
- timestamp

## Storage Model

The app never executes uploaded content. Files are only served as static responses.

Per-user storage:

```text
users/<public_id>/
├── incoming/
└── site/
    ├── current/
    └── previous/
```

Upload flow:

1. Save the upload into `incoming/`
2. Extract or copy into a temporary staging directory
3. Validate:
   - file size
   - total extracted size
   - root `index.html`
   - allowed extensions
   - no path traversal
   - no symlinks
4. Atomically replace `current/`

## Security Notes

- Passwords are hashed with Werkzeug’s `scrypt` password hashing
- CSRF token on every form POST
- Basic DB-backed rate limiting for signup and login
- Strict slug validation
- Reserved slug blocking
- ZIP archive path traversal blocking
- Symlink extraction blocked
- Session cookies set to `HttpOnly` and `SameSite=Lax`
- `SESSION_COOKIE_SECURE` enabled outside development mode
- User content is only served when both the account and site are active

## Why Flask Serves User Static Files

For v1, Flask serves wildcard site content directly after validating the hostname and site status. That keeps instant admin disable and suspend behavior simple because site availability is decided from live application state instead of static web server rewrites.

If you later need higher throughput, you can move the site-serving path to a dedicated static tier and keep Flask as the control plane and authorization source.

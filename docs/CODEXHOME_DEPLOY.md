# Codexhome Deployment

This repo includes a simple deploy helper for the `codexhome` host referenced in the workspace instructions.

## Remote path

Default remote target:

```text
~/static-subdomain-platform
```

## Deploy from the workspace

```bash
./scripts/deploy_codexhome.sh
```

That script:

1. Tars the current repo
2. Copies it to `codexhome` through the approved wrapper
3. Creates the data directories
4. Starts the stack with Docker Compose on codexhome

## Default ports

The included `.env.example` maps:

- `8080 -> 80` inside Caddy
- `8443 -> 443` inside Caddy

Adjust `CADDY_HTTP_PORT` and `CADDY_HTTPS_PORT` if those collide with anything already running on codexhome.

## Smoke test from codexhome or the workspace

Once the stack is live, run:

```bash
python3 scripts/smoke_test.py \
  --base-url http://127.0.0.1:8080 \
  --panel-host manage.beanscool.com \
  --sites-domain pages.beanscool.com \
  --admin-email admin@beanscool.com \
  --admin-password your-admin-password
```

If DNS is not live yet, the smoke test still works because it sends the correct `Host` header while talking directly to the mapped Caddy HTTP port.

# Forking This Repo

## 1. Fork or clone

Fork the repository into your own GitHub account or clone it directly onto your server.

## 2. Rename the platform

Update `.env`:

- `APP_NAME`
- `BASE_DOMAIN`
- `PANEL_DOMAIN`
- `SITES_DOMAIN`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `SECRET_KEY`

## 3. Configure DNS

Pick either:

- [Cloudflare](CLOUDFLARE.md)
- [Generic DNS](GENERIC_DNS.md)

## 4. Pick your TLS approach

- Cloudflare DNS challenge
- Manual wildcard certificate files
- Upstream TLS termination
- Internal Caddy CA for testing

## 5. Start the stack

```bash
./scripts/bootstrap.sh
docker compose up -d --build
```

## 6. Verify the flow

1. Log in as admin
2. Create a test user
3. Approve that user
4. Claim a test slug
5. Upload a static site
6. Visit the wildcard hostname

## 7. Optional next steps

- Move from SQLite to Postgres by setting `DATABASE_URL`
- Put the stack behind your own reverse proxy
- Add backup jobs for `data/sqlite` and `data/storage`
- Extend the schema to support more than one site per user

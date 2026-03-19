#!/bin/sh
set -eu

template_path="/etc/caddy/Caddyfile.template"
output_path="/etc/caddy/Caddyfile"

: "${PANEL_DOMAIN:?PANEL_DOMAIN is required}"
: "${SITES_DOMAIN:?SITES_DOMAIN is required}"

tls_mode="${TLS_MODE:-internal}"
cloudflare_enabled="${ENABLE_CLOUDFLARE_MODE:-false}"
generic_enabled="${ENABLE_GENERIC_DNS_MODE:-true}"

case "$tls_mode" in
  cloudflare)
    if [ "$cloudflare_enabled" != "true" ]; then
      echo "ENABLE_CLOUDFLARE_MODE must be true when TLS_MODE=cloudflare" >&2
      exit 1
    fi
    if [ -z "${CLOUDFLARE_API_TOKEN:-}" ]; then
      echo "CLOUDFLARE_API_TOKEN is required when TLS_MODE=cloudflare" >&2
      exit 1
    fi
    if [ -z "${ACME_EMAIL:-}" ]; then
      echo "ACME_EMAIL is required when TLS_MODE=cloudflare" >&2
      exit 1
    fi
    panel_tls='tls {
    dns cloudflare {$CLOUDFLARE_API_TOKEN}
  }'
    sites_tls='tls {
    dns cloudflare {$CLOUDFLARE_API_TOKEN}
  }'
    panel_label='{$PANEL_DOMAIN}'
    sites_label='*.{$SITES_DOMAIN}'
    ;;
  file)
    if [ "$generic_enabled" != "true" ]; then
      echo "ENABLE_GENERIC_DNS_MODE must be true when TLS_MODE=file" >&2
      exit 1
    fi
    : "${PANEL_TLS_CERT_FILE:?PANEL_TLS_CERT_FILE is required for TLS_MODE=file}"
    : "${PANEL_TLS_KEY_FILE:?PANEL_TLS_KEY_FILE is required for TLS_MODE=file}"
    : "${SITES_TLS_CERT_FILE:?SITES_TLS_CERT_FILE is required for TLS_MODE=file}"
    : "${SITES_TLS_KEY_FILE:?SITES_TLS_KEY_FILE is required for TLS_MODE=file}"
    panel_tls="tls ${PANEL_TLS_CERT_FILE} ${PANEL_TLS_KEY_FILE}"
    sites_tls="tls ${SITES_TLS_CERT_FILE} ${SITES_TLS_KEY_FILE}"
    panel_label='{$PANEL_DOMAIN}'
    sites_label='*.{$SITES_DOMAIN}'
    ;;
  internal)
    if [ "$generic_enabled" != "true" ]; then
      echo "ENABLE_GENERIC_DNS_MODE must be true when TLS_MODE=internal" >&2
      exit 1
    fi
    panel_tls='tls internal'
    sites_tls='tls internal'
    panel_label='{$PANEL_DOMAIN}'
    sites_label='*.{$SITES_DOMAIN}'
    ;;
  http)
    if [ "$generic_enabled" != "true" ]; then
      echo "ENABLE_GENERIC_DNS_MODE must be true when TLS_MODE=http" >&2
      exit 1
    fi
    panel_tls=''
    sites_tls=''
    panel_label='http://{$PANEL_DOMAIN}'
    sites_label='http://*.{$SITES_DOMAIN}'
    ;;
  *)
    echo "Unsupported TLS_MODE: $tls_mode" >&2
    exit 1
    ;;
esac

export PANEL_TLS="$panel_tls"
export SITES_TLS="$sites_tls"
export PANEL_LABEL="$panel_label"
export SITES_LABEL="$sites_label"

python3 - <<'PY'
import os
from pathlib import Path

template = Path("/etc/caddy/Caddyfile.template").read_text()
rendered = template.replace("{{PANEL_TLS}}", os.environ.get("PANEL_TLS", ""))
rendered = rendered.replace("{{SITES_TLS}}", os.environ.get("SITES_TLS", ""))
rendered = rendered.replace("{{PANEL_LABEL}}", os.environ.get("PANEL_LABEL", "{$PANEL_DOMAIN}"))
rendered = rendered.replace("{{SITES_LABEL}}", os.environ.get("SITES_LABEL", "*.{$SITES_DOMAIN}"))
Path("/etc/caddy/Caddyfile").write_text(rendered)
PY

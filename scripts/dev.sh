#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

export FLASK_ENV=development
export APP_NAME="${APP_NAME:-Static Subdomain Platform}"
export BASE_DOMAIN="${BASE_DOMAIN:-localhost}"
export PANEL_DOMAIN="${PANEL_DOMAIN:-localhost}"
export SITES_DOMAIN="${SITES_DOMAIN:-pages.localhost}"
export SECRET_KEY="${SECRET_KEY:-dev-secret-key}"
export ADMIN_EMAIL="${ADMIN_EMAIL:-admin@localhost}"
export ADMIN_PASSWORD="${ADMIN_PASSWORD:-change-this-admin-password}"
export SQLITE_PATH="${SQLITE_PATH:-$ROOT_DIR/data/sqlite/dev.sqlite}"
export STORAGE_ROOT="${STORAGE_ROOT:-$ROOT_DIR/data/storage}"
export TRUST_PROXY="${TRUST_PROXY:-false}"

python -m flask --app app.wsgi:app run --debug --host 0.0.0.0 --port 5000

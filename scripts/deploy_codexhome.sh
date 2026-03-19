#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOTE_DIR="${REMOTE_DIR:-~/static-subdomain-platform}"

tar \
  --exclude=".git" \
  --exclude=".venv" \
  --exclude="__pycache__" \
  -czf - \
  -C "$ROOT_DIR" . \
  | vm_codexhome "mkdir -p $REMOTE_DIR && tar xzf - -C $REMOTE_DIR"

vm_codexhome "cd $REMOTE_DIR && ./scripts/bootstrap.sh && docker compose up -d --build"

echo "Deployed to codexhome:$REMOTE_DIR"

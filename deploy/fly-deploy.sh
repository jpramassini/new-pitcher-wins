#!/usr/bin/env sh
set -eu

APP_NAME="${1:-}"

if [ -z "$APP_NAME" ]; then
  echo "Usage: sh deploy/fly-deploy.sh <fly-app-name>" >&2
  exit 2
fi

if ! command -v flyctl >/dev/null 2>&1; then
  echo "flyctl is not installed. Install it from https://fly.io/docs/flyctl/install/" >&2
  exit 127
fi

PYTHONPATH=src python3 -m new_wins.cli viewer
PYTHONPATH=src python3 -m new_wins.cli validate
flyctl deploy --app "$APP_NAME"

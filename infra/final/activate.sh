#!/usr/bin/env bash
set -euo pipefail
cd /opt/santivanez
test "$(hostname)" = vm-private-pf
mountpoint -q /srv/santivanez
compose=(docker compose --env-file .env -f infra/azure/compose.private.yaml -f infra/final/compose.yaml)
"${compose[@]}" config --quiet
"${compose[@]}" up -d --build --wait --wait-timeout 150 public-api api-gateway
"${compose[@]}" up -d --no-build sync-agent
curl -fsS http://10.60.20.4:3000/health

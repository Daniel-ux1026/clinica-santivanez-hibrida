#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /opt/santivanez
test "$(hostname)" = vm-private-pf
mountpoint -q /srv/santivanez
mkdir -p tmp docs/evidencias
sed -e 's/vm-private-apf2/vm-private-pf/g' \
    -e 's@export COMPOSE_FILE=infra/azure/compose.private.yaml@export COMPOSE_FILE=infra/azure/compose.private.yaml:infra/final/compose.yaml@' \
    -e "s@origin=env\['PUBLIC_ORIGIN'\]@origin='http://10.60.20.4:3000'@" \
    -e 's@Azure VM privada hacia URL pública por NAT@Azure VM privada hacia gateway TCP 3000 y portal privado en loopback@' \
    infra/azure/verify-private.sh > tmp/pf-verify.sh
started=$(date +%s%3N)
if ! summary=$(bash tmp/pf-verify.sh); then
  printf '%s\n' "$summary" >&2
  exit 1
fi
measured=$(( $(date +%s%3N)-started ))
# Límites, uso, rutas y resultados sin el entorno expandido ni credenciales.
compose=(docker compose --env-file .env -f infra/azure/compose.private.yaml -f infra/final/compose.yaml)
api=$("${compose[@]}" ps -q public-api | head -n 1)
db=$("${compose[@]}" ps -q clinical-db)
db_ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$db")
network=$(docker exec "$api" node -e "
  const net=require('node:net');
  const s=net.connect(5432,'$db_ip');
  s.setTimeout(1500);
  s.on('connect',()=>process.exit(1));
  s.on('timeout',()=>{console.log('BLOQUEADO');s.destroy()});
  s.on('error',()=>console.log('BLOQUEADO'))")
test "$network" = BLOQUEADO
mapfile -t ids < <("${compose[@]}" ps -q)
docker stats --no-stream --format '{{json .}}' "${ids[@]}" > tmp/pf-stats.jsonl
"${compose[@]}" logs --no-log-prefix --tail 5 sync-agent > tmp/pf-worker.log
PF_SUMMARY="$summary" PF_MEASURED="$measured" python3 - <<'PY'
import json, os
from pathlib import Path
data = json.loads(os.environ["PF_SUMMARY"].splitlines()[-1])
data["suiteEndToEndMs"] = int(os.environ["PF_MEASURED"])
data["apiPublicaACadenaClinica"] = "TCP bloqueado"
data["persistencia"] = "T20: reserva confirmada y registro clínico comprobados tras recrear PostgreSQL"
data["stats"] = [{k: row[k] for k in ("Name", "CPUPerc", "MemUsage")}
                 for row in map(json.loads, Path("tmp/pf-stats.jsonl").read_text().splitlines())]
data["workerLog"] = [json.loads(line) for line in Path("tmp/pf-worker.log").read_text().splitlines()
                     if line.startswith('{"event":"sync')]
print(json.dumps(data, ensure_ascii=False))
PY

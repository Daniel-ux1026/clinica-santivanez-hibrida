#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /opt/santivanez
test "$(hostname)" = vm-private-pf
mountpoint -q /srv/santivanez
work=$(mktemp -d /root/santivanez-restore.XXXXXX)
trap 'if [[ -d "$work" ]]; then rm -f "$work/bookings.dump" "$work/clinical.dump"; rmdir "$work"; fi' EXIT
printf %s "${bookings:?Falta parámetro protegido bookings}" | base64 -d > "$work/bookings.dump"
printf %s "${clinical:?Falta parámetro protegido clinical}" | base64 -d > "$work/clinical.dump"
unset bookings clinical
printf '714ee922221fdf1a46a79ea601cdf1959ec23a2d0f3cb300f04876ccf8a744ee  bookings.dump\n684a67a0258cbeba308c620e48e901a1599411bda365fe088084e0f50e269888  clinical.dump\n' | (cd "$work"; sha256sum --check --status)
compose=(docker compose --env-file .env -f infra/azure/compose.private.yaml)
start=$(date +%s%3N)
"${compose[@]}" stop sync-agent public-api private-web private-api >/dev/null 2>&1
"${compose[@]}" up -d --wait --wait-timeout 120 public-db clinical-db >/dev/null 2>&1
for pair in public-db:bookings clinical-db:clinical; do
  svc=${pair%:*}
  db=${pair#*:}
  "${compose[@]}" exec -T "$svc" pg_restore -U clinic_owner -d "$db" --clean --if-exists --exit-on-error --no-acl < "$work/$db.dump"
done
sql() { "${compose[@]}" exec -T "$1" psql -U clinic_owner -d "$2" -Atc "$3"; }
public=$(sql public-db bookings "SELECT (SELECT count(*) FROM bookings)||','||(SELECT count(*) FROM integration_commands)")
private=$(sql clinical-db clinical "SELECT (SELECT count(*) FROM appointments)||','||(SELECT count(*) FROM audit)||','||(SELECT count(*) FROM clinical_records)||','||(SELECT count(*) FROM outbox)||','||(SELECT count(*) FROM sessions)||','||(SELECT count(*) FROM staff)")
test "$public" = '2,1'
test "$private" = '2,7,2,1,0,3'
"${compose[@]}" up -d --no-build --wait --wait-timeout 150 public-api private-api private-web >/dev/null 2>&1
"${compose[@]}" up -d --no-build sync-agent >/dev/null 2>&1
curl -fsS http://10.60.20.4:3000/health >/dev/null
curl -fsS http://127.0.0.1:8081/health >/dev/null
echo "{\"executedAt\":\"$(date -u +%FT%TZ)\",\"durationMs\":$(( $(date +%s%3N)-start )),\"publicCounts\":[$public],\"clinicalCounts\":[$private],\"datasets\":2,\"matchedTables\":8,\"result\":\"PASS\"}"

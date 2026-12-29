#!/usr/bin/env bash
# wplive – Einrichtung in einem Schritt.
#   ./install.sh
# Erzeugt Passwort/Tokens, startet InfluxDB, legt Schreib-/Lese-Token an,
# importiert die Historie und startet die App. Mehrfach ausführbar.
set -euo pipefail
cd "$(dirname "$0")"

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

[ -f .env ] || cp .env.example .env

# 1) Passwort und Admin-Token erzeugen, falls noch Platzhalter drinstehen
if grep -q '^INFLUX_ADMIN_PASSWORD=bitte-langes-passwort' .env || grep -q '^INFLUX_ADMIN_TOKEN=bitte-langes-zufaelliges-token' .env; then
  say "Erzeuge Passwort und Admin-Token"
  if [ -d influxdb ]; then
    say "InfluxDB wurde mit Platzhaltern angelegt – setze sie zurück (noch keine Daten)"
    docker compose down >/dev/null 2>&1 || true
    docker run --rm -v "$PWD:/w" alpine rm -rf /w/influxdb
  fi
  sed -i "s|^INFLUX_ADMIN_PASSWORD=.*|INFLUX_ADMIN_PASSWORD=$(openssl rand -hex 16)|" .env
  sed -i "s|^INFLUX_ADMIN_TOKEN=.*|INFLUX_ADMIN_TOKEN=$(openssl rand -hex 32)|" .env
  chmod 600 .env
fi
set -a; . ./.env; set +a

# 2) InfluxDB starten und warten
say "Starte InfluxDB"
docker compose up -d influxdb
for i in $(seq 1 60); do
  docker exec wplive-influxdb influx ping >/dev/null 2>&1 && break
  sleep 2
done
docker exec wplive-influxdb influx ping >/dev/null

# 3) Tokens anlegen (nur wenn noch kein Lese-Token eingetragen ist)
WRITE_TOKEN=""
if [ -z "${INFLUX_READ_TOKEN:-}" ]; then
  say "Lege Schreib- und Lese-Token an"
  BID=$(docker exec wplive-influxdb influx bucket list --name homeassistant --hide-headers | awk '{print $1}')
  WRITE_TOKEN=$(docker exec wplive-influxdb influx auth create --org home --write-bucket "$BID" --description "Home Assistant (nur schreiben)" --json | grep -o '"token": *"[^"]*"' | cut -d'"' -f4)
  READ_TOKEN=$(docker exec wplive-influxdb influx auth create --org home --read-bucket "$BID" --description "wplive App (nur lesen)" --json | grep -o '"token": *"[^"]*"' | cut -d'"' -f4)
  sed -i "s|^INFLUX_READ_TOKEN=.*|INFLUX_READ_TOKEN=$READ_TOKEN|" .env
  printf '%s\n' "$WRITE_TOKEN" > ha-write-token.txt
  chmod 600 ha-write-token.txt
  export INFLUX_READ_TOKEN="$READ_TOKEN"

  # 4) Historie importieren (nur beim ersten Mal)
  say "Importiere Historie seit 2024"
  docker compose build app
  docker compose run --rm -v "$PWD/backfill:/backfill:ro" -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/backfill.py
  docker compose run --rm -v "$PWD/backfill:/backfill:ro" -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/seed_states.py
  docker compose run --rm -v "$PWD/backfill:/backfill:ro" -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/import_daymeans.py
fi

# 5) App starten
say "Starte App"
docker compose up -d --build app

say "Fertig"
echo "  InfluxDB-Oberfläche: http://192.168.2.115:8086  (Benutzer: admin, Passwort steht in .env)"
echo "  App lokal:           http://127.0.0.1:8501 auf dem Server"
if [ -f ha-write-token.txt ]; then
  echo
  echo "  Schreib-Token für Home Assistant (auch in ha-write-token.txt):"
  echo "  $(cat ha-write-token.txt)"
fi

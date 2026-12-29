#!/usr/bin/env bash
# Legt zwei eingeschränkte Tokens an:
#  - WRITE: nur Schreiben in den Bucket (für Home Assistant)
#  - READ:  nur Lesen aus dem Bucket (für die App)
set -euo pipefail
BID=$(docker exec wplive-influxdb influx bucket list --name homeassistant --hide-headers | awk '{print $1}')
echo "Bucket-ID: $BID"
W=$(docker exec wplive-influxdb influx auth create --org home --write-bucket "$BID" --description "Home Assistant (nur schreiben)" --json | grep -o '"token": *"[^"]*"' | cut -d'"' -f4)
R=$(docker exec wplive-influxdb influx auth create --org home --read-bucket "$BID" --description "wplive App (nur lesen)" --json | grep -o '"token": *"[^"]*"' | cut -d'"' -f4)
echo
echo "Token für Home Assistant (nur schreiben):"; echo "  $W"
echo "Token für die App (nur lesen) -> in .env als INFLUX_READ_TOKEN eintragen:"; echo "  $R"

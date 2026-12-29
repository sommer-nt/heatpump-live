"""Einmaliger Import der Historie (aus Home Assistant exportiert) in InfluxDB.

Aufruf (im Projektordner):
  docker compose run --rm -v "$PWD/backfill:/backfill:ro" \
      -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/backfill.py

- daily.csv  -> Measurement "backfill_daily" (Tagesverbrauch der Zähler seit 2024)
- points.csv -> Measurement "backfill" (Stundenmittel 30 Tage, Verdichter/WW-Status 7 Tage)
Mehrfaches Ausführen ist unschädlich (gleiche Zeitpunkte werden überschrieben).
"""
import csv
import datetime as dt
import os
from zoneinfo import ZoneInfo

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

URL = os.environ.get("INFLUX_URL", "http://influxdb:8086")
TOKEN = os.environ["INFLUX_TOKEN"]
ORG = os.environ.get("INFLUX_ORG", "home")
BUCKET = os.environ.get("INFLUX_BUCKET", "homeassistant")
BASE = os.path.join(os.path.dirname(__file__), "data")
TZ = ZoneInfo("Europe/Berlin")

pts = []
with open(os.path.join(BASE, "daily.csv"), newline="") as f:
    for r in csv.DictReader(f):
        t = dt.datetime.combine(dt.date.fromisoformat(r["date"]), dt.time(12, 0), TZ)
        pts.append(Point("backfill_daily").tag("entity_id", r["entity_id"]).tag("domain", "sensor")
                   .field("change", float(r["change"])).time(t, WritePrecision.S))
with open(os.path.join(BASE, "points.csv"), newline="") as f:
    for r in csv.DictReader(f):
        t = dt.datetime.fromisoformat(r["time"])
        pts.append(Point("backfill").tag("entity_id", r["entity_id"]).tag("domain", r["domain"])
                   .field("value", float(r["value"])).time(t, WritePrecision.S))

with InfluxDBClient(url=URL, token=TOKEN, org=ORG) as cli:
    w = cli.write_api(write_options=SYNCHRONOUS)
    for i in range(0, len(pts), 5000):
        w.write(bucket=BUCKET, record=pts[i:i + 5000])
print(f"{len(pts)} Punkte importiert.")

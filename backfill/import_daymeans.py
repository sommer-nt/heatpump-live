"""Importiert Tagesmittel seit 2024 und Rücklauf-Stundenwerte (Verlauf „90 Tage / 1 Jahr / Alles“).

  docker compose run --rm -v "$PWD/backfill:/backfill:ro" \
      -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/import_daymeans.py
"""
import csv
import datetime as dt
import os

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

URL = os.environ.get("INFLUX_URL", "http://influxdb:8086")
TOKEN = os.environ["INFLUX_TOKEN"]
ORG = os.environ.get("INFLUX_ORG", "home")
BUCKET = os.environ.get("INFLUX_BUCKET", "homeassistant")

pts = []
with open(os.path.join(os.path.dirname(__file__), "data", "daymeans.csv"), newline="") as f:
    for r in csv.DictReader(f):
        pts.append(Point("backfill_day").tag("entity_id", r["entity_id"]).tag("domain", r["domain"])
                   .field("value", float(r["value"])).time(dt.datetime.fromisoformat(r["time"]), WritePrecision.S))
with open(os.path.join(os.path.dirname(__file__), "data", "points_extra.csv"), newline="") as f:
    for r in csv.DictReader(f):
        pts.append(Point("backfill").tag("entity_id", r["entity_id"]).tag("domain", r["domain"])
                   .field("value", float(r["value"])).time(dt.datetime.fromisoformat(r["time"]), WritePrecision.S))
with InfluxDBClient(url=URL, token=TOKEN, org=ORG) as cli:
    cli.write_api(write_options=SYNCHRONOUS).write(bucket=BUCKET, record=pts)
print(f"{len(pts)} Werte importiert (Tagesmittel + Rücklauf-Stundenwerte).")

"""Schreibt den aktuellen Zustand aller Anlagen-Entitäten einmalig in InfluxDB.

Hintergrund: Home Assistant schreibt nur bei Änderungen. Sollwerte, die sich selten
ändern, wären sonst bis zur nächsten Änderung leer. Diese Startwerte werden von
echten Werten aus HA automatisch überholt.

  docker compose run --rm -v "$PWD/backfill:/backfill:ro" \
      -e INFLUX_TOKEN="$INFLUX_ADMIN_TOKEN" app python /backfill/seed_states.py
"""
import datetime as dt
import json
import os

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

URL = os.environ.get("INFLUX_URL", "http://influxdb:8086")
TOKEN = os.environ["INFLUX_TOKEN"]
ORG = os.environ.get("INFLUX_ORG", "home")
BUCKET = os.environ.get("INFLUX_BUCKET", "homeassistant")
states = json.load(open(os.path.join(os.path.dirname(__file__), "data", "seed_states.json")))
# eine Stunde in der Vergangenheit, damit echte HA-Werte immer neuer sind
t = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)

pts = []
for eid, s in states.items():
    dom, obj = eid.split(".", 1)
    p = Point("backfill").tag("entity_id", obj).tag("domain", dom).time(t, WritePrecision.S)
    st = str(s.get("state"))
    has = False
    if st in ("on", "off"):
        p.field("value", 1.0 if st == "on" else 0.0); has = True
    else:
        try:
            p.field("value", float(st)); has = True
        except ValueError:
            if st not in ("unknown", "unavailable", ""):
                p.field("state", st); has = True
    for k in ("current_temperature", "temperature"):
        v = (s.get("attributes") or {}).get(k)
        if isinstance(v, (int, float)):
            p.field(k, float(v)); has = True
    if has:
        pts.append(p)

with InfluxDBClient(url=URL, token=TOKEN, org=ORG) as cli:
    cli.write_api(write_options=SYNCHRONOUS).write(bucket=BUCKET, record=pts)
print(f"{len(pts)} Startwerte geschrieben.")

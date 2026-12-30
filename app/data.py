"""Datenzugriff: liest NUR aus InfluxDB (Lese-Token). Kein Zugang zu Home Assistant."""
from __future__ import annotations

import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import pandas as pd

import config as C

TZ = ZoneInfo(C.TZ)
BIN = {"on": 1.0, "off": 0.0}


def obj(eid: str) -> str:
    return eid.split(".", 1)[1]


def dom(eid: str) -> str:
    return eid.split(".", 1)[0]


def _flux_set(ids):
    return "[" + ",".join('"%s"' % obj(i) for i in ids) + "]"


def _ids(ids):
    """Tag-Vergleich mit == / or: InfluxDB filtert das direkt im Index (contains() dagegen durchsucht alles)."""
    return "(" + " or ".join('r.entity_id == "%s"' % obj(i) for i in ids) + ")"


class InfluxSource:
    def __init__(self):
        from influxdb_client import InfluxDBClient

        self.cli = InfluxDBClient(url=C.INFLUX_URL, token=C.INFLUX_TOKEN, org=C.INFLUX_ORG, timeout=60_000)
        self.q = self.cli.query_api()
        self.b = C.INFLUX_BUCKET

    def _df(self, flux: str) -> pd.DataFrame:
        res = self.q.query_data_frame(flux)
        if isinstance(res, list):
            res = pd.concat(res, ignore_index=True) if res else pd.DataFrame()
        return res

    # ---- aktueller Zustand aller Entitäten ----
    def _states_flux(self, ids, start):
        return f'''
from(bucket: "{self.b}")
  |> range(start: {start})
  |> filter(fn: (r) => {_ids(ids)} and (r._field == "value" or r._field == "state" or r._field == "current_temperature" or r._field == "temperature"))
  |> filter(fn: (r) => r._measurement != "backfill_daily")
  |> last()
  |> keep(columns: ["_time", "_value", "_field", "entity_id", "domain"])'''

    def states(self) -> dict:
        # 1) aktuelle Werte der letzten 6 h – schnell
        out = self._states_from(self._df(self._states_flux(C.ALL_IDS, "-6h")))
        # 2) Sensoren, die sich länger nicht geändert haben: einmal weit zurück suchen, 1 h zwischenspeichern
        missing = [i for i in C.ALL_IDS if i not in out]
        if missing:
            now = time.monotonic()
            fb = getattr(self, "_fb", None)
            if not fb or now - fb[0] > 3600 or set(missing) - set(fb[1]):
                fb = (now, self._states_from(self._df(self._states_flux(missing, "-1825d"))))
                self._fb = fb
            for k, v in fb[1].items():
                out.setdefault(k, v)
        return out

    def _states_from(self, df) -> dict:
        out: dict = {}
        if df is None or df.empty:
            return out
        for _, r in df.iterrows():
            d = r.get("domain") or ""
            eid = f"{d}.{r['entity_id']}" if d else None
            if eid not in C.ALL_IDS:
                eid = next((x for x in C.ALL_IDS if obj(x) == r["entity_id"]), None)
            if not eid:
                continue
            s = out.setdefault(eid, {"state": "unknown", "attributes": {}, "last_updated": ""})
            t = pd.Timestamp(r["_time"]).isoformat()
            if r["_field"] in ("current_temperature", "temperature"):
                key = "_t_" + r["_field"]
                if t >= s.get(key, ""):
                    s[key] = t
                    s["attributes"][r["_field"]] = float(r["_value"])
                continue
            if t < s.get("_t", ""):
                continue
            s["_t"] = t
            s["last_updated"] = t
            v = r["_value"]
            if dom(eid) == "binary_sensor":
                s["state"] = "on" if (str(v) == "on" or (isinstance(v, (int, float)) and v >= 0.5)) else "off"
            elif isinstance(v, float) and v.is_integer():
                s["state"] = str(int(v))
            else:
                s["state"] = str(v)
        for s in out.values():
            for k in [k for k in s if k.startswith("_t")]:
                s.pop(k)
        return out

    # ---- Stundenmittel ----
    def hourly(self, ids, hours: int) -> pd.DataFrame:
        flux = f'''
from(bucket: "{self.b}")
  |> range(start: -{hours}h)
  |> filter(fn: (r) => {_ids(ids)} and r._field == "value" and r._measurement != "backfill_daily")
  |> group(columns: ["entity_id"])
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value", "entity_id"])'''
        df = self._df(flux)
        if df.empty:
            return pd.DataFrame(columns=["time", "entity", "value"])
        m = {obj(i): i for i in ids}
        return pd.DataFrame({"time": pd.to_datetime(df["_time"], utc=True), "entity": df["entity_id"].map(m), "value": df["_value"].astype(float)})

    # ---- Tagesmittel (lange Zeiträume) ----
    def daily_mean(self, ids, days: int) -> pd.DataFrame:
        flux = f'''
import "timezone"
option location = timezone.location(name: "{C.TZ}")
from(bucket: "{self.b}")
  |> range(start: -{days}d)
  |> filter(fn: (r) => {_ids(ids)} and r._field == "value" and r._measurement != "backfill_daily")
  |> group(columns: ["entity_id"])
  |> aggregateWindow(every: 1d, fn: mean, createEmpty: false, timeSrc: "_start")
  |> keep(columns: ["_time", "_value", "entity_id"])'''
        df = self._df(flux)
        if df.empty:
            return pd.DataFrame(columns=["time", "entity", "value"])
        m = {obj(i): i for i in ids}
        return pd.DataFrame({"time": pd.to_datetime(df["_time"], utc=True), "entity": df["entity_id"].map(m), "value": df["_value"].astype(float)})

    # ---- Rohwerte (für WW-Auswertung) ----
    def raw(self, ids, hours: int) -> pd.DataFrame:
        flux = f'''
from(bucket: "{self.b}")
  |> range(start: -{hours}h)
  |> filter(fn: (r) => {_ids(ids)} and r._field == "value" and r._measurement != "backfill_daily")
  |> keep(columns: ["_time", "_value", "entity_id"])
  |> sort(columns: ["_time"])'''
        df = self._df(flux)
        if df.empty:
            return pd.DataFrame(columns=["time", "entity", "value"])
        m = {obj(i): i for i in ids}
        return pd.DataFrame({"time": pd.to_datetime(df["_time"], utc=True), "entity": df["entity_id"].map(m), "value": df["_value"].astype(float)}).sort_values("time")

    # ---- Tagesverbrauch der Zähler ----
    def daily(self) -> pd.DataFrame:
        bf = self._df(f'''
from(bucket: "{self.b}")
  |> range(start: 2020-01-01T00:00:00Z)
  |> filter(fn: (r) => r._measurement == "backfill_daily" and r._field == "change")
  |> keep(columns: ["_time", "_value", "entity_id"])''')
        live = self._df(f'''
import "timezone"
option location = timezone.location(name: "{C.TZ}")
from(bucket: "{self.b}")
  |> range(start: -400d)
  |> filter(fn: (r) => {_ids(C.DAILY_IDS)} and r._field == "value" and r._measurement != "backfill_daily" and r._measurement != "backfill")
  |> group(columns: ["entity_id"])
  |> aggregateWindow(every: 1d, fn: max, createEmpty: false, timeSrc: "_start")
  |> difference(nonNegative: true)
  |> keep(columns: ["_time", "_value", "entity_id"])''')
        m = {obj(i): i for i in C.DAILY_IDS}
        frames = []
        for df in (bf, live):
            if df is not None and not df.empty:
                frames.append(pd.DataFrame({
                    "date": pd.to_datetime(df["_time"], utc=True).dt.tz_convert(TZ).dt.date,
                    "entity": df["entity_id"].map(m),
                    "change": df["_value"].astype(float),
                    "src": "bf" if df is bf else "live",
                }))
        if not frames:
            return pd.DataFrame(columns=["date", "entity", "change"])
        d = pd.concat(frames)
        # Live-Werte haben Vorrang vor dem Import, sobald sie vorliegen
        d = d.sort_values("src", ascending=False).drop_duplicates(["date", "entity"], keep="first")
        return d[["date", "entity", "change"]]


class FileSource:
    """Nur für lokale Tests (WPLIVE_DEMO=1): liest die Import-Dateien."""

    def __init__(self):
        base = os.path.join(os.path.dirname(__file__), "..", "backfill", "data")
        self.pts = pd.concat([pd.read_csv(os.path.join(base, f)) for f in ("points.csv", "points_extra.csv")], ignore_index=True)
        self.pts["time"] = pd.to_datetime(self.pts["time"], utc=True, format="ISO8601")
        self.pts["entity"] = self.pts["domain"] + "." + self.pts["entity_id"]
        self.dd = pd.read_csv(os.path.join(base, "daily.csv"))
        self.st = json.load(open(os.path.join(base, "demo_states.json")))
        self.now = self.pts["time"].max()

    def states(self):
        return self.st

    def hourly(self, ids, hours):
        p = self.pts[self.pts.entity.isin(ids) & (self.pts.time >= self.now - pd.Timedelta(hours=hours))]
        return p[["time", "entity", "value"]]

    def raw(self, ids, hours):
        return self.hourly(ids, hours).sort_values("time")

    def daily_mean(self, ids, days):
        base = os.path.join(os.path.dirname(__file__), "..", "backfill", "data")
        dm = pd.read_csv(os.path.join(base, "daymeans.csv"))
        dm["time"] = pd.to_datetime(dm["time"], utc=True, format="ISO8601")
        dm["entity"] = dm["domain"] + "." + dm["entity_id"]
        p = dm[dm.entity.isin(ids) & (dm.time >= self.now - pd.Timedelta(days=days))]
        return p[["time", "entity", "value"]]

    def daily(self):
        m = {obj(i): i for i in C.DAILY_IDS}
        return pd.DataFrame({"date": pd.to_datetime(self.dd["date"]).dt.date, "entity": self.dd["entity_id"].map(m), "change": self.dd["change"]})


def source():
    return FileSource() if C.DEMO else InfluxSource()

"""wplive – Nur-Lese-API + statische Seite (ersetzt Streamlit).

Nur GET. Liest ausschließlich mit dem Lese-Token aus InfluxDB, kein Zugang zu Home Assistant.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import threading
import time

import pandas as pd
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import config as C
import data as D

log = logging.getLogger("wplive")
WEB = os.path.join(os.path.dirname(__file__), "web")
SRC = D.source()
_cache: dict = {}
_lock = threading.Lock()


_busy: set = set()


def _refresh(key, fn):
    try:
        _cache[key] = (time.monotonic(), fn())
    except Exception:
        log.exception("Aktualisierung %s fehlgeschlagen", key)
    finally:
        _busy.discard(key)


def cached(key, ttl, fn):
    """Zwischenspeicher: abgelaufene Werte sofort liefern und im Hintergrund erneuern.
    Nur beim allerersten Abruf wird auf die Datenbank gewartet."""
    hit = _cache.get(key)
    if hit:
        if time.monotonic() - hit[0] >= ttl:
            with _lock:
                if key not in _busy:
                    _busy.add(key)
                    threading.Thread(target=_refresh, args=(key, fn), daemon=True).start()
        return hit[1]
    with _lock:
        hit = _cache.get(key)
        if hit:
            return hit[1]
        val = fn()
        _cache[key] = (time.monotonic(), val)
        return val


def _clean(o):
    """NaN/Unendlich → null, Zeitstempel/NumPy → Python (JSON muss gültig bleiben)."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):  # NumPy-Skalar
        return _clean(o.item())
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return o.isoformat()
    return o


def js(data, max_age=0):
    body = json.dumps(_clean(data), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return Response(body, media_type="application/json", headers={"Cache-Control": f"public, max-age={max_age}"})


def guarded(fn):
    """Fehler protokollieren und sauber als 503 melden statt abzubrechen."""
    async def run(req):
        try:
            return await fn(req)
        except Exception:
            log.exception("Fehler in %s", req.url.path)
            return Response('{"error":"unavailable"}', status_code=503, media_type="application/json")
    return run


# ---------------------------------------------------------------- Endpunkte
async def states(_):
    return js(await run_in_threadpool(cached, "states", 20, SRC.states), 10)


RANGES = {"24h": ("h", 24), "7d": ("h", 168), "30d": ("h", 720), "90d": ("d", 90), "1y": ("d", 366), "all": ("d", 1825)}


def _series(rng):
    kind, n = RANGES[rng]
    ids = [s[0] for s in C.SERIES]
    df = SRC.hourly(ids, n) if kind == "h" else SRC.daily_mean(ids, n)
    out = []
    for eid, name, color, ax in C.SERIES:
        g = df[df.entity == eid].sort_values("time")
        out.append({"id": eid, "name": name, "color": color, "axis": ax,
                    "t": [int(x.timestamp()) for x in g["time"]], "v": [round(float(v), 2) for v in g["value"]]})
    return {"res": "Stundenmittel" if kind == "h" else "Tagesmittel", "series": out}


async def series(req):
    rng = req.query_params.get("range", "7d")
    if rng not in RANGES:
        return Response(status_code=400)
    ttl = 300 if RANGES[rng][0] == "h" else 1800
    return js(await run_in_threadpool(cached, "series:" + rng, ttl, lambda: _series(rng)), 60)


def _daily():
    d = SRC.daily()
    out = {}
    for eid, g in d.groupby("entity"):
        out[eid] = [{"start": int(dt.datetime.combine(r.date, dt.time(0, 0), D.TZ).timestamp() * 1000), "change": round(float(r.change), 3)}
                    for r in g.sort_values("date").itertuples()]
    return out


async def daily(_):
    return js(await run_in_threadpool(cached, "daily", 900, _daily), 300)


def _ww(hours):
    raw = SRC.raw([C.COMPRESSOR, C.DHW_MODE, C.WATER], hours)
    if raw.empty:
        return []
    comp = raw[raw.entity == C.COMPRESSOR][["time", "value"]].values.tolist()
    boil = raw[raw.entity == C.DHW_MODE][["time", "value"]].values.tolist()
    w = raw[raw.entity == C.WATER][["time", "value"]].values.tolist()

    def at(ser, t):
        v = None
        for a, x in ser:
            if a <= t:
                v = x
            else:
                break
        return v

    runs = []
    for i, (t, v) in enumerate(comp):
        if v < 0.5 or i + 1 >= len(comp):
            continue
        end = comp[i + 1][0]
        if (at(boil, t + pd.Timedelta(minutes=1)) or 0) >= 0.5:
            continue
        mins = (end - t).total_seconds() / 60
        if mins < 15:
            continue
        a, b = at(w, t), at(w, end - pd.Timedelta(minutes=5))
        if a is None or b is None:
            continue
        runs.append({"t": int(t.timestamp()), "mins": round(mins), "a": round(a, 1), "b": round(b, 1), "d": round(a - b, 1), "kh": round((a - b) / (mins / 60), 1)})
    return runs[::-1]


WW_DAYS = {"3": 72, "7": 168, "30": 720, "90": 2160}


async def ww(req):
    d = req.query_params.get("days", "3")
    if d not in WW_DAYS:
        return Response(status_code=400)
    return js(await run_in_threadpool(cached, "ww:" + d, 300, lambda: _ww(WW_DAYS[d])), 60)


async def health(_):
    return Response("ok")


async def index(_):
    return FileResponse(os.path.join(WEB, "index.html"), headers={"Cache-Control": "no-cache"})


CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
SEC = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"),
       (b"x-frame-options", b"DENY"), (b"content-security-policy", CSP.encode())]


class Security:
    """Nur GET/HEAD zulassen und Sicherheits-Header setzen."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["method"] not in ("GET", "HEAD"):
            await Response(status_code=405)(scope, receive, send)
            return

        async def wrapped(msg):
            if msg["type"] == "http.response.start":
                msg["headers"] = list(msg.get("headers", [])) + SEC
            await send(msg)
        await self.app(scope, receive, wrapped)


def _warm():
    for key, fn in (("states", SRC.states), ("series:7d", lambda: _series("7d")), ("daily", _daily)):
        try:
            cached(key, 1e9, fn)
        except Exception:
            log.exception("Vorladen %s fehlgeschlagen", key)


threading.Thread(target=_warm, daemon=True).start()


app = Starlette(
    routes=[
        Route("/", index),
        Route("/api/states", guarded(states)),
        Route("/api/series", guarded(series)),
        Route("/api/daily", guarded(daily)),
        Route("/api/ww", guarded(ww)),
        Route("/api/health", health),
        Mount("/static", StaticFiles(directory=WEB), name="static"),
    ],
    middleware=[Middleware(Security), Middleware(GZipMiddleware, minimum_size=1000)],
)

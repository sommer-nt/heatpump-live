"""wplive – Nur-Lese-Monitor für die Wärmepumpe (Streamlit)."""
import datetime as dt
import json
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config as C
import data as D

st.set_page_config(page_title="Wärmepumpe · Live & Historie", page_icon="🌡", layout="wide", menu_items={})

CARD_JS = open(os.path.join(os.path.dirname(__file__), "static", "wp-anlage-card.js"), encoding="utf-8").read()

st.markdown("""
<style>
#MainMenu, header [data-testid="stToolbar"], footer {visibility:hidden}
.block-container{padding-top:1.2rem;max-width:1400px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:.4rem 0 1rem}
.k{background:#16212b;border:1px solid #26343f;border-radius:12px;padding:10px 14px}
.k b{display:block;font-size:26px;font-weight:700;line-height:1.2;color:#e6edf3}
.k span{font-size:13px;color:#93a4b4}
.find{background:#16212b;border:1px solid #26343f;border-left:5px solid #ff7043;border-radius:12px;padding:12px 16px;margin:.4rem 0 1rem}
.find b{font-size:19px;color:#e6edf3}.find p{margin:.3rem 0 0;color:#b9c7d3}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def src():
    return D.source()


# Caches gelten für ALLE Besucher gemeinsam → die Datenbank wird höchstens alle 25 s gefragt
@st.cache_data(ttl=25, show_spinner=False)
def get_states():
    return src().states()


@st.cache_data(ttl=300, show_spinner=False)
def get_hourly(hours):
    return src().hourly([s[0] for s in C.SERIES], hours)


@st.cache_data(ttl=1800, show_spinner=False)
def get_daymean(days):
    return src().daily_mean([s[0] for s in C.SERIES], days)


@st.cache_data(ttl=300, show_spinner=False)
def get_raw(hours):  # noqa: D401
    return src().raw([C.COMPRESSOR, C.DHW_MODE, C.WATER], hours)


@st.cache_data(ttl=900, show_spinner=False)
def get_daily():
    return src().daily()


def fmt(v, d=1):
    try:
        return f"{float(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "–"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card_html(tag, states, daily_payload, height_css):
    """Bettet eine der Lovelace-Karten (wp-anlage/wp-strom/wp-waerme) mit Daten ein."""
    data = json.dumps({"states": states, "daily": daily_payload}).replace("<", "\\u003c")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{--primary-text-color:#e6edf3;--secondary-text-color:#93a4b4;--divider-color:#26343f;--primary-color:#29b6f6;
--secondary-background-color:#1c2934;--card-background-color:#16212b;--disabled-text-color:#6b7b8a;color-scheme:dark}}
body{{margin:0;background:transparent;color:var(--primary-text-color);font-family:Inter,system-ui,sans-serif}}
ha-card{{display:block;background:#16212b;border:1px solid #26343f;border-radius:14px;overflow:hidden}} ha-icon{{display:none}}
</style></head><body><{tag} id="c"></{tag}>
<script>customElements.define("ha-card",class extends HTMLElement{{}});customElements.define("ha-icon",class extends HTMLElement{{}});window.customCards=[];</script>
<script>{CARD_JS}</script>
<script>
const DATA={data};
async function callWS(msg){{
  const from=new Date(msg.start_time).getTime(),out={{}};
  for(const id of msg.statistic_ids){{
    let rows=(DATA.daily[id]||[]).filter(r=>r.start>=from);
    if(msg.period==="month"){{const m=new Map();for(const r of rows){{const t=new Date(r.start),k=new Date(t.getFullYear(),t.getMonth(),1).getTime();m.set(k,(m.get(k)||0)+r.change)}}rows=[...m].map(([start,change])=>({{start,change}}))}}
    out[id]=rows;
  }}
  return out;
}}
const c=document.getElementById("c");c.setConfig({{}});c.hass={{states:DATA.states,callWS}};
</script></body></html>"""


def daily_payload():
    d = get_daily()
    out = {}
    for eid, g in d.groupby("entity"):
        rows = []
        for _, r in g.sort_values("date").iterrows():
            t = dt.datetime.combine(r["date"], dt.time(0, 0), D.TZ)
            rows.append({"start": int(t.timestamp() * 1000), "change": round(float(r["change"]), 3)})
        out[eid] = rows
    return out


def ww_runs(hours=72):
    raw = get_raw(hours)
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
        runs.append({"t": t, "mins": mins, "a": a, "b": b, "d": a - b, "kh": (a - b) / (mins / 60)})
    return runs


# ------------------------------------------------------------------ Kopf
st.markdown("## Wärmepumpe · Live & Historie")
st.caption("Stiebel Eltron WPL 17 ACS classic · Integralspeicher HSBC 200 VM3 (WPM 3) · Fußbodenheizung · nur lesend")


@st.fragment(run_every="30s")
def live_block():
    s = get_states()
    n = lambda i: (s.get(i) or {}).get("state")
    on = lambda i: n(i) == "on"
    mode = ("Warmwasser" if on(C.DHW_MODE) else "Heizen") if on(C.COMPRESSOR) else "Pause"
    k = [
        (fmt(n("sensor.stiebel_eltron_isg_outdoor_temperature")) + " °C", "Außen"),
        (mode, "Betrieb"),
        (fmt(n("sensor.energiemeter_warmepumpe_total_active_power"), 0) + " W", "Leistung"),
        (fmt(n("sensor.stiebel_eltron_isg_actual_temperature_hk_1")) + " / " + fmt(n("sensor.stiebel_eltron_isg_target_temperature_hk_1")) + " °C", "Puffer ist / soll"),
        (fmt(n(C.WATER)) + " °C", "Warmwasser"),
        (fmt(n("sensor.stiebel_eltron_isg_actual_temperature_fek")) + " °C", "FEK Flur EG"),
    ]
    st.markdown('<div class="kpis">' + "".join(f'<div class="k"><b>{esc(v)}</b><span>{esc(l)}</span></div>' for v, l in k) + "</div>", unsafe_allow_html=True)
    stamp = max((v.get("last_updated") or "" for v in s.values()), default="")
    st.caption("Stand: " + (pd.Timestamp(stamp).tz_convert(C.TZ).strftime("%d.%m.%Y %H:%M:%S") if stamp else "–") + " · aktualisiert sich alle 30 s")
    st.iframe(card_html("wp-anlage-card", s, {}, ""), height=690)


tab_a, tab_v, tab_w, tab_s, tab_e, tab_i = st.tabs(["Anlage", "Verlauf", "Warmwasser-Befund", "Strom", "Effizienz", "Steckbrief"])

with tab_a:
    live_block()

with tab_v:
    rng = st.segmented_control("Zeitraum", ["24 h", "7 Tage", "30 Tage", "90 Tage", "1 Jahr", "Alles"], default="7 Tage", label_visibility="collapsed")
    rng = rng or "7 Tage"
    if rng in ("24 h", "7 Tage", "30 Tage"):
        h = get_hourly({"24 h": 24, "7 Tage": 168, "30 Tage": 720}[rng]); res = "Stundenmittel"
    else:
        h = get_daymean({"90 Tage": 90, "1 Jahr": 366, "Alles": 1825}[rng]); res = "Tagesmittel"
    fig = go.Figure()
    for eid, name, color, ax in C.SERIES:
        g = h[h.entity == eid].sort_values("time")
        if g.empty:
            continue
        x = g["time"].dt.tz_convert(C.TZ) if g["time"].dt.tz is not None else g["time"]
        if ax == "p":
            fig.add_trace(go.Scatter(x=x, y=g["value"], name=name, yaxis="y2", fill="tozeroy", line=dict(width=0, color=color), fillcolor="rgba(255,179,0,.25)", hovertemplate="%{y:.0f} W"))
        else:
            dash = "dash" if "target" in eid else None
            shape = "hv" if "target" in eid else "spline"
            fig.add_trace(go.Scatter(x=x, y=g["value"], name=name, line=dict(width=2, color=color, dash=dash, shape=shape), hovertemplate="%{y:.1f} °C"))
    fig.update_layout(height=480, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified", template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.15),
                      xaxis=dict(tickformat="%d.%m.\n%H:%M" if res == "Stundenmittel" else "%d.%m.\n%Y", hoverformat="%d.%m. %H:%M" if res == "Stundenmittel" else "%d.%m.%Y"), yaxis=dict(title="°C"), yaxis2=dict(title="W", overlaying="y", side="right", rangemode="tozero", showgrid=False, tickformat=".0f"))
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d"]})
    st.caption(f"{res}. Linke Achse °C, rechte Achse Leistung der Wärmepumpe (Shelly).")

with tab_w:
    win = st.segmented_control("Auswertungszeitraum", ["3 Tage", "7 Tage", "30 Tage", "90 Tage"], default="3 Tage", key="wwwin")
    whours = {"3 Tage": 72, "7 Tage": 168, "30 Tage": 720, "90 Tage": 2160}.get(win or "3 Tage", 72)
    runs = ww_runs(whours)
    if runs:
        fall = sum(1 for r in runs if r["d"] > 2)
        avg = sum(r["kh"] for r in runs) / len(runs)
        st.markdown(f'<div class="find"><b>{fall} von {len(runs)} Heizläufen ({win or "3 Tage"}): Warmwasser fällt im Mittel um {fmt(avg)} K pro Stunde</b>'
                    '<p>Ohne Zapfung und ohne Warmwasserladung; im Stillstand bleibt die Temperatur nahezu stabil. Verdacht: Umschaltventil Heizen/Warmwasser im HSBC schließt im Heizbetrieb nicht dicht.</p></div>', unsafe_allow_html=True)
        df = pd.DataFrame([{
            "Heizlauf": r["t"].tz_convert(C.TZ).strftime("%d.%m. %H:%M") if r["t"].tzinfo else r["t"].strftime("%d.%m. %H:%M"),
            "Dauer (min)": round(r["mins"]), "WW Beginn (°C)": round(r["a"], 1), "WW Ende (°C)": round(r["b"], 1),
            "Abfall (K)": round(-r["d"], 1), "K/h": round(r["kh"], 1)} for r in reversed(runs)])
        st.dataframe(df, hide_index=True, width="stretch",
                     column_config={"K/h": st.column_config.ProgressColumn("K/h", min_value=0, max_value=max(10, df["K/h"].max()), format="%.1f")})
    else:
        st.info("Keine auswertbaren Heizläufe im gewählten Zeitraum. Detaildaten liegen ab Start der Datenbank vor und wachsen täglich.")
    st.caption("Zum Vergleich: Typenschild HSBC 200 VM3 – Bereitschaftsverbrauch 1,3 kWh/24 h bei 65 °C, also weit unter 0,5 K/h.")

    st.markdown("#### Langzeit: Warmwasser-Wärme pro Tag im Jahresverlauf")
    dd = get_daily()
    ww_id, hz_id = "sensor.stiebel_eltron_isg_produced_water_heating_total", "sensor.stiebel_eltron_isg_produced_heating_total"
    x = dd[dd.entity.isin([ww_id, hz_id]) & (dd.change >= 0) & (dd.change < 150)].copy()
    if not x.empty:
        x["month"] = pd.to_datetime(x["date"]).dt.to_period("M").dt.to_timestamp()
        m = x.groupby(["month", "entity"])["change"].mean().unstack().fillna(0)
        f2 = go.Figure()
        if hz_id in m:
            f2.add_bar(x=m.index, y=m[hz_id], name="Heizung (kWh/Tag)", marker_color="rgba(255,112,67,.45)")
        if ww_id in m:
            f2.add_bar(x=m.index, y=m[ww_id], name="Warmwasser (kWh/Tag)", marker_color="#26c6da")
        f2.update_layout(barmode="group", height=380, margin=dict(l=10, r=10, t=10, b=10), template="plotly_dark",
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.2),
                         xaxis=dict(tickformat="%m/%y"), yaxis=dict(title="kWh pro Tag (Monatsmittel)"), hovermode="x unified")
        st.plotly_chart(f2, width="stretch", config={"displaylogo": False})
        st.caption("Warmwasser-Bedarf ist übers Jahr etwa gleich. Steigt die WW-Wärme nur in Monaten mit Heizbetrieb deutlich an, "
                   "fließt Speicherwärme in den Heizkreis ab. ISG-Zähler (Wärme = Schätzung des WPM), Tage mit Zählersprüngen herausgefiltert.")

with tab_s:
    st.iframe(card_html("wp-strom-card", get_states(), daily_payload(), ""), height=1000)

with tab_e:
    st.iframe(card_html("wp-waerme-card", get_states(), daily_payload(), ""), height=1150)

with tab_i:
    c1, c2 = st.columns(2)
    c1.markdown("""
**Geräte**
- Wärmepumpe: WPL 17 ACS classic, Produkt-ID 2359229642134824
- Speicher: HSBC 200 VM3 (WW 168 l, Puffer 100 l, WPM 3 integriert), Produkt-ID 2053009737021138
- Inbetriebnahme: 26.04.2022
- Garantieverlängerung Nr. 0000046230, 60 Monate (bis 04/2027)
- Wartung: Fachpartner, 04/2024 und 04/2026
- Fußbodenheizung, dynamischer Abgleich (Strawa EGO), Einzelraumthermostate
- Messung: Shelly Pro 3EM (Strom), ISG (Modbus), ESP-Fühler am FBH-Verteiler

**Offene Punkte für den Kundendienst**
- Umschaltventil Heizen/Warmwasser im HSBC: Warmwasser kühlt im Heizbetrieb ohne Entnahme stark ab (siehe Befund); laut Langzeitdaten auffällig ab Frühjahr 2025, durchgehend seit Herbst 2025
- Fehler 8265 war länger aktiv
- Kombispeicher = AUS: für HSBC 200 VM3 korrekt?
- Standby-Grundlast ca. 40–45 W laut Shelly
- Antilegionellenschaltung einrichten (wöchentlich 60 °C)
""")
    c2.markdown("""
**Einstellungen (Stand 29.12.2026)**
- Heizkurve: Steilheit 0,35 · Komfort 21,5 °C · Eco 21,0 °C · Raumeinfluss FEK 05
- Warmwasser: Komfort 48 °C (17–18 Uhr) · Eco 47 °C · Hysterese 7,5 K
- Auslegung −12 °C · Wärmebedarf 6,0 kW · Reglerdynamik 100
- Bivalenz Heizen/WW −10 °C · Antilegionellen aus
- SG Ready aktiv (PV-Überschuss hebt auf 23 °C Raum / 52 °C WW)

**Änderungen**
- 22.12.: Bivalenz HZG/WW auf −10 °C
- 23.12.: Steilheit 0,4 (26.12. vom WPM auf 0,35 zurückgesetzt)
- 28.12.: WW Komfort 50 → 48 °C, Komfort HK1 22 → 21,5 °C
- 28.12.: Reglerdynamik 50 → 100, Auslegung −6 → −12 °C, Wärmebedarf 8,5 → 6,0 kW, WW-Morgenfenster entfernt
- 29.12.: WW Eco 45 → 47 °C
""")
    st.caption("Diese Seite liest nur aus einer Messdatenbank. Sie hat keinen Zugang zur Haussteuerung und kann nichts verstellen.")

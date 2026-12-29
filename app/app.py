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
footer {visibility:hidden}
header[data-testid="stHeader"]{background:transparent}
.block-container{padding:1.4rem 1.2rem 3rem;max-width:1320px}
:root{--mut:rgba(127,140,155,.95);--line:rgba(127,140,155,.22);--tile:rgba(127,140,155,.07)}
.hero{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:.2rem 0 1rem}
.hero h1{font-size:clamp(1.45rem,4.6vw,2.1rem);font-weight:750;letter-spacing:-.02em;margin:0;padding:0;line-height:1.15}
.hero p{margin:.25rem 0 0;color:var(--mut);font-size:.9rem}
.live{display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;border:1px solid var(--line);font-size:.82rem;color:var(--mut);white-space:nowrap}
.live i{width:8px;height:8px;border-radius:50%;background:#22c55e;box-shadow:0 0 0 0 rgba(34,197,94,.6);animation:pl 2s infinite}
@keyframes pl{0%{box-shadow:0 0 0 0 rgba(34,197,94,.55)}70%{box-shadow:0 0 0 9px rgba(34,197,94,0)}100%{box-shadow:0 0 0 0 rgba(34,197,94,0)}}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;margin:.2rem 0 .6rem}
@media (max-width:1100px){.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:560px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.block-container{padding:1rem .7rem 2rem}}
.k{position:relative;background:var(--tile);border:1px solid var(--line);border-radius:16px;padding:12px 14px 12px 16px;overflow:hidden}
.k:before{content:"";position:absolute;left:0;top:12px;bottom:12px;width:3px;border-radius:3px;background:var(--c,#94a3b8)}
.k span{display:block;font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);font-weight:600}
.k b{display:block;font-size:clamp(1.2rem,3.6vw,1.6rem);font-weight:700;line-height:1.25;margin-top:2px;font-variant-numeric:tabular-nums;white-space:nowrap}
.stamp{color:var(--mut);font-size:.8rem;margin:0 0 .6rem}
.find{background:var(--tile);border:1px solid var(--line);border-left:4px solid #f97316;border-radius:16px;padding:14px 18px;margin:.4rem 0 1rem}
.find b{font-size:1.05rem}.find p{margin:.35rem 0 0;color:var(--mut)}
div[data-testid="stTabs"] [role="tablist"]{gap:4px;border-bottom:1px solid var(--line);overflow-x:auto;scrollbar-width:none}
div[data-testid="stTabs"] [role="tab"]{padding:8px 14px;border-radius:10px 10px 0 0;font-weight:600}
div[data-testid="stTabs"] [role="tab"] p{font-size:.95rem}
iframe{border:0}
@media (max-width:560px){.hero{gap:6px;margin:0 0 .4rem;flex-wrap:nowrap}.hero p{display:none}.h1x{display:none}.hero h1{font-size:1.3rem}.live{padding:3px 9px;font-size:.72rem;margin-right:38px}.kpis{display:none}.stamp{margin:.2rem 0 .3rem;font-size:.75rem}
 div[data-testid="stTabs"] [role="tab"]{padding:8px 10px} div[data-testid="stTabs"] [role="tab"] p{font-size:.9rem}
 [data-testid="stButtonGroup"] button{padding:4px 10px;min-height:2rem} [data-testid="stButtonGroup"] button p{font-size:.85rem}}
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
:root{{--primary-text-color:#e6edf3;--secondary-text-color:#93a4b4;--divider-color:#2a3744;--primary-color:#38bdf8;
--secondary-background-color:#1b2531;--card-background-color:#141c25;--disabled-text-color:#6b7b8a;--line:#25313d;color-scheme:dark}}
html.light{{--strom:rgba(15,27,38,.55);--primary-text-color:#0f1b26;--secondary-text-color:#5b6b7b;--divider-color:#d5dde6;--primary-color:#0284c7;
--secondary-background-color:#f1f4f8;--card-background-color:#ffffff;--disabled-text-color:#9aa7b4;--line:#dfe5ec;color-scheme:light}}
html,body{{margin:0;background:transparent;overflow:hidden}}
body{{color:var(--primary-text-color);font-family:"Source Sans Pro","Source Sans 3",system-ui,-apple-system,"Segoe UI",sans-serif;padding:1px}}
ha-card{{display:block;background:var(--card-background-color);border:1px solid var(--line);border-radius:16px;overflow:hidden}}
html.light ha-card{{box-shadow:0 1px 2px rgba(15,27,38,.05),0 4px 14px rgba(15,27,38,.05)}} ha-icon{{display:none}}
</style></head><body><{tag} id="c"></{tag}>
<script>
(function(){{const r=document.documentElement;function lum(c){{const m=(c||"").match(/\\d+(\\.\\d+)?/g);if(!m)return null;return (0.299*m[0]+0.587*m[1]+0.114*m[2])/255}}
function sync(){{let l=null;try{{const app=parent.document.querySelector(".stApp");if(app)l=lum(getComputedStyle(app).backgroundColor)}}catch(e){{}}
if(l===null)l=matchMedia("(prefers-color-scheme: light)").matches?1:0;r.classList.toggle("light",l>0.5)}}sync();setInterval(sync,800)}})();
</script>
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
const c=document.getElementById("c");c.setConfig({{}});
function draw(){{c.hass={{states:DATA.states,callWS}};
  const root=c.shadowRoot, svg=root&&root.querySelector('svg[viewBox="0 0 1000 560"]');
  if(!svg||innerWidth>=720||!c._floor)return;
  const cfg=c._cfg, fl=(cfg.floors||[]).map(f=>c._floor(f)), f1=v=>(v==null||isNaN(v))?"–":Number(v).toFixed(1).replace(".",",");
  const hk=cfg.hk_pump?c._on(cfg.hk_pump):fl.some(f=>f.open>0), P=(cls,on)=>`pipe ${{cls}}${{on?" flow":""}}`;
  // Etagen-Teil der Querformat-Grafik entfernen
  svg.querySelectorAll("rect.box,path,text,g.room").forEach(el=>{{
    const x=el.getAttribute("x"), d=el.getAttribute("d")||"";
    if(el.matches("g.room")||x==="690"||x==="706"||x==="976"||/H690|M690|^M540 245 H650|^M630 /.test(d))el.remove();}});
  const BX=[44,44,44], BW=554, BH=74, GAP=16, Y0=548, VR=630, RR=12, YR=526;
  const n=fl.length, yb=k=>Y0+k*(BH+GAP), lastV=yb(n-1)+22, lastR=yb(n-1)+BH-20;
  let g=`<path class="${{P("vl",hk)}}" d="M540 245 H${{VR}} V${{lastV}}"/>
         <path class="${{P("rl",hk)}}" d="M${{RR}} ${{lastR}} V${{YR}} H612 V305 H540"/>`;
  fl.forEach((f,k)=>{{const x=BX[k]??16, y=yb(k), on=hk&&f.open>0;
    const BR=x+BW, dots=f.rooms.map((r,q)=>`<circle class="dot${{r.v?" open":""}}" cx="${{x+268+q*18}}" cy="${{y+53}}" r="5.5"/>`).join("");
    g+=`<path class="${{P("vl",on)}}" d="M${{VR}} ${{y+22}} H${{BR}}"/><path class="${{P("rl",on)}}" d="M${{x}} ${{y+BH-20}} H${{RR}}"/>
      <rect class="box${{on?" hot":""}}" x="${{x}}" y="${{y}}" width="${{BW}}" height="${{BH}}" rx="14"/>${{dots}}
      <text class="h2" x="${{x+18}}" y="${{y+32}}" style="font-size:21px">${{f.name}}</text>
      <text class="small" x="${{x+18}}" y="${{y+58}}" style="font-size:16px"><tspan class="${{f.open?"accent":""}}">${{f.open}} von ${{f.valves}}</tspan> Kreise offen</text>
      <text x="${{BR-18}}" y="${{y+50}}" text-anchor="end" style="font-size:32px;font-weight:700">${{f1(f.avg)}}°</text>`;}});
  g+=`<circle cx="${{VR}}" cy="${{lastV}}" r="0"/>`;
  svg.insertAdjacentHTML("beforeend",g);
  svg.setAttribute("viewBox",`0 2 652 ${{yb(n-1)+BH+8-2}}`);
  const st=document.createElement("style");
  st.textContent=`.rg{{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;padding:2px 8px 10px}} .rh{{grid-column:1/-1;font-size:12px;font-weight:600;color:var(--secondary-text-color);margin-top:6px}}
  .rc{{position:relative;border-radius:8px;padding:4px 6px;background:var(--secondary-background-color);font-size:11px;color:var(--secondary-text-color)}}
  .rc i{{position:absolute;right:7px;top:7px;width:8px;height:8px;border-radius:50%;background:var(--divider-color)}} .rc i.o{{background:#ffb74d}}
  .lg{{font-size:11px;color:var(--secondary-text-color);padding:0 10px 4px}} .lg i{{display:inline-block;width:8px;height:8px;border-radius:50%;margin:0 4px 0 10px;background:var(--divider-color)}} .lg i.o{{background:#ffb74d;margin-left:0}}
  .rc b{{display:block;font-size:14px;color:var(--primary-text-color)}} .rc small{{font-weight:400;color:var(--secondary-text-color)}}`;
  const box=document.createElement("div");
  box.innerHTML=`<div class="lg"><i class="o"></i>Stellmotor auf<i></i>zu</div><div class="rg">${{fl.map(f=>`<div class="rh">${{f.name}}</div>`+f.rooms.map(r=>`<div class="rc"><i class="${{r.v?"o":""}}"></i>${{r.name}}<b>${{f1(r.ist)}}° <small>/ ${{f1(r.soll)}}</small></b></div>`).join("")).join("")}}</div>`;
  root.appendChild(st);svg.parentNode.appendChild(box);
}}
function fit(){{try{{if(frameElement){{const h=Math.ceil(document.documentElement.getBoundingClientRect().height)+2;if(Math.abs(frameElement.offsetHeight-h)>2)frameElement.style.height=h+"px";}}}}catch(e){{}}}}
new ResizeObserver(fit).observe(document.body);setTimeout(fit,300);
draw();let lw=innerWidth;addEventListener("resize",()=>{{if((innerWidth<720)!==(lw<720)){{lw=innerWidth;draw();}}}});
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
st.markdown('<div class="hero"><div><h1>Wärmepumpe<span class="h1x"> · Live & Historie</span></h1>'
            '<p>Stiebel Eltron WPL 17 ACS classic · HSBC 200 VM3 (WPM 3) · Fußbodenheizung</p></div>'
            '<div class="live"><i></i>Live · nur lesend</div></div>', unsafe_allow_html=True)


@st.fragment(run_every="30s")
def live_block():
    s = get_states()
    n = lambda i: (s.get(i) or {}).get("state")
    on = lambda i: n(i) == "on"
    mode = ("Warmwasser" if on(C.DHW_MODE) else "Heizen") if on(C.COMPRESSOR) else "Pause"
    mc = {"Heizen": "#f97316", "Warmwasser": "#ef4444", "Pause": "#94a3b8"}[mode]
    k = [
        (fmt(n("sensor.stiebel_eltron_isg_outdoor_temperature")) + " °C", "Außen", "#3b82f6"),
        (mode, "Betrieb", mc),
        (fmt(n("sensor.energiemeter_warmepumpe_total_active_power"), 0) + " W", "Leistung", "#f59e0b"),
        (fmt(n("sensor.stiebel_eltron_isg_actual_temperature_hk_1")) + " / " + fmt(n("sensor.stiebel_eltron_isg_target_temperature_hk_1")) + " °C", "Puffer ist / soll", "#06b6d4"),
        (fmt(n(C.WATER)) + " °C", "Warmwasser", "#22c55e"),
        (fmt(n("sensor.stiebel_eltron_isg_actual_temperature_fek")) + " °C", "FEK Flur EG", "#94a3b8"),
    ]
    stamp = max((v.get("last_updated") or "" for v in s.values()), default="")
    st.markdown('<div class="kpis">' + "".join(f'<div class="k" style="--c:{c}"><span>{esc(l)}</span><b>{esc(v)}</b></div>' for v, l, c in k) + "</div>"
                '<div class="stamp">Stand ' + (pd.Timestamp(stamp).tz_convert(C.TZ).strftime("%d.%m.%Y, %H:%M:%S") if stamp else "–") + " · aktualisiert alle 30 s</div>", unsafe_allow_html=True)
    st.iframe(card_html("wp-anlage-card", s, {}, ""), height="content")


tab_a, tab_v, tab_w, tab_s, tab_e, tab_i = st.tabs(["Anlage", "Verlauf", "WW-Befund", "Strom", "Effizienz", "Steckbrief"])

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
    for eid, name, color, ax in sorted(C.SERIES, key=lambda s: s[3] != "p"):  # Leistung zuerst = im Hintergrund
        g = h[h.entity == eid].sort_values("time")
        if g.empty:
            continue
        x = g["time"].dt.tz_convert(C.TZ) if g["time"].dt.tz is not None else g["time"]
        if ax == "p":
            fig.add_trace(go.Scatter(x=x, y=g["value"], name=name, yaxis="y2", fill="tozeroy", line=dict(width=0, color=color), fillcolor="rgba(255,179,0,.25)", hovertemplate="%{y:.0f} W"))
        else:
            dash = "dash" if "target" in eid else ("dot" if "esp8266" in eid else None)
            shape = "hv" if "target" in eid else "spline"
            fig.add_trace(go.Scatter(x=x, y=g["value"], name=name, line=dict(width=2, color=color, dash=dash, shape=shape), hovertemplate="%{y:.1f} °C"))
    fig.update_layout(height=500, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(size=12)),
                      xaxis=dict(tickformat="%d.%m.\n%H:%M" if res == "Stundenmittel" else "%d.%m.\n%Y", hoverformat="%d.%m. %H:%M" if res == "Stundenmittel" else "%d.%m.%Y"), yaxis=dict(title="°C"), yaxis2=dict(title="W", overlaying="y", side="right", rangemode="tozero", showgrid=False, tickformat=".0f"))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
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
        f2.update_layout(barmode="group", height=380, margin=dict(l=10, r=10, t=10, b=10),
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.12, yanchor="top", x=0),
                         xaxis=dict(tickformat="%m/%y"), yaxis=dict(title="kWh pro Tag (Monatsmittel)"), hovermode="x unified")
        st.plotly_chart(f2, width="stretch", config={"displayModeBar": False})
        st.caption("Warmwasser-Bedarf ist übers Jahr etwa gleich. Steigt die WW-Wärme nur in Monaten mit Heizbetrieb deutlich an, "
                   "fließt Speicherwärme in den Heizkreis ab. ISG-Zähler (Wärme = Schätzung des WPM), Tage mit Zählersprüngen herausgefiltert.")

with tab_s:
    st.iframe(card_html("wp-strom-card", get_states(), daily_payload(), ""), height="content")

with tab_e:
    st.iframe(card_html("wp-waerme-card", get_states(), daily_payload(), ""), height="content")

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

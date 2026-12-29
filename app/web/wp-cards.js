/* WP Anlage Card – Live-Flussbild der Stiebel-Eltron-Anlage (Dani)
 * Eigene Lovelace-Karte, keine Fremd-Abhängigkeit.
 * type: custom:wp-anlage-card
 */
const WP_DEFAULTS = {
  power: "sensor.energiemeter_warmepumpe_total_active_power",
  outdoor: "sensor.stiebel_eltron_isg_outdoor_temperature",
  compressor: "binary_sensor.stiebel_eltron_isg_compressor",
  heating: "binary_sensor.stiebel_eltron_isg_is_heating",
  dhw: "binary_sensor.stiebel_eltron_isg_is_heating_boiler",
  defrost: "binary_sensor.stiebel_eltron_isg_evaporator_defrost",
  nhz: "binary_sensor.stiebel_eltron_isg_nhz_stages_running",
  error_status: "binary_sensor.stiebel_eltron_isg_error_status",
  error_text: "sensor.stiebel_eltron_isg_active_error",
  hp_high: "sensor.stiebel_eltron_isg_high_pressure_wp1",
  hp_low: "sensor.stiebel_eltron_isg_low_pressure_wp1",
  hot_gas: "sensor.stiebel_eltron_isg_hot_gas_temperature_wp1",
  flow_wp: "sensor.stiebel_eltron_isg_flow_temperature_wp",
  return_wp: "sensor.stiebel_eltron_isg_return_temperature_wp1",
  dhw_ist: "sensor.stiebel_eltron_isg_actual_temperature_water",
  dhw_soll: "sensor.stiebel_eltron_isg_target_temperature_water",
  buffer_ist: "sensor.stiebel_eltron_isg_actual_temperature_buffer",
  buffer_soll: "sensor.stiebel_eltron_isg_target_temperature_buffer",
  pump_hk1: "binary_sensor.stiebel_eltron_isg_pump_hk1",
  // Heizkreispumpe läuft dauerhaft und hat kein ISG-Signal: Fluss = mind. ein FBH-Ventil offen
  hk_pump: null,
  hk1_ist: "sensor.stiebel_eltron_isg_actual_temperature_hk_1",
  hk1_soll: "sensor.stiebel_eltron_isg_target_temperature_hk_1",
  fbh_vl: "sensor.esp8266_fbh_vorlauf_hk1",
  fbh_rl: "sensor.esp8266_fbh_rucklauf_hk1",
  volume: "sensor.stiebel_eltron_isg_volume_stream",
  pressure: "sensor.stiebel_eltron_isg_heater_pressure",
  sg_ready: "sensor.stiebel_eltron_isg_sg_ready_state",
  fek_ist: "sensor.stiebel_eltron_isg_actual_temperature_fek",
  fek_soll: "sensor.stiebel_eltron_isg_target_temperature_fek",
  wp_name: "WPL 17 ACS",
  dhw_liter: 168,
  buffer_liter: 100,
  storage_name: "HSBC 200",
  flow_wp1: "sensor.stiebel_eltron_isg_flow_temperature_wp1",
  vol_wp: "sensor.stiebel_eltron_isg_volume_stream_wp1",
  prod_hz_total: "sensor.stiebel_eltron_isg_produced_heating_total",
  prod_ww_total: "sensor.stiebel_eltron_isg_produced_water_heating_total",
  cons_hz_total: "sensor.stiebel_eltron_isg_consumed_heating_total",
  cons_ww_total: "sensor.stiebel_eltron_isg_consumed_water_heating_total",
  prod_hz: "sensor.stiebel_eltron_isg_produced_heating_today",
  prod_ww: "sensor.stiebel_eltron_isg_produced_water_heating_today",
  cons_hz: "sensor.stiebel_eltron_isg_consumed_heating_today",
  cons_ww: "sensor.stiebel_eltron_isg_consumed_water_heating_today",
  floors: [
    {
      name: "Dachgeschoss",
      rooms: [
        { name: "Bad", climate: "climate.hmip_access_point_bad", valve: "binary_sensor.ventil_bad" },
        { name: "Fritz+Tom", climate: "climate.hmip_access_point_fritz_und_tom", valve: "binary_sensor.ventil_fritz_und_tom" },
        { name: "Bruno", climate: "climate.hmip_access_point_bruno", valve: "binary_sensor.ventil_bruno" },
        { name: "Schlafen", climate: "climate.hmip_access_point_schlafen", valve: "binary_sensor.ventil_schlafen" },
        { name: "Flur DG", climate: "climate.hmip_access_point_flur_dg", valve: "binary_sensor.ventil_flur_dg" },
      ],
    },
    {
      name: "Erdgeschoss",
      rooms: [
        { name: "Wohnen", climate: "climate.hmip_access_point_wohnzimmer", valve: "binary_sensor.ventil_wohnzimmer" },
        { name: "Küche", climate: "climate.hmip_access_point_kuchenstudio", valve: "binary_sensor.ventil_kuche" },
        { name: "Flur", climate: "climate.hmip_access_point_flur", valve: "binary_sensor.ventil_flur" },
        { name: "Gäste WC", climate: "climate.hmip_access_point_gaste_wc", valve: "binary_sensor.ventil_gaste_wc" },
      ],
    },
    {
      name: "Untergeschoss",
      rooms: [
        { name: "Büro", climate: "climate.hmip_access_point_buro", valve: "binary_sensor.ventil_buro" },
        { name: "Keller Flur", climate: "climate.hmip_access_point_keller", valve: "binary_sensor.ventil_keller" },
        { name: "Kellerbad", climate: "climate.kellerbad_hmip_access_point_kellerbad", valve: "binary_sensor.ventil_kellerbad" },
      ],
    },
  ],
};

class WpAnlageCard extends HTMLElement {
  setConfig(config) {
    this._cfg = Object.assign({}, WP_DEFAULTS, config || {});
    this._sig = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const ids = this._watched();
    let sig = "";
    for (const id of ids) {
      const s = hass.states[id];
      sig += id + "=" + (s ? s.last_updated : "-") + ";";
    }
    if (sig === this._sig) return;
    this._sig = sig;
    this._render();
  }

  _watched() {
    if (this._ids) return this._ids;
    const c = this._cfg;
    const ids = [];
    for (const [k, v] of Object.entries(c)) if (typeof v === "string" && v.includes(".")) ids.push(v);
    for (const f of c.floors || []) for (const r of f.rooms) { ids.push(r.climate); if (r.valve) ids.push(r.valve); }
    this._ids = ids;
    return ids;
  }

  // ---------- helpers ----------
  _s(id) { return id && this._hass.states[id]; }
  _on(id) { const s = this._s(id); return !!s && s.state === "on"; }
  _n(id) { const s = this._s(id); if (!s) return NaN; const v = parseFloat(s.state); return isNaN(v) ? NaN : v; }
  _f(v, d = 1) {
    if (v === null || v === undefined || isNaN(v)) return "–";
    return Number(v).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d });
  }
  _t(id, d = 1) { return this._f(this._n(id), d); }
  _tc(t) {
    // Temperatur -> Farbe (20 °C blau ... 55 °C orange)
    if (isNaN(t)) return "rgb(120,120,120)";
    const x = Math.max(0, Math.min(1, (t - 20) / 35));
    const a = [66, 165, 245], b = [255, 112, 67];
    return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * x)).join(",")})`;
  }
  _tank(id, x, y, w, h, title, liter, ist, soll, sub, hot) {
    const top = this._tc(ist), bot = this._tc(isNaN(ist) ? ist : ist - 10);
    const coil = id === "ww"
      ? `<path class="coil" d="M${x + 26} ${y + h - 14} ${Array.from({ length: 3 }, (_, i) => `L${x + w - 26} ${y + h - 18 - i * 7} L${x + 26} ${y + h - 22 - i * 7}`).join(" ")}"/>`
      : "";
    return `
    <defs><linearGradient id="g_${id}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${top}" stop-opacity=".55"/>
      <stop offset="1" stop-color="${bot}" stop-opacity=".30"/>
    </linearGradient></defs>
    <rect class="tank${hot ? " hot" : ""}" x="${x}" y="${y}" width="${w}" height="${h}" rx="${Math.min(w, h) / 2.6}" fill="url(#g_${id})"/>
    ${coil}
    <text class="h2" x="${x + w / 2}" y="${y + 24}" text-anchor="middle">${title}</text>
    <text class="tiny" x="${x + w / 2}" y="${y + 40}" text-anchor="middle">${liter} l</text>
    <text class="big" x="${x + w / 2}" y="${y + (coil ? 76 : h / 2 + 18)}" text-anchor="middle">${this._f(ist)} °C</text>
    <text class="small" x="${x + w / 2}" y="${y + (coil ? 96 : h / 2 + 38)}" text-anchor="middle">Soll ${this._f(soll)} °C</text>
    ${sub ? `<text class="small ${sub.cls}" x="${x + w / 2}" y="${y + h - 12}" text-anchor="middle">${sub.txt}</text>` : ""}`;
  }

  _esc(t) { return String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  _wpState() {
    const c = this._cfg;
    if (this._on(c.defrost)) return { txt: "Abtauen", cls: "defrost" };
    if (this._on(c.nhz)) return { txt: "Heizstab", cls: "nhz" };
    if (this._on(c.compressor) && this._on(c.dhw)) return { txt: "Warmwasser", cls: "dhw" };
    if (this._on(c.compressor)) return { txt: "Heizen", cls: "heat" };
    return { txt: "Bereit", cls: "idle" };
  }

  _sgText() {
    const v = this._s(this._cfg.sg_ready);
    const map = { "1": "EVU-Sperre", "2": "Normal", "3": "PV-Boost", "4": "PV-Max" };
    return v ? map[v.state] || v.state : "–";
  }

  _floor(f) {
    let sum = 0, n = 0, open = 0, valves = 0;
    const rooms = f.rooms.map((r) => {
      const s = this._s(r.climate);
      const ist = s ? parseFloat(s.attributes.current_temperature) : NaN;
      const soll = s ? parseFloat(s.attributes.temperature) : NaN;
      if (!isNaN(ist)) { sum += ist; n++; }
      let v = null;
      if (r.valve && this._s(r.valve)) { valves++; v = this._on(r.valve); if (v) open++; }
      let cls = "ok";
      if (!isNaN(ist) && !isNaN(soll)) {
        if (ist < soll - 0.5) cls = "cold";
        else if (ist > soll + 1.0) cls = "warm";
      }
      return { ...r, ist, soll, v, cls };
    });
    return { name: f.name, avg: n ? sum / n : NaN, open, valves, rooms };
  }

  _cop() {
    // Momentan-COP aus Volumenstrom x Spreizung an der WP / Stromaufnahme
    const c = this._cfg;
    if (!this._on(c.compressor) || this._on(c.defrost) || this._on(c.nhz)) return null;
    const el = this._n(c.power) / 1000;
    const dt = this._n(c.flow_wp1) - this._n(c.return_wp);
    const q = (this._n(c.vol_wp) * dt * 4.18) / 60;
    if (isNaN(el) || isNaN(q) || el < 0.2 || dt <= 0) return null;
    const cop = q / el;
    return cop > 0 && cop < 10 ? { cop, q } : null;
  }
  _jaz() {
    const c = this._cfg;
    const p = this._n(c.prod_hz_total) + this._n(c.prod_ww_total);
    const e = this._n(c.cons_hz_total) + this._n(c.cons_ww_total);
    if (isNaN(p) || isNaN(e) || e <= 0) return null;
    return p / e;
  }
  _az() {
    const c = this._cfg;
    const p = this._n(c.prod_hz) + this._n(c.prod_ww);
    const e = this._n(c.cons_hz) + this._n(c.cons_ww);
    if (isNaN(p) || isNaN(e) || e < 1) return null;
    return p / e;
  }

  // ---------- render ----------
  _render() {
    if (!this._hass || !this.shadowRoot) return;
    const c = this._cfg;
    const comp = this._on(c.compressor);
    const dhw = this._on(c.dhw);
    const pump = this._on(c.pump_hk1);
    const st = this._wpState();
    const kw = this._n(c.power) / 1000;
    const bufIst = this._n(c.buffer_ist), bufSoll = this._n(c.buffer_soll);
    const bufDiff = bufIst - bufSoll;
    const floors = (c.floors || []).map((f) => this._floor(f));
    const hk = c.hk_pump ? this._on(c.hk_pump) : floors.some((f) => f.open > 0);
    const az = this._az();
    const cop = this._cop();
    const jaz = this._jaz();
    const err = this._on(c.error_status);
    const e = (id) => `data-e="${this._esc(id)}"`;

    // Leitungen: Erzeuger -> WW oder Puffer
    const toWW = comp && dhw;
    const toBuf = comp && !dhw;

    const fl = (cls, flow) => `pipe ${cls}${flow ? " flow" : ""}`;

    // Etagen-Boxen
    const fy = [20, 205, 390];
    const fh = [170, 170, 120];
    let floorSvg = "";
    floors.forEach((f, i) => {
      const y = fy[i] ?? 20 + i * 185, h = fh[i] ?? 150;
      const active = hk && f.open > 0;
      floorSvg += `
        <path class="${fl("vl", active)}" d="M650 ${y + 40} H690"/>
        <path class="${fl("rl", active)}" d="M690 ${y + h - 30} H630"/>
        <rect class="box${active ? " hot" : ""}" x="690" y="${y}" width="300" height="${h}" rx="12"/>
        <text class="h2" x="706" y="${y + 26}">${this._esc(f.name)}</text>
        <text class="small" x="976" y="${y + 26}" text-anchor="end">Kreise offen <tspan class="${f.open ? "accent" : ""}">${f.open} von ${f.valves}</tspan></text>
        <text class="small" x="706" y="${y + 48}">Räume Ø <tspan class="val">${this._f(f.avg)} °C</tspan></text>`;
      f.rooms.forEach((r, k) => {
        const col = k % 3, row = Math.floor(k / 3);
        const rx = 706 + col * 95, ry = y + 76 + row * 42;
        floorSvg += `
          <g class="room" ${e(r.climate)}>
            <rect class="chip ${r.cls}" x="${rx - 6}" y="${ry - 16}" width="90" height="36" rx="7"/>
            <circle class="dot${r.v ? " open" : ""}" cx="${rx + 74}" cy="${ry - 5}" r="4"/>
            <text class="tiny" x="${rx}" y="${ry - 2}">${this._esc(r.name)}</text>
            <text class="rv" x="${rx}" y="${ry + 14}">${this._f(r.ist)}°<tspan class="tiny"> / ${this._f(r.soll)}</tspan></text>
          </g>`;
      });
    });

    const svg = `
<svg viewBox="0 0 1000 560" preserveAspectRatio="xMidYMid meet">
  <!-- Erzeuger -> Verteiler -->
  <path class="${fl("vl", comp)}" d="M210 245 H300"/>
  <path class="${fl("vl", toWW)} ${dhw ? "" : "idle"}" d="M300 245 V158"/>
  <path class="${fl("vl", toBuf)} ${dhw ? "idle" : ""}" d="M300 245 H390"/>
  <path class="${fl("rl", comp)}" d="M390 305 H210"/>
  <!-- MAG (Membranausdehnungsgefäß) am Rücklauf WP -->
  <g ${e(c.pressure)}>
    <path class="magpipe" d="M300 305 V350"/>
    <ellipse class="mag" cx="300" cy="370" rx="16" ry="20"/>
    <path class="magmem" d="M284 370 H316"/>
    <text class="tiny" x="324" y="366">MAG</text>
    <text class="tiny" x="324" y="381"><tspan class="val">${this._t(c.pressure, 2)}</tspan> bar</text>
  </g>
  <!-- 3-Wege-Ventil -->
  <g ${e(c.dhw)}>
    <path class="v3 on" d="M287 232 L300 245 L287 258 Z"/>
    <path class="v3${dhw ? " on" : ""}" d="M287 232 L313 232 L300 245 Z"/>
    <path class="v3${dhw ? "" : " on"}" d="M313 232 L300 245 L313 258 Z"/>
    <text class="tiny" x="320" y="218">3-Wege-Ventil</text>
    <text class="tiny" x="320" y="232">→ <tspan class="val">${dhw ? "Warmwasser" : "Puffer"}</tspan></text>
  </g>

  <!-- Puffer -> HK1 -->
  <path class="${fl("vl", hk)}" d="M540 245 H650 V${fy[0] + 40} M650 245 V${fy[2] + 40}"/>
  <path class="${fl("rl", hk)}" d="M630 ${fy[0] + 140} V${fy[2] + 90} M630 305 H540"/>

  <!-- Wärmepumpe -->
  <g ${e(c.power)}>
    <rect class="box wp ${st.cls}" x="20" y="140" width="190" height="230" rx="14"/>
    <text class="h1" x="115" y="166" text-anchor="middle">${this._esc(c.wp_name)}</text>
    <text class="tiny" x="115" y="182" text-anchor="middle">Wärmepumpe außen</text>
    <g transform="translate(115 230) scale(1.45)"><g class="fan${comp ? " spin" : ""}">
      <circle r="26" class="fanring"/>
      ${[0, 120, 240].map((a) => `<path transform="rotate(${a})" d="M0 -3 C 3 -9, 11 -17, 7 -23 C 2 -25, -5 -21, -4 -13 C -3.5 -8, -2 -5, 0 -3 Z" class="blade"/>`).join("")}
      <circle r="3" class="hub"/>
    </g></g>
    <text class="big" x="115" y="302" text-anchor="middle">${this._f(kw, 2)} kW</text>
    <text class="state ${st.cls}" x="115" y="323" text-anchor="middle">${st.txt}</text>
    <text class="small" x="115" y="343" text-anchor="middle" ${e(c.outdoor)}>Außen ${this._t(c.outdoor)} °C</text>
    <text class="tiny" x="115" y="361" text-anchor="middle" ${e(c.hp_high)}>HD ${this._t(c.hp_high)} · ND ${this._t(c.hp_low)} bar</text>
  </g>
  <!-- Verdichter (außerhalb der WP-Box) -->
  <g ${e(c.compressor)}>
    <path class="link" d="M115 96 V140"/>
    <g transform="translate(115 62)" class="comp${comp ? " run" : ""}">
      <circle r="21" class="compring"/>
      <path d="M-15 -14 L17 -6 M-15 14 L17 6" class="compline"/>
    </g>
    <text class="tiny" x="145" y="58">Verdichter</text>
    <text class="tiny" x="145" y="74" ${e(c.hot_gas)}>Heißgas <tspan class="val">${this._t(c.hot_gas, 0)} °C</tspan></text>
  </g>
  <text class="vlt" x="222" y="235" ${e(c.flow_wp)}>${this._t(c.flow_wp)} °C</text>
  <text class="rlt" x="222" y="325" ${e(c.return_wp)}>${this._t(c.return_wp)} °C</text>

  <!-- Warmwasser (Speicher) -->
  <g ${e(c.dhw_ist)}>
    ${this._tank("ww", 225, 8, 150, 150, "Warmwasser", c.dhw_liter, this._n(c.dhw_ist), this._n(c.dhw_soll), null, dhw)}
  </g>

  <!-- Puffer (Speicher) -->
  <g ${e(c.buffer_ist)}>
    ${this._tank("buf", 390, 190, 150, 160, "Puffer", c.buffer_liter, bufIst, bufSoll, isNaN(bufDiff) ? null : { txt: (bufDiff >= 0 ? "+" : "") + this._f(bufDiff) + " K zum Soll", cls: bufDiff < -0.5 ? "coldtxt" : "accent" }, toBuf)}
  </g>
  <text class="tiny" x="465" y="364" text-anchor="middle">${this._esc(c.storage_name)} · Integralspeicher</text>

  <!-- Heizkreis 1 -->
  <g ${e(c.hk_pump || c.fbh_vl)}>
    <circle class="pump${hk ? " run" : ""}" cx="598" cy="245" r="15"/>
    <path class="pumptri" d="M592.5 237.5 L607 245 L592.5 252.5 Z"/>
  </g>
  <text class="h3" x="380" y="392">Heizkreis 1</text>
  <text class="small" x="380" y="414" ${e(c.hk1_ist)}>Vorlauf Ist <tspan class="vlt">${this._t(c.hk1_ist)}</tspan> / Soll ${this._t(c.hk1_soll)} °C</text>
  <text class="small" x="380" y="436" ${e(c.fbh_vl)}>FBH-Verteiler <tspan class="vlt">${this._t(c.fbh_vl)}</tspan> → <tspan class="rlt" ${e(c.fbh_rl)}>${this._t(c.fbh_rl)} °C</tspan></text>

  ${floorSvg}

  <!-- Fußzeile -->
  <g class="foot">
    <text class="small" x="20" y="430" ${e(c.fek_ist)}>FEK Flur EG <tspan class="val">${this._t(c.fek_ist)}</tspan> / ${this._t(c.fek_soll)} °C</text>
    <text class="small" x="20" y="456" ${e(c.volume)}>Volumenstrom <tspan class="val">${this._t(c.volume, 1)} l/min</tspan> · Druck <tspan class="val">${this._t(c.pressure, 2)} bar</tspan></text>
    <text class="small" x="20" y="482" ${e(c.sg_ready)}>SG Ready <tspan class="${this._sgText() === "PV-Boost" ? "pv" : "val"}">${this._sgText()}</tspan></text>
    <text class="small" x="20" y="508" ${e(c.power)}>COP jetzt <tspan class="val">${cop ? this._f(cop.cop) : "–"}</tspan>${cop ? ` <tspan class="tiny">(≈ ${this._f(cop.q)} kW Wärme)</tspan>` : ""} · AZ heute <tspan class="val">${az ? this._f(az) : "–"}</tspan> · JAZ gesamt <tspan class="val">${jaz ? this._f(jaz) : "–"}</tspan></text>
  </g>
</svg>`;

    this.shadowRoot.innerHTML = `<style>${WpAnlageCard.css}</style><ha-card>${svg}</ha-card>`;
    this.shadowRoot.querySelectorAll("[data-e]").forEach((el) =>
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const id = el.getAttribute("data-e");
        this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
      })
    );
  }

  static get css() {
    return `
:host { --vl: #ff7043; --rl: #42a5f5; --acc: #ffb74d; --cold: #64b5f6; --warm: #ef5350; --pv: #9ccc65; }
ha-card { padding: 8px; overflow: hidden; }
svg { width: 100%; height: auto; display: block; font-family: var(--ha-font-family-body, var(--paper-font-body1_-_font-family, sans-serif)); }
text { fill: var(--primary-text-color); }
[data-e] { cursor: pointer; }
.h1 { font-size: 17px; font-weight: 600; }
.h2 { font-size: 15px; font-weight: 600; }
.h3 { font-size: 13px; font-weight: 600; }
.big { font-size: 24px; font-weight: 600; }
.small { font-size: 12.5px; fill: var(--secondary-text-color); }
.tiny { font-size: 11px; fill: var(--secondary-text-color); }
.rv { font-size: 14px; font-weight: 600; }
.val { fill: var(--primary-text-color); font-weight: 600; }
.accent { fill: var(--acc); font-weight: 600; }
.coldtxt { fill: var(--cold); font-weight: 600; }
.pv { fill: var(--pv); font-weight: 600; }
.vlt { fill: var(--vl); font-weight: 600; font-size: 13px; }
.rlt { fill: var(--rl); font-weight: 600; font-size: 13px; }
.box { fill: var(--secondary-background-color, rgba(127,127,127,.08)); stroke: var(--divider-color, rgba(127,127,127,.35)); stroke-width: 1.5; }
.box.hot { stroke: var(--vl); }
.tank { stroke: var(--divider-color, rgba(127,127,127,.35)); stroke-width: 2; }
.tank.hot { stroke: var(--vl); stroke-width: 2.5; }
.coil { fill: none; stroke: rgba(255,255,255,.22); stroke-width: 2; stroke-linejoin: round; }
.box.wp.heat, .box.wp.dhw { stroke: #66bb6a; stroke-width: 2.5; }
.box.wp.defrost { stroke: var(--rl); stroke-width: 2.5; }
.box.wp.nhz { stroke: var(--warm); stroke-width: 2.5; }
.state { font-size: 15px; font-weight: 600; fill: var(--secondary-text-color); }
.state.heat, .state.dhw { fill: var(--vl); }
.state.defrost { fill: var(--rl); }
.state.nhz { fill: var(--warm); }
.pipe { fill: none; stroke-width: 4; stroke-linecap: round; stroke-dasharray: 10 7; opacity: .35; }
.pipe.vl { stroke: var(--vl); }
.pipe.rl { stroke: var(--rl); }
.pipe.flow { opacity: 1; animation: flow 1.2s linear infinite; }
.pipe.idle { stroke: var(--divider-color, #777); }
@keyframes flow { to { stroke-dashoffset: -17; } }
.node { fill: var(--card-background-color, #222); stroke: var(--primary-text-color); stroke-width: 2; }
.fanring { fill: none; stroke: var(--divider-color, #777); stroke-width: 2; }
.blade { fill: var(--secondary-text-color); }
.hub { fill: var(--primary-text-color); }
.fan.spin { animation: spin 1.6s linear infinite; transform-box: fill-box; transform-origin: center; }
@keyframes spin { to { transform: rotate(360deg); } }
.link { stroke: var(--divider-color, #777); stroke-width: 2; stroke-dasharray: 3 4; fill: none; }
.mag { fill: rgba(239,83,80,.22); stroke: #ef5350; stroke-width: 2; }
.magmem { stroke: #ef5350; stroke-width: 1.5; stroke-dasharray: 3 3; }
.magpipe { stroke: var(--rl); stroke-width: 3; opacity: .8; }
.v3 { fill: var(--card-background-color, #222); stroke: var(--primary-text-color); stroke-width: 1.8; stroke-linejoin: round; }
.v3.on { fill: var(--vl); }
.compring { fill: var(--card-background-color, #222); stroke: var(--secondary-text-color); stroke-width: 2.5; }
.compline { fill: none; stroke: var(--secondary-text-color); stroke-width: 2.5; stroke-linecap: round; }
.comp.run .compring, .comp.run .compline { stroke: #66bb6a; }
.comp.run { animation: pulse 2s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: .55; } }
.pump { fill: var(--card-background-color, #222); stroke: var(--divider-color, #777); stroke-width: 2.5; }
.pump.run { stroke: var(--vl); fill: color-mix(in srgb, var(--vl) 14%, var(--card-background-color, #222)); }
.pumptri { fill: var(--secondary-text-color); stroke: none; stroke-linejoin: round; pointer-events: none; }
.pump.run ~ .pumptri { fill: var(--vl); }
.chip { fill: rgba(127,127,127,.08); stroke: none; }
.chip.cold { fill: rgba(100,181,246,.16); }
.chip.warm { fill: rgba(239,83,80,.16); }
.dot { fill: var(--divider-color, #777); }
.dot.open { fill: var(--acc); }
.errbox { fill: rgba(239,83,80,.18); stroke: var(--warm); }
.errtxt { fill: var(--warm); font-size: 13px; font-weight: 600; }
@media (prefers-reduced-motion: reduce) { .pipe.flow, .fan.spin, .comp.run { animation: none; } }
`;
  }

  getCardSize() { return 9; }
  getGridOptions() { return { columns: "full", rows: "auto", min_columns: 12 }; }
  static getStubConfig() { return {}; }
}

if (!customElements.get("wp-anlage-card")) customElements.define("wp-anlage-card", WpAnlageCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "wp-anlage-card", name: "WP Anlage (Flussbild)", description: "Live-Flussbild der Wärmepumpe mit Puffer, Warmwasser, Heizkreis und Etagen" });

/* ---------- WP Strom-Statistik (Shelly) ---------- */
class WpStromCard extends HTMLElement {
  setConfig(config) {
    this._c = Object.assign({ entity: "sensor.energiemeter_warmepumpe_total_active_energy", title: "Stromverbrauch Wärmepumpe (Shelly)", price: null }, config || {});
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  set hass(h) {
    this._hass = h;
    const now = Date.now();
    if (!this._last || now - this._last > 10 * 60 * 1000) { this._last = now; this._load(); }
    else if (this._data) this._render();
  }
  async _ws(period, start) {
    const r = await this._hass.callWS({ type: "recorder/statistics_during_period", start_time: start.toISOString(), statistic_ids: [this._c.entity], period, types: ["change"] });
    return (r[this._c.entity] || []).map((s) => ({ d: new Date(typeof s.start === "number" ? s.start : Date.parse(s.start)), v: s.change || 0 }));
  }
  async _load() {
    try {
      const t = new Date(); t.setHours(0, 0, 0, 0);
      const y = new Date(t); y.setDate(y.getDate() - 1);
      const [days, months] = await Promise.all([this._ws("day", y), this._ws("month", new Date(2000, 0, 1))]);
      this._data = { days, months, t };
      this._render();
    } catch (e) { this._err = String(e && e.message || e); this._render(); }
  }
  _f(v) {
    if (v == null) return "–";
    return v.toLocaleString("de-DE", { maximumFractionDigits: Math.abs(v) < 100 ? 1 : 0, minimumFractionDigits: Math.abs(v) < 100 ? 1 : 0 });
  }
  _render() {
    const c = this._c, h = this._hass, root = this.shadowRoot;
    if (!this._data) { root.innerHTML = `<ha-card><div class="pad">${this._err ? "Fehler: " + this._err : "Lade Statistik …"}</div></ha-card>`; return; }
    const { days, months, t } = this._data;
    const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
    const yd = new Date(t); yd.setDate(yd.getDate() - 1);
    const today = days.filter((d) => sameDay(d.d, t)).reduce((a, b) => a + b.v, 0);
    const yest = days.filter((d) => sameDay(d.d, yd)).reduce((a, b) => a + b.v, 0);
    const Y = t.getFullYear(), M = t.getMonth();
    const tab = {}; months.forEach((m) => { const k = m.d.getFullYear(); (tab[k] = tab[k] || Array(12).fill(null))[m.d.getMonth()] = m.v; });
    const mv = (yy, mm) => (tab[yy] ? tab[yy][mm] : null);
    const ysum = (yy) => (tab[yy] ? tab[yy].reduce((a, b) => a + (b || 0), 0) : null);
    const pm = M === 0 ? [Y - 1, 11] : [Y, M - 1];
    const st = h.states[c.entity];
    const total = st ? parseFloat(st.state) : null;
    const years = Object.keys(tab).map(Number).sort();
    const mn = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
    const kpi = [
      ["Heute", today], ["Gestern", yest],
      ["Dieser Monat", mv(Y, M)], ["Vormonat", mv(pm[0], pm[1])],
      ["Dieses Jahr", ysum(Y)], ["Vorjahr", ysum(Y - 1)],
      ["Vor 2 Jahren", ysum(Y - 2)], ["Zählerstand", total],
    ];
    const max = Math.max(1, ...months.map((m) => m.v));
    const cell = (v, cur) => v == null ? `<td class="na">–</td>` :
      `<td class="${cur ? "cur" : ""}" style="--p:${Math.round((v / max) * 100)}%">${this._f(v)}</td>`;
    root.innerHTML = `<style>${this._css()}</style><ha-card>
      <div class="hd"><ha-icon icon="mdi:meter-electric"></ha-icon><span>${c.title}</span></div>
      <div class="kpis">${kpi.map(([n, v]) => `<div class="k" data-e="1"><div class="n">${n}</div><div class="v">${this._f(v)}<small> kWh</small></div></div>`).join("")}</div>
      <div class="tw"><table>
        <thead><tr><th></th>${years.map((yy) => `<th>${yy}</th>`).join("")}</tr></thead>
        <tbody>${mn.map((n, i) => `<tr><th>${n}</th>${years.map((yy) => cell(mv(yy, i), yy === Y && i === M)).join("")}</tr>`).join("")}</tbody>
        <tfoot><tr><th>Jahr</th>${years.map((yy) => `<td>${this._f(ysum(yy))}</td>`).join("")}</tr></tfoot>
      </table></div>
      <div class="ft">kWh · aus der HA-Langzeitstatistik · Statistik ab ${years[0] || "–"}</div>
    </ha-card>`;
    root.querySelectorAll("[data-e]").forEach((el) => el.addEventListener("click", () =>
      this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: c.entity }, bubbles: true, composed: true }))));
  }
  _css() {
    return `
ha-card { padding: 16px; }
.pad { padding: 8px; }
.hd { display:flex; align-items:center; gap:10px; font-size:20px; font-weight:500; margin-bottom:14px; }
.hd ha-icon { color: var(--state-icon-color, #44739e); }
.kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(max(150px, calc(25% - 10px)), 1fr)); gap:10px; margin-bottom:16px; }
.k { background: var(--secondary-background-color, rgba(127,127,127,.12)); border-radius:12px; padding:10px 14px; cursor:pointer; }
.n { font-size:14px; color: var(--secondary-text-color); white-space:nowrap; }
.v { font-size:26px; font-weight:600; white-space:nowrap; line-height:1.3; }
.v small { font-size:14px; font-weight:400; color: var(--secondary-text-color); }
.tw { overflow-x:auto; }
table { width:100%; border-collapse:collapse; font-size:16px; font-variant-numeric: tabular-nums; }
th, td { padding:6px 10px; text-align:right; white-space:nowrap; }
thead th { font-weight:600; border-bottom:1px solid var(--divider-color); }
tbody th, tfoot th { text-align:left; font-weight:500; color: var(--secondary-text-color); }
tbody td { background: linear-gradient(90deg, rgba(255,167,38,.28) var(--p), transparent var(--p)); background-clip: padding-box; border-bottom:2px solid transparent; }
td.na { color: var(--disabled-text-color, #777); }
td.cur { outline:1px dashed var(--primary-color); outline-offset:-2px; }
tfoot td, tfoot th { font-weight:700; border-top:1px solid var(--divider-color); font-size:17px; color: var(--primary-text-color); }
.ft { margin-top:10px; font-size:12px; color: var(--secondary-text-color); }
`;
  }
  getCardSize() { return 10; }
  getGridOptions() { return { columns: "full", rows: "auto", min_columns: 12 }; }
  static getStubConfig() { return {}; }
}
if (!customElements.get("wp-strom-card")) customElements.define("wp-strom-card", WpStromCard);
window.customCards.push({ type: "wp-strom-card", name: "WP Stromverbrauch (Shelly)", description: "Verbrauch heute/Monat/Jahr und Monatstabelle aus der Langzeitstatistik" });

/* ---------- WP Wärme vs. Strom (ISG) ---------- */
class WpWaermeCard extends HTMLElement {
  setConfig(config) {
    this._c = Object.assign({
      title: "Wärme vs. Strom – Heizung & Warmwasser (ISG)",
      hz_heat: "sensor.stiebel_eltron_isg_produced_heating_total",
      hz_el: "sensor.stiebel_eltron_isg_consumed_heating_total",
      ww_heat: "sensor.stiebel_eltron_isg_produced_water_heating_total",
      ww_el: "sensor.stiebel_eltron_isg_consumed_water_heating_total",
      max_heat_day: 150, max_el_day: 60, months: 13,
    }, config || {});
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }
  set hass(h) {
    this._hass = h;
    const now = Date.now();
    if (!this._last || now - this._last > 15 * 60 * 1000) { this._last = now; this._load(); }
  }
  async _load() {
    const c = this._c, ids = [c.hz_heat, c.hz_el, c.ww_heat, c.ww_el];
    try {
      const r = await this._hass.callWS({ type: "recorder/statistics_during_period", start_time: new Date(2000, 0, 1).toISOString(), statistic_ids: ids, period: "day", types: ["change"] });
      const M = {}; const bad = {};
      const keys = ["hzw", "hze", "www", "wwe"];
      ids.forEach((id, i) => {
        const lim = i % 2 === 0 ? c.max_heat_day : c.max_el_day;
        (r[id] || []).forEach((s) => {
          const d = new Date(typeof s.start === "number" ? s.start : Date.parse(s.start));
          const k = d.getFullYear() * 100 + d.getMonth();
          const v = s.change || 0;
          M[k] = M[k] || { hzw: 0, hze: 0, www: 0, wwe: 0 };
          if (v < 0 || v > lim) { bad[k] = true; return; }
          M[k][keys[i]] += v;
        });
      });
      this._data = { M, bad }; this._err = null;
    } catch (e) { this._err = String((e && e.message) || e); }
    this._render();
  }
  _f(v, d = 0) { return v == null || isNaN(v) ? "–" : v.toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d }); }
  _az(w, e) { return e >= 3 ? this._f(w / e, 1) : "–"; }
  _azCls(w, e) { if (e < 3) return ""; const a = w / e; return a >= 4 ? "g" : a >= 3 ? "o" : "r"; }
  _render() {
    const root = this.shadowRoot, c = this._c;
    if (!this._data) { root.innerHTML = `<ha-card><div style="padding:16px">${this._err ? "Fehler: " + this._err : "Lade Statistik …"}</div></ha-card>`; return; }
    const { M, bad } = this._data;
    const keys = Object.keys(M).map(Number).sort((a, b) => a - b);
    const sum = (ks) => ks.reduce((a, k) => { const m = M[k]; a.hzw += m.hzw; a.hze += m.hze; a.www += m.www; a.wwe += m.wwe; return a; }, { hzw: 0, hze: 0, www: 0, wwe: 0 });
    const now = new Date(), Y = now.getFullYear();
    const all = sum(keys), yr = sum(keys.filter((k) => Math.floor(k / 100) === Y)), py = sum(keys.filter((k) => Math.floor(k / 100) === Y - 1));
    const mn = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
    const kpi = (label, s) => `<div class="k"><div class="n">${label}</div>
      <div class="az ${this._azCls(s.hzw + s.www, s.hze + s.wwe)}">${this._az(s.hzw + s.www, s.hze + s.wwe)}</div>
      <div class="sub"><span>HZ ${this._az(s.hzw, s.hze)}</span><span>WW ${this._az(s.www, s.wwe)}</span></div>
      <div class="sub2">${this._f(s.hzw + s.www)} kWh Wärme · ${this._f(s.hze + s.wwe)} kWh Strom</div></div>`;
    const recent = keys.slice(-c.months);
    const max = Math.max(1, ...recent.map((k) => Math.max(M[k].hzw, M[k].www)));
    const bar = (w, e, col) => `<div class="bar"><i style="width:${(w / max) * 100}%;background:${col}"></i><b style="width:${(e / max) * 100}%"></b></div>`;
    const row = (label, m, flag, cls = "", nobar = false) => `<tr class="${cls}"><th>${label}${flag ? '<sup title="Zählersprung herausgefiltert">*</sup>' : ""}</th>
      <td class="wb" style="${nobar ? "" : `--c:rgba(255,112,67,.45);--w:${(m.hzw / max) * 100}%;--e:${(m.hze / max) * 100}%`}">${this._f(m.hzw)}</td><td>${this._f(m.hze)}</td><td class="a ${this._azCls(m.hzw, m.hze)}">${this._az(m.hzw, m.hze)}</td>
      <td class="viz">${nobar ? "" : bar(m.hzw, m.hze, "#ff7043")}</td>
      <td class="sep wb" style="${nobar ? "" : `--c:rgba(38,198,218,.45);--w:${(m.www / max) * 100}%;--e:${(m.wwe / max) * 100}%`}">${this._f(m.www)}</td><td>${this._f(m.wwe)}</td><td class="a ${this._azCls(m.www, m.wwe)}">${this._az(m.www, m.wwe)}</td>
      <td class="viz">${nobar ? "" : bar(m.www, m.wwe, "#26c6da")}</td>
      <td class="sep a ${this._azCls(m.hzw + m.www, m.hze + m.wwe)}">${this._az(m.hzw + m.www, m.hze + m.wwe)}</td></tr>`;
    const years = [...new Set(keys.map((k) => Math.floor(k / 100)))];
    root.innerHTML = `<style>${this._css()}</style><ha-card>
      <div class="hd"><ha-icon icon="mdi:heat-pump-outline"></ha-icon><span>${c.title}</span></div>
      <div class="kpis">${kpi("JAZ gesamt (seit " + Math.floor(keys[0] / 100) + ")", all)}${kpi("AZ " + Y, yr)}${kpi("AZ " + (Y - 1), py)}</div>
      <div class="tw"><table>
        <thead>
          <tr class="grp"><th></th><th colspan="3" class="hz">Heizung</th><th class="viz"></th><th colspan="3" class="ww sep">Warmwasser</th><th class="viz"></th><th class="sep">Gesamt</th></tr>
          <tr><th></th><th>Wärme</th><th>Strom</th><th>AZ</th><th class="viz"></th><th class="sep">Wärme</th><th>Strom</th><th>AZ</th><th class="viz"></th><th class="sep">AZ</th></tr>
        </thead>
        <tbody>${recent.map((k) => row(mn[k % 100] + " " + String(Math.floor(k / 100)).slice(2), M[k], bad[k], k === Y * 100 + now.getMonth() ? "cur" : "")).join("")}</tbody>
        <tfoot>${years.map((y) => row(String(y), sum(keys.filter((k) => Math.floor(k / 100) === y)), keys.some((k) => Math.floor(k / 100) === y && bad[k]), "", true)).join("")}</tfoot>
      </table></div>
      <div class="ft">Alle Werte in kWh aus den ISG-Zählern · AZ = Wärme ÷ Strom · Balken: farbig = Wärme, weiß = Strom (am Handy hinter der Wärme-Zahl) ·
        <span class="g">●</span> ≥ 4 <span class="o">●</span> 3–4 <span class="r">●</span> &lt; 3 ·
        * = Zählersprung herausgefiltert · ISG-Strom ohne Standby/Pumpen, daher kleiner als Shelly</div>
    </ha-card>`;
  }
  _css() {
    return `
ha-card { padding:16px; }
.hd { display:flex; align-items:center; gap:10px; font-size:20px; font-weight:500; margin-bottom:14px; }
.hd ha-icon { color: var(--state-icon-color, #44739e); }
.kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap:10px; margin-bottom:16px; }
.k { background: var(--secondary-background-color, rgba(127,127,127,.12)); border-radius:12px; padding:12px 16px; }
.n { font-size:14px; color: var(--secondary-text-color); }
.az { font-size:34px; font-weight:700; line-height:1.2; }
.sub { display:flex; gap:16px; font-size:15px; font-weight:500; }
.sub2 { font-size:12px; color: var(--secondary-text-color); margin-top:2px; }
.g { color:#66bb6a; } .o { color:#ffa726; } .r { color:#ef5350; }
.tw { overflow-x:auto; }
table { width:100%; border-collapse:collapse; font-size:15px; font-variant-numeric: tabular-nums; }
th, td { padding:5px 8px; text-align:right; white-space:nowrap; }
thead th { font-weight:600; color: var(--secondary-text-color); font-size:13px; }
tr.grp th { font-size:14px; color: var(--primary-text-color); border-bottom:1px solid var(--divider-color); text-align:center; }
tr.grp th.hz { color:#ff7043; } tr.grp th.ww { color:#26c6da; }
tbody th, tfoot th { text-align:left; font-weight:500; color: var(--secondary-text-color); }
tbody tr:nth-child(even) { background: rgba(127,127,127,.06); }
td.a { font-weight:700; }
.sep { border-left:1px solid var(--divider-color); }
td.viz, th.viz { width:18%; min-width:90px; }
.bar { position:relative; height:14px; }
.bar i { position:absolute; left:0; top:0; height:14px; border-radius:3px; opacity:.85; }
.bar b { position:absolute; left:0; top:4px; height:6px; border-radius:2px; background: var(--strom, rgba(255,255,255,.85)); }
tr.cur th { color: var(--primary-color); }
tfoot tr:first-child td, tfoot tr:first-child th { border-top:2px solid var(--divider-color); }
tfoot td, tfoot th { font-weight:700; color: var(--primary-text-color); }
sup { color:#ffa726; line-height:0; }
:host { container-type: inline-size; display:block; }
@container (max-width: 700px) { .viz { display:none; }
  td.wb { background-image: linear-gradient(var(--strom, rgba(255,255,255,.9)), var(--strom, rgba(255,255,255,.9))), linear-gradient(var(--c, transparent), var(--c, transparent));
    background-size: var(--e, 0) 3px, var(--w, 0) calc(100% - 4px); background-position: left bottom, left 2px; background-repeat: no-repeat; } th, td { padding:5px 5px; } table { font-size:14px; } }
@container (max-width: 480px) { ha-card { padding:12px 8px; } th, td { padding:4px 3px; } table { font-size:12.5px; } thead th { font-size:11.5px; } tr.grp th { font-size:12.5px; } }
.ft { margin-top:10px; font-size:12px; color: var(--secondary-text-color); line-height:1.6; }
`;
  }
  getCardSize() { return 12; }
  getGridOptions() { return { columns: "full", rows: "auto", min_columns: 12 }; }
  static getStubConfig() { return {}; }
}
if (!customElements.get("wp-waerme-card")) customElements.define("wp-waerme-card", WpWaermeCard);
window.customCards.push({ type: "wp-waerme-card", name: "WP Wärme vs. Strom (ISG)", description: "Erzeugte Wärme vs. Strom für Heizung und Warmwasser mit Arbeitszahlen" });

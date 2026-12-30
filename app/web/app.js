/* wplive – Frontend. Holt nur JSON vom eigenen Server (GET), schreibt nichts. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (v, d = 1) => (v == null || v === "" || isNaN(v) ? "–" : Number(v).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d }));
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const get = async (url) => { const r = await fetch(url, { cache: "no-store" }); if (!r.ok) throw new Error(r.status); return r.json(); };

  const COMPRESSOR = "binary_sensor.stiebel_eltron_isg_compressor";
  const DHW = "binary_sensor.stiebel_eltron_isg_is_heating_boiler";

  /* ------------------------------------------------------------ Darstellung */
  $$(".theme button").forEach((b) => b.addEventListener("click", () => wpTheme.set(b.dataset.mode)));
  document.addEventListener("wp-theme", () => { redrawCharts(); });

  /* ------------------------------------------------------------ Datenhaltung */
  let STATES = {}, DAILY = null;
  const callWS = async (msg) => {
    if (!DAILY) DAILY = await get("/api/daily");
    const from = new Date(msg.start_time).getTime(), out = {};
    for (const id of msg.statistic_ids) {
      let rows = (DAILY[id] || []).filter((r) => r.start >= from);
      if (msg.period === "month") {
        const m = new Map();
        for (const r of rows) { const t = new Date(r.start), k = new Date(t.getFullYear(), t.getMonth(), 1).getTime(); m.set(k, (m.get(k) || 0) + r.change); }
        rows = [...m].map(([start, change]) => ({ start, change }));
      }
      out[id] = rows;
    }
    return out;
  };
  const hass = () => ({ states: STATES, callWS });

  /* ------------------------------------------------------------ Reiter */
  const TABS = $$(".tabs button").map((b) => b.dataset.tab);
  const loaded = {};
  function show(tab) {
    if (!TABS.includes(tab)) tab = "anlage";
    $$(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
    $$("section[data-pane]").forEach((s) => (s.hidden = s.dataset.pane !== tab));
    if (location.hash.slice(1) !== tab) history.replaceState(null, "", tab === "anlage" ? location.pathname : "#" + tab);
    if (!loaded[tab]) { loaded[tab] = true; ({ verlauf: () => loadSeries(), ww: () => loadWW(), strom: initCard, effizienz: initCard })[tab]?.(tab); }
    requestAnimationFrame(() => { fitFlow(); resizeCharts(); });
  }
  $$(".tabs button").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
  addEventListener("hashchange", () => show(location.hash.slice(1)));

  function initCard(tab) {
    const el = tab === "strom" ? $("#strom") : $("#waerme");
    if (!el._init) { el.setConfig({}); el._init = true; }
    el.hass = hass();
  }

  /* ------------------------------------------------------------ Live */
  const flow = $("#flow");
  flow.setConfig({});
  let lastOk = 0; const started = Date.now();

  async function poll() {
    try {
      STATES = await get("/api/states");
      lastOk = Date.now();
      renderKpis();
      flow.hass = hass();
      mobilize();
      if ($("#strom")._init) $("#strom").hass = hass();
      if ($("#waerme")._init) $("#waerme").hass = hass();
    } catch (e) { /* nächster Versuch in 30 s */ }
    liveState();
  }
  function liveState() {
    const age = (Date.now() - lastOk) / 1000, el = $("#live");
    el.classList.toggle("stale", lastOk && age > 90 && age <= 300);
    el.classList.toggle("off", lastOk ? age > 300 : Date.now() - started > 20000);
    el.title = lastOk ? "Letzte Daten vor " + Math.round(age) + " s" : "Keine Verbindung zur Messdatenbank";
  }
  setInterval(() => { if (!document.hidden) poll(); }, 30000);
  setInterval(liveState, 10000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - lastOk > 25000) poll(); });

  function st(id) { return (STATES[id] || {}).state; }
  function renderKpis() {
    const on = (id) => st(id) === "on";
    const mode = on(COMPRESSOR) ? (on(DHW) ? "Warmwasser" : "Heizen") : "Pause";
    const k = [
      [nf(st("sensor.stiebel_eltron_isg_outdoor_temperature")) + " °C", "Außen", "#3b82f6"],
      [mode, "Betrieb", { Heizen: "#f97316", Warmwasser: "#ef4444", Pause: "#94a3b8" }[mode]],
      [nf(st("sensor.energiemeter_warmepumpe_total_active_power"), 0) + " W", "Leistung", "#f59e0b"],
      [nf(st("sensor.stiebel_eltron_isg_actual_temperature_hk_1")) + " / " + nf(st("sensor.stiebel_eltron_isg_target_temperature_hk_1")) + " °C", "Puffer Ist / Soll", "#06b6d4"],
      [nf(st("sensor.stiebel_eltron_isg_actual_temperature_water")) + " °C", "Warmwasser", "#22c55e"],
      [nf(st("sensor.stiebel_eltron_isg_actual_temperature_fek")) + " °C", "FEK Flur EG", "#94a3b8"],
    ];
    const box = $("#kpis");
    if (box.children.length !== k.length) box.innerHTML = k.map(() => '<div class="k"><span></span><b></b></div>').join("");
    k.forEach(([v, l, c], i) => { const el = box.children[i]; el.style.setProperty("--c", c); el.children[0].textContent = l; if (el.children[1].textContent !== v) el.children[1].textContent = v; });
    const t = Object.values(STATES).reduce((m, s) => (s.last_updated > m ? s.last_updated : m), "");
    $("#stamp").textContent = "Stand " + (t ? new Date(t).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "–") + " · aktualisiert alle 30 s";
  }

  /* ------------------------------------------------------------ Flussbild Hochformat (Handy) */
  const MOBILE = 720;
  let wasMobile = null;
  function fitFlow() {
    const m = flow.clientWidth > 0 && flow.clientWidth < MOBILE;
    if (wasMobile !== null && m !== wasMobile) { flow._sig = null; flow.hass = hass(); }
    wasMobile = m;
    mobilize();
  }
  addEventListener("resize", () => { clearTimeout(fitFlow._t); fitFlow._t = setTimeout(fitFlow, 150); });

  function mobilize() {
    const root = flow.shadowRoot, svg = root && root.querySelector('svg[viewBox="0 0 1000 560"]');
    if (!svg || !(flow.clientWidth > 0 && flow.clientWidth < MOBILE) || !flow._floor) return;
    const cfg = flow._cfg, fl = (cfg.floors || []).map((f) => flow._floor(f));
    const f1 = (v) => (v == null || isNaN(v) ? "–" : Number(v).toFixed(1).replace(".", ","));
    const hk = cfg.hk_pump ? flow._on(cfg.hk_pump) : fl.some((f) => f.open > 0);
    const P = (cls, on) => `pipe ${cls}${on ? " flow" : ""}`;
    svg.querySelectorAll("rect.box,path,text,g.room").forEach((el) => {
      const x = el.getAttribute("x"), d = el.getAttribute("d") || "";
      if (el.matches("g.room") || x === "690" || x === "706" || x === "976" || /H690|M690|^M540 245 H650|^M630 /.test(d)) el.remove();
    });
    const BX = 44, BW = 554, BH = 74, GAP = 16, Y0 = 548, VR = 630, RR = 12, YR = 526;
    const n = fl.length, yb = (k) => Y0 + k * (BH + GAP), lastV = yb(n - 1) + 22, lastR = yb(n - 1) + BH - 20;
    let pipes = `<path class="${P("vl", hk)}" d="M540 245 H${VR} V${lastV}"/><path class="${P("rl", hk)}" d="M${RR} ${lastR} V${YR} H612 V305 H540"/>`, g = "";
    fl.forEach((f, k) => {
      const x = BX, y = yb(k), on = hk && f.open > 0, BR = x + BW;
      const dots = f.rooms.map((r, q) => `<circle class="dot${r.v ? " open" : ""}" cx="${x + 268 + q * 18}" cy="${y + 53}" r="5.5"/>`).join("");
      pipes += `<path class="${P("vl", on)}" d="M${VR} ${y + 22} H${BR}"/><path class="${P("rl", on)}" d="M${x} ${y + BH - 20} H${RR}"/>`;
      g += `<rect class="box${on ? " hot" : ""}" x="${x}" y="${y}" width="${BW}" height="${BH}" rx="14"/>${dots}
        <text class="h2" x="${x + 18}" y="${y + 32}" style="font-size:21px">${esc(f.name)}</text>
        <text class="small" x="${x + 18}" y="${y + 58}" style="font-size:16px"><tspan class="${f.open ? "accent" : ""}">${f.open} von ${f.valves}</tspan> Kreise offen</text>
        <text x="${BR - 18}" y="${y + 50}" text-anchor="end" style="font-size:32px;font-weight:700">${f1(f.avg)}°</text>`;
    });
    svg.insertAdjacentHTML("afterbegin", pipes);
    svg.insertAdjacentHTML("beforeend", g);
    svg.setAttribute("viewBox", `0 2 652 ${yb(n - 1) + BH + 8 - 2}`);
    const style = document.createElement("style");
    style.textContent = `.lg{font-size:12px;color:var(--secondary-text-color);padding:2px 10px 4px}
      .lg i{display:inline-block;width:8px;height:8px;border-radius:50%;margin:0 4px 0 12px;background:var(--divider-color)} .lg i.o{background:#ffb74d;margin-left:0}
      .rg{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;padding:2px 8px 10px}
      .rh{grid-column:1/-1;font-size:12px;font-weight:600;color:var(--secondary-text-color);margin-top:6px}
      .rc{position:relative;border-radius:9px;padding:5px 7px;background:var(--secondary-background-color);font-size:11.5px;color:var(--secondary-text-color)}
      .rc i{position:absolute;right:7px;top:7px;width:8px;height:8px;border-radius:50%;background:var(--divider-color)} .rc i.o{background:#ffb74d}
      .rc b{display:block;font-size:14.5px;color:var(--primary-text-color)} .rc small{font-weight:400;color:var(--secondary-text-color)}`;
    const box = document.createElement("div");
    box.innerHTML = `<div class="lg"><i class="o"></i>Stellmotor auf<i></i>zu</div><div class="rg">${fl.map((f) => `<div class="rh">${esc(f.name)}</div>` +
      f.rooms.map((r) => `<div class="rc"><i class="${r.v ? "o" : ""}"></i>${esc(r.name)}<b>${f1(r.ist)}° <small>/ ${f1(r.soll)}</small></b></div>`).join("")).join("")}</div>`;
    root.appendChild(style);
    svg.parentNode.appendChild(box);
  }

  /* ------------------------------------------------------------ Diagramme (uPlot) */
  const charts = {};
  const fmtD = (tpl) => uPlot.fmtDate(tpl, { MMM: ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"] });
  const F = { hm: fmtD("{HH}:{mm}"), dm: fmtD("{DD}.{MM}."), dmy: fmtD("{DD}.{MM}.{YY}"), my: fmtD("{MMM} {YY}"), full: fmtD("{DD}.{MM}.{YYYY} {HH}:{mm}"), day: fmtD("{DD}.{MM}.{YYYY}") };
  function timeAxis(u, splits) {
    const span = (u.scales.x.max - u.scales.x.min) / 86400;
    return splits.map((v) => { const d = new Date(v * 1000); if (span <= 1.5) return F.hm(d); if (span <= 10) return d.getHours() || d.getMinutes() ? F.hm(d) : F.dm(d); return span <= 400 ? F.dm(d) : F.my(d); });
  }
  function axisBase() {
    const mut = css("--mut"), grid = css("--grid");
    return { stroke: mut, grid: { stroke: grid, width: 1 }, ticks: { stroke: grid, width: 1, size: 4 }, font: "12px system-ui, sans-serif", labelFont: "12px system-ui, sans-serif" };
  }
  function sizeOf(el, h) { const w = el.clientWidth || el.parentNode.clientWidth || 600; return { width: w, height: w < 500 ? Math.round(h * 0.78) : h }; }
  function mount(key, el, opts, data) {
    if (charts[key]) charts[key].destroy();
    el.innerHTML = "";
    charts[key] = new uPlot({ ...opts, ...sizeOf(el, opts.h || 440) }, data, el);
    charts[key]._el = el; charts[key]._h = opts.h || 440;
  }
  function resizeCharts() {
    for (const c of Object.values(charts)) { const el = c._el; if (el.offsetParent) c.setSize(sizeOf(el, c._h)); }
  }
  addEventListener("resize", () => { clearTimeout(resizeCharts._t); resizeCharts._t = setTimeout(resizeCharts, 120); });
  function redrawCharts() { if (SER) drawSeries(SER); if (WWM) drawMonthly(WWM); }

  // ---- Verlauf
  let SER = null, RANGE = "7d";
  $$("#rng button").forEach((b) => b.addEventListener("click", () => { RANGE = b.dataset.v; loadSeries(); }));
  async function loadSeries() {
    $$("#rng button").forEach((b) => b.classList.toggle("on", b.dataset.v === RANGE));
    const el = $("#chart");
    if (!charts.v) el.innerHTML = '<div class="msg">Lade Verlauf …</div>';
    try { SER = await get("/api/series?range=" + RANGE); drawSeries(SER); }
    catch (e) { el.innerHTML = '<div class="msg">Verlauf gerade nicht verfügbar.</div>'; }
  }
  // eigene Legende: Spalten, Werte nur während der Cursor im Diagramm steht, antippen blendet aus
  function legendPlugin(box, items) {
    return {
      hooks: {
        init: (u) => {
          box.innerHTML = items.map((it, k) => `<button class="lgi" data-i="${k + 1}"><i class="sw ${it.kind}" style="--c:${it.color}"></i><span class="nm">${esc(it.label)}</span><b class="vl"></b></button>`).join("");
          box.querySelectorAll(".lgi").forEach((b) => b.addEventListener("click", () => {
            const i = +b.dataset.i, on = !u.series[i].show;
            u.setSeries(i, { show: on }); b.classList.toggle("off", !on);
          }));
          box.insertAdjacentHTML("afterbegin", '<div class="lgt"></div>');
        },
        setCursor: (u) => {
          const idx = u.cursor.idx, t = box.querySelector(".lgt");
          t.textContent = idx == null ? "" : items.fmtX(u.data[0][idx]);
          box.querySelectorAll(".lgi").forEach((b) => {
            const i = +b.dataset.i, v = idx == null ? null : near(u.data[i], idx);
            b.querySelector(".vl").textContent = v == null ? "" : items[i - 1].fmt(v);
          });
          box.classList.toggle("hov", idx != null);
        },
      },
    };
  }
  // nächster vorhandener Wert (Sensoren melden zu leicht unterschiedlichen Zeiten)
  function near(arr, i) {
    for (let k = 0; k <= 6; k++) { if (arr[i - k] != null) return arr[i - k]; if (arr[i + k] != null) return arr[i + k]; }
    return null;
  }
  function legendBox(el) {
    let box = el.nextElementSibling;
    if (!box || !box.classList.contains("lg2")) { box = document.createElement("div"); box.className = "lg2"; el.after(box); }
    return box;
  }

  function drawSeries(d) {
    const ser = [...d.series].sort((a, b) => (a.axis === "p" ? -1 : 0) - (b.axis === "p" ? -1 : 0)).filter((s) => s.t.length);
    const data = uPlot.join(ser.map((s) => [s.t, s.axis === "p" ? s.v.map((v) => (v == null ? null : v / 1000)) : s.v]));
    const hourly = d.res === "Stundenmittel";
    const spline = uPlot.paths.spline(), step = uPlot.paths.stepped({ align: 1 });
    const items = ser.map((s) => {
      const p = s.axis === "p", target = s.id.includes("target"), esp = s.id.includes("esp8266");
      return { label: s.name, color: p ? "rgba(255,179,0,.55)" : s.color, kind: p ? "area" : target ? "dash" : esp ? "dot" : "line",
        fmt: p ? (v) => nf(v, 2) + " kW" : (v) => nf(v) + " °C" };
    });
    items.fmtX = (v) => (hourly ? F.full : F.day)(new Date(v * 1000));
    const series = [{}].concat(ser.map((s, k) => {
      const it = items[k];
      return it.kind === "area"
        ? { label: s.name, scale: "kW", stroke: "rgba(245,158,11,.7)", width: 0, fill: "rgba(255,179,0,.22)", paths: uPlot.paths.linear(), spanGaps: true, points: { show: false } }
        : { label: s.name, scale: "°C", stroke: s.color, width: 1.8, dash: it.kind === "dash" ? [7, 5] : it.kind === "dot" ? [2, 4] : undefined, paths: it.kind === "dash" ? step : spline, spanGaps: true, points: { show: false } };
    }));
    const ax = axisBase(), el = $("#chart");
    mount("v", el, {
      h: 440, series, legend: { show: false }, plugins: [legendPlugin(legendBox(el), items)],
      cursor: { drag: { x: true, y: false }, points: { size: 6 } },
      scales: { x: { time: true }, kW: { range: (u, mn, mx) => [0, Math.max(0.5, Math.ceil(mx * 2.1) / 2)] } },
      axes: [
        { ...ax, values: timeAxis, space: 70, size: 34 },
        { ...ax, scale: "°C", values: (u, s) => s.map((v) => v + " °C"), size: 54 },
        { ...ax, scale: "kW", side: 1, grid: { show: false }, incrs: [0.1, 0.2, 0.5, 1, 2, 5], values: (u, s) => s.map((v) => nf(v, Math.abs(v % 1) > 1e-9 ? 1 : 0) + " kW"), size: 56 },
      ],
    }, data);
    $("#chartcap").textContent = d.res + ". Links Temperaturen in °C, rechts elektrische Leistung der Wärmepumpe in kW (Shelly). Ins Diagramm tippen zeigt die Werte, Legende antippen blendet Linien aus, Ziehen zoomt, Doppelklick setzt zurück.";
  }

  // ---- Warmwasser-Befund
  let WWD = "3", WWM = null;
  $$("#wwwin button").forEach((b) => b.addEventListener("click", () => { WWD = b.dataset.v; loadRuns(); }));
  async function loadWW() { loadRuns(); loadMonthly(); }
  async function loadRuns() {
    $$("#wwwin button").forEach((b) => b.classList.toggle("on", b.dataset.v === WWD));
    let runs = [];
    try { runs = await get("/api/ww?days=" + WWD); } catch (e) {}
    const label = { 3: "3 Tage", 7: "7 Tage", 30: "30 Tage", 90: "90 Tage" }[WWD];
    if (!runs.length) {
      $("#wwfind").innerHTML = '<div class="find"><b>Keine auswertbaren Heizläufe im gewählten Zeitraum.</b><p>Detaildaten liegen ab Start der Datenbank vor und wachsen täglich.</p></div>';
      $("#wwtbl").innerHTML = ""; return;
    }
    const fall = runs.filter((r) => r.d > 2).length, avg = runs.reduce((a, r) => a + r.kh, 0) / runs.length, mx = Math.max(10, ...runs.map((r) => r.kh));
    $("#wwfind").innerHTML = `<div class="find"><b>${fall} von ${runs.length} Heizläufen (${label}): Warmwasser fällt im Mittel um ${nf(avg)} K pro Stunde</b>
      <p>Ohne Zapfung und ohne Warmwasserladung; im Stillstand bleibt die Temperatur nahezu stabil. Verdacht: Umschaltventil Heizen/Warmwasser im HSBC schließt im Heizbetrieb nicht dicht.</p></div>`;
    const dt = (t) => new Date(t * 1000).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(",", "");
    $("#wwtbl").innerHTML = `<thead><tr><th>Heizlauf</th><th>Dauer</th><th>WW Beginn</th><th>WW Ende</th><th>Abfall</th><th>K/h</th></tr></thead><tbody>` +
      runs.map((r) => `<tr><td>${dt(r.t)}</td><td>${r.mins} min</td><td>${nf(r.a)} °C</td><td>${nf(r.b)} °C</td><td>${nf(-r.d)} K</td>
        <td><div class="pb"><i style="width:${Math.max(0, (r.kh / mx) * 70)}px"></i>${nf(r.kh)}</div></td></tr>`).join("") + "</tbody>";
  }
  async function loadMonthly() {
    const el = $("#wwchart");
    el.innerHTML = '<div class="msg">Lade Langzeitdaten …</div>';
    try { if (!DAILY) DAILY = await get("/api/daily"); } catch (e) { el.innerHTML = '<div class="msg">Nicht verfügbar.</div>'; return; }
    const ww = "sensor.stiebel_eltron_isg_produced_water_heating_total", hz = "sensor.stiebel_eltron_isg_produced_heating_total";
    const agg = (id) => { const m = new Map(); for (const r of DAILY[id] || []) { if (r.change < 0 || r.change >= 150) continue; const d = new Date(r.start), k = new Date(d.getFullYear(), d.getMonth(), 1).getTime() / 1000; const a = m.get(k) || [0, 0]; a[0] += r.change; a[1]++; m.set(k, a); } return m; };
    const A = agg(hz), B = agg(ww), keys = [...new Set([...A.keys(), ...B.keys()])].sort((a, b) => a - b);
    WWM = [keys, keys.map((k) => (A.get(k) ? A.get(k)[0] / A.get(k)[1] : null)), keys.map((k) => (B.get(k) ? B.get(k)[0] / B.get(k)[1] : null))];
    drawMonthly(WWM);
  }
  function drawMonthly(data) {
    const ax = axisBase(), bars = (al) => uPlot.paths.bars({ size: [0.36, 40], align: al, gap: 1 }), el = $("#wwchart");
    const items = [{ label: "Heizung", color: "rgba(249,115,22,.55)", kind: "area", fmt: (v) => nf(v) + " kWh/Tag" },
                   { label: "Warmwasser", color: "#22c4d9", kind: "area", fmt: (v) => nf(v) + " kWh/Tag" }];
    items.fmtX = (v) => F.my(new Date(v * 1000));
    mount("m", el, {
      h: 340, legend: { show: false }, plugins: [legendPlugin(legendBox(el), items)], cursor: { points: { show: false }, drag: { x: false } },
      series: [{}, { label: "Heizung", stroke: "rgba(249,115,22,.9)", fill: "rgba(249,115,22,.38)", width: 0, paths: bars(-1), points: { show: false } },
        { label: "Warmwasser", stroke: "#06b6d4", fill: "#22c4d9", width: 0, paths: bars(1), points: { show: false } }],
      scales: { x: { time: true, range: (u, mn, mx) => [mn - 16 * 86400, mx + 16 * 86400] }, y: { range: (u, mn, mx) => [0, mx * 1.08] } },
      axes: [{ ...ax, values: (u, s) => s.map((v) => F.my(new Date(v * 1000))), space: 60, size: 34 },
             { ...ax, values: (u, s) => s.map((v) => v + " kWh"), size: 62 }],
    }, data);
  }

  /* ------------------------------------------------------------ Start */
  show(location.hash.slice(1));
  poll();
})();

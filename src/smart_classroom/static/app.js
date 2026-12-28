const $ = (id) => document.getElementById(id);
const METRIC = {
  temperatur: { name: "Temperatur", unit: "°C", min: 10, max: 35 },
  luftfeuchte: { name: "Luftfeuchte", unit: "%", min: 0, max: 100 },
  luftdruck: { name: "Luftdruck", unit: "hPa", min: 950, max: 1050 },
};
const SEASON = { winter: "Winter", spring: "Frühling", summer: "Sommer", autumn: "Herbst" };
const SKY = { clear: "klar", cloudy: "bewölkt", rain: "Regen", snow: "Schneefall" };
let limits = null, latest = null, chart = null;
const view = { metric: "temperatur", hours: "24" };
const demo = { action: "", season: "", sky: "", day: "" };

const de = (v, d = 1) => Number(v).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d });
const css = (name) => { // löst light-dark() zur echten Farbe auf
  const probe = document.createElement("i"); probe.style.color = `var(${name})`; document.body.append(probe);
  const color = getComputedStyle(probe).color; probe.remove(); return color;
};
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clamp = (v) => Math.max(0, Math.min(1, v));

async function getJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(body.detail || `${response.status} ${response.statusText}`); }
  return response.json();
}
async function safe(fn) {
  try { await fn(); $("status").hidden = true; }
  catch (e) { console.error(e); $("status").hidden = false; $("status").textContent = `Keine Verbindung zum Raspberry Pi oder Fehler beim Laden (${e.message}). Neuer Versuch läuft automatisch.`; }
}

/* ---------- Kopf ---------- */
function ring(share, size) {
  const r = size / 2 - 7, c = 2 * Math.PI * r, pct = Math.round(share * 100);
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="${pct} Prozent"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#2b4a80" stroke-width="9"/>${pct ? `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#8fbcf2" stroke-width="9" stroke-linecap="round" stroke-dasharray="${c * share} ${c}" transform="rotate(-90 ${size / 2} ${size / 2})"/>` : ""}<text x="50%" y="50%" dy=".35em" text-anchor="middle" class="num" font-size="${size / 4.4}" fill="#fff">${pct}%</text></svg>`;
}
async function loadTotal() {
  const [t, h] = await Promise.all(["temperatur", "luftfeuchte"].map((m) => getJSON(`/api/history?metric=${m}&hours=24`)));
  if (!limits) return;
  const good = t.points.filter((p) => p.value > limits.temp_min && p.value < limits.temp_yellow).length + h.points.filter((p) => p.value < limits.humidity_yellow).length;
  const all = t.points.length + h.points.length;
  $("total-ring").innerHTML = ring(all ? good / all : 0, 96);
  $("total-text").textContent = all ? "der letzten 24 Stunden" : "noch keine Messwerte";
  loadTotal.count = all; renderStats();
}
function renderStats() {
  if (!latest) return;
  const age = latest.updated ? Date.now() / 1000 - latest.updated : Infinity;
  const sensors = new Set(latest.readings.filter((r) => Date.now() / 1000 - r.ts < 300).map((r) => r.sensor));
  const time = latest.updated ? new Date(latest.updated * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "–";
  $("stats").innerHTML = `<span class="stat ${sensors.size < 2 ? "old" : ""}"><b>${sensors.size}/2</b>Sensoren aktiv</span><span class="stat ${age > 300 ? "old" : ""}"><b>${time}</b>${age > 300 ? "letzte Messung, veraltet" : "letzte Messung"}</span>${loadTotal.count ? `<span class="stat"><b>${loadTotal.count.toLocaleString("de-DE")}</b>Klimawerte in 24 Stunden</span>` : ""}`;
  $("group").textContent = latest.group ? `Gruppe ${latest.group}. ` : "";
}

/* ---------- Empfehlung und Fensterszene ---------- */
const seasonNow = () => ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"][new Date().getMonth()];
function skyOf(code) {
  if (code == null || code < 0) return null;
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "snow";
  if (code >= 51) return "rain";
  return code >= 3 ? "cloudy" : "clear";
}
function renderHero() {
  const w = latest?.weather, hour = new Date().getHours();
  const season = demo.season || seasonNow(), realSky = skyOf(w?.weather_code), sky = demo.sky || realSky || "clear";
  const day = demo.day ? demo.day === "1" : w?.is_day != null ? Boolean(w.is_day) : hour >= 7 && hour < (season === "winter" ? 17 : 20);
  Scene.set({ season, sky, day });
  const label = demo.sky || realSky ? `${SEASON[season]}, ${SKY[sky]}` : SEASON[season];
  $("scene-label").textContent = label; $("scene").setAttribute("aria-label", `Fenster mit Blick nach draußen: ${label}`);

  const DEMO = { ok: ["green", "Raumluft in Ordnung"], soon: ["yellow", "Bald lüften"], close: ["yellow", "Zu kalt – Fenster schließen"], open: ["red", "Jetzt lüften"] };
  const rec = demo.action ? { level: DEMO[demo.action][0], headline: DEMO[demo.action][1], action: demo.action, reasons: ["Vorschau"] } : latest?.recommendation;
  const box = $("uebersicht");
  box.dataset.level = rec?.level ?? "unknown"; box.dataset.action = rec?.action ?? "unknown";
  $("rec-title").textContent = rec?.headline ?? "Warte auf Messwerte";
  $("rec-reasons").textContent = rec ? rec.reasons.join(", ") || "Temperatur und Luftfeuchte liegen im grünen Bereich." : "Sobald ein Sensor Werte liefert, erscheint hier die Empfehlung.";
  const minutes = season === "winter" ? 5 : 10;
  $("rec-step").textContent = { ok: "Die Fenster können zu bleiben.", soon: `In der nächsten Pause ${minutes} Minuten lüften.`, open: `Fenster ganz öffnen, etwa ${minutes} Minuten lang.`, close: "Fenster schließen und die Heizung prüfen." }[rec?.action] ?? "";
}

/* ---------- Karten ---------- */
const COLD = "var(--cu)", OK = "var(--ok)", WARN = "var(--warn)", BAD = "var(--bad)";
function zones(m) {
  if (!limits || m === "luftdruck") return [[METRIC[m].max, "var(--cu)"]];
  if (m === "temperatur") return [[limits.temp_min, COLD], [limits.temp_yellow, OK], [limits.temp_red, WARN], [METRIC[m].max, BAD]];
  return [[limits.humidity_yellow, OK], [limits.humidity_red, WARN], [100, BAD]];
}
function gauge(m, value) {
  const { min, max } = METRIC[m], S = 92, c = S / 2, r = 36, pos = (v) => (-225 + 270 * clamp((v - min) / (max - min))) * Math.PI / 180;
  const pt = (a, q) => `${(c + q * Math.cos(a)).toFixed(1)} ${(c + q * Math.sin(a)).toFixed(1)}`;
  let from = min;
  const arcs = zones(m).map(([to, color]) => { const a = pos(from), b = pos(to); from = to; return `<path d="M${pt(a, r)}A${r} ${r} 0 ${b - a > Math.PI ? 1 : 0} 1 ${pt(b, r)}" fill="none" stroke="${color}" stroke-width="9"/>`; }).join("");
  const n = pos(value);
  return `<svg width="${S}" height="${S}" viewBox="0 0 ${S} ${S}" aria-hidden="true">${arcs}<path d="M${pt(n + Math.PI, 8)}L${pt(n, 29)}" stroke="var(--ink)" stroke-width="3.5" stroke-linecap="round"/><circle cx="${c}" cy="${c}" r="5.5" fill="var(--ink)"/></svg>`;
}
function verdict(m, v) {
  if (m === "luftdruck") return "Nur vom BME280 gemessen, ohne Umrechnung auf Meereshöhe.";
  if (!limits) return "";
  if (m === "temperatur") return v >= limits.temp_red ? `Zu warm, rot ab ${de(limits.temp_red, 0)} °C.` : v >= limits.temp_yellow ? `Recht warm, rot ab ${de(limits.temp_red, 0)} °C.` : v <= limits.temp_min ? `Zu kalt, grün über ${de(limits.temp_min, 0)} °C.` : `Angenehm, gelb ab ${de(limits.temp_yellow, 0)} °C.`;
  return v >= limits.humidity_red ? `Zu feucht, rot ab ${de(limits.humidity_red, 0)} %.` : v >= limits.humidity_yellow ? `Recht feucht, rot ab ${de(limits.humidity_red, 0)} %.` : `Im grünen Bereich, gelb ab ${de(limits.humidity_yellow, 0)} %.`;
}
function weatherIcon(w) {
  const sky = skyOf(w.weather_code), sun = w.is_day === 0 ? '<path d="M56 22a20 20 0 1 0 14 34a24 24 0 0 1-14-34Z" fill="#f2c14e"/>' : '<circle cx="46" cy="40" r="17" fill="#ffc93c"/><path d="M46 9v8M46 63v8M15 40h8M69 40h8M24 18l6 6M62 56l6 6M68 18l-6 6M30 56l-6 6" stroke="#ffc93c" stroke-width="5" stroke-linecap="round"/>';
  const cloud = '<path d="M26 62a14 14 0 0 1 1-28 20 20 0 0 1 38 4 12 12 0 0 1 2 24Z" fill="light-dark(#9db0cd,#7f94b8)"/>';
  const drops = sky === "rain" ? '<path d="M32 70l-3 9M46 70l-3 9M60 70l-3 9" stroke="var(--cu)" stroke-width="4" stroke-linecap="round"/>' : sky === "snow" ? '<g fill="var(--cu)"><circle cx="30" cy="74" r="3.5"/><circle cx="46" cy="79" r="3.5"/><circle cx="62" cy="74" r="3.5"/></g>' : "";
  return `<svg width="92" height="92" viewBox="0 0 92 92" aria-hidden="true">${sky === "clear" ? sun : cloud + drops}</svg>`;
}
function renderCards() {
  const out = [];
  for (const [m, d] of Object.entries(METRIC)) {
    const rs = latest.readings.filter((r) => r.metric === m);
    if (!rs.length) { out.push(`<article class="card"><h3>${d.name}</h3><p class="next">Kein Messwert. Verkabelung prüfen und den Hardware-Check starten.</p></article>`); continue; }
    const mean = rs.reduce((s, r) => s + r.value, 0) / rs.length;
    out.push(`<article class="card"><div class="top">${gauge(m, mean)}<div><h3>${d.name}</h3><p class="val num">${de(mean)} <small>${d.unit}</small></p></div></div>
      <div class="bars">${rs.map((r) => `<span>${esc(r.sensor.toUpperCase())}</span><span class="bar ${r.sensor === "bme280" ? "pink" : ""}"><i style="width:${100 * clamp((r.value - d.min) / (d.max - d.min))}%"></i></span><span class="pv num">${de(r.value)}</span>`).join("")}</div>
      <p class="next">${verdict(m, mean)}</p></article>`);
  }
  const w = latest.weather;
  out.push(w ? `<article class="card"><div class="top">${weatherIcon(w)}<div><h3>Draußen</h3><p class="val num">${de(w.temperature)} <small>°C</small></p></div></div>
    <div class="facts"><span>Gefühlt</span><span class="num">${de(w.apparent_temperature)} °C</span><span>Luftfeuchte</span><span class="num">${de(w.humidity, 0)} %</span><span>Wind</span><span class="num">${de(w.wind_speed, 0)} km/h</span></div><p class="next">${esc(w.description)}</p></article>`
    : `<article class="card"><h3>Draußen</h3><p class="next">Keine Wetterdaten. Der Raspberry Pi braucht dafür Internet.</p></article>`);
  $("cards").innerHTML = out.join("");
}
async function refreshLatest() {
  if (!limits) await loadThresholds();
  latest = await getJSON("/api/latest");
  renderStats(); renderHero(); renderCards();
}

/* ---------- Verlauf und Auswertung ---------- */
function thin(points, max = 240) { // fasst dichte Messreihen zu höchstens max Mittelwerten zusammen
  const size = Math.ceil(points.length / max); if (size < 2) return points;
  const out = [];
  for (let i = 0; i < points.length; i += size) { const s = points.slice(i, i + size); out.push({ x: s.reduce((a, p) => a + p.x, 0) / s.length, y: s.reduce((a, p) => a + p.y, 0) / s.length }); }
  return out;
}
const limitLines = {
  id: "limits",
  beforeDatasetsDraw(c) {
    if (!limits || view.metric === "luftdruck") return;
    const lines = view.metric === "temperatur" ? [[limits.temp_min, "--cu"], [limits.temp_yellow, "--warn"], [limits.temp_red, "--bad"]] : [[limits.humidity_yellow, "--warn"], [limits.humidity_red, "--bad"]];
    const { ctx, chartArea: a, scales: { y } } = c;
    ctx.save(); ctx.setLineDash([6, 5]); ctx.lineWidth = 1.5;
    for (const [v, col] of lines) if (v > y.min && v < y.max) { ctx.strokeStyle = css(col); ctx.beginPath(); ctx.moveTo(a.left, y.getPixelForValue(v)); ctx.lineTo(a.right, y.getPixelForValue(v)); ctx.stroke(); }
    ctx.restore();
  },
};
async function loadHistory() {
  const data = await getJSON(`/api/history?metric=${view.metric}&hours=${view.hours}`);
  const by = {};
  for (const p of data.points) (by[p.sensor] ??= []).push({ x: p.ts * 1000, y: p.value });
  const colors = { dht22: css("--cu"), bme280: css("--hi") }, ink = css("--mut"), line = css("--line"), long = Number(view.hours) > 24, unit = METRIC[view.metric].unit;
  const fmt = (v, full) => new Date(v).toLocaleString("de-DE", long || full ? { day: "2-digit", month: "2-digit", ...(full || view.hours === "168" ? { hour: "2-digit", minute: "2-digit" } : {}) } : { hour: "2-digit", minute: "2-digit" });
  Chart.defaults.font.family = '"IBM Plex Sans", sans-serif'; Chart.defaults.font.size = 13; Chart.defaults.color = ink;
  chart?.destroy();
  chart = new Chart($("chart"), {
    type: "line", plugins: [limitLines],
    data: { datasets: Object.entries(by).map(([s, pts]) => ({ label: s.toUpperCase(), data: thin(pts), borderColor: colors[s] ?? ink, backgroundColor: colors[s] ?? ink, borderWidth: 2.5, pointRadius: 0, pointHitRadius: 12, tension: .3 })) },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false, parsing: false, interaction: { mode: "nearest", axis: "x", intersect: false },
      scales: {
        x: { type: "linear", min: Date.now() - view.hours * 36e5, max: Date.now(), grid: { display: false }, border: { color: line }, ticks: { maxTicksLimit: 7, maxRotation: 0, callback: (v) => fmt(v) } },
        y: { grace: "15%", grid: { color: line }, border: { display: false }, ticks: { maxTicksLimit: 6, callback: (v) => `${Number(v).toLocaleString("de-DE")} ${unit}` } },
      },
      plugins: { legend: { position: "top", align: "start", labels: { usePointStyle: true, pointStyle: "line", pointStyleWidth: 26 } }, tooltip: { callbacks: { title: (i) => fmt(i[0].parsed.x, true), label: (i) => ` ${i.dataset.label}: ${de(i.parsed.y)} ${unit}` } } },
    },
  });
}
async function loadAnalysis() {
  const data = await getJSON(`/api/analysis?metric=${view.metric}&hours=${view.hours}`), e = Object.entries(data.sensors), u = METRIC[view.metric].unit;
  $("analysis-sub").textContent = `${METRIC[view.metric].name}, ${{ 1: "letzte Stunde", 6: "letzte 6 Stunden", 24: "letzte 24 Stunden", 168: "letzte 7 Tage", 720: "letzte 30 Tage" }[view.hours]}`;
  if (!e.length) { $("analysis").innerHTML = "<p>Keine Messwerte im gewählten Zeitraum.</p>"; return; }
  const row = (name, f) => `<tr><th scope="row">${name}</th>${e.map(([, s]) => `<td class="num">${f(s)}</td>`).join("")}</tr>`;
  $("analysis").innerHTML = `<table><tr><th></th>${e.map(([s]) => `<th scope="col">${esc(s.toUpperCase())}</th>`).join("")}</tr>${row("Mittelwert", (s) => `${de(s.stats.mean)} ${u}`)}${row("Median", (s) => `${de(s.stats.median)} ${u}`)}${row("Kleinster Wert", (s) => `${de(s.stats.minimum)} ${u}`)}${row("Größter Wert", (s) => `${de(s.stats.maximum)} ${u}`)}${row("Standardabweichung", (s) => s.stats.stdev == null ? "–" : `${de(s.stats.stdev, 2)} ${u}`)}${row("Trend pro Stunde", (s) => s.trend_per_hour == null ? "–" : `${s.trend_per_hour > 0 ? "+" : ""}${de(s.trend_per_hour, 2)} ${u}`)}${e[0][1].red_limit != null ? row(`Anteil über ${de(e[0][1].red_limit, 0)} ${u}`, (s) => `${de(s.share_above_red_pct)} %`) : ""}${row("Messungen", (s) => s.stats.count.toLocaleString("de-DE"))}</table>`;
}
const loadCharts = () => Promise.all([loadHistory(), loadAnalysis()]);

/* ---------- Bedienung ---------- */
async function loadThresholds() {
  limits = await getJSON("/api/thresholds");
  for (const [key, value] of Object.entries(limits)) $("thresholds-form").elements[key].value = value;
}
$("thresholds-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const msg = $("thresholds-msg");
  try {
    limits = await getJSON("/api/thresholds", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.fromEntries(new FormData(event.target))) });
    msg.className = "good"; msg.textContent = "Grenzwerte gespeichert.";
    await Promise.all([refreshLatest(), loadCharts(), loadTotal()]);
  } catch (error) { msg.className = "badt"; msg.textContent = `Nicht gespeichert: ${error.message}`; }
});
function press(group, value) { for (const b of $(group).children) b.setAttribute("aria-pressed", String((b.value || b.dataset.th) === value)); }
for (const id of ["metric", "hours"]) {
  press(id, view[id]);
  $(id).addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; view[id] = b.value; press(id, b.value); safe(loadCharts); });
}
function theme(t) { if (t === "auto") delete document.documentElement.dataset.uth; else document.documentElement.dataset.uth = t; press("theme", t); }
let saved = "auto"; try { saved = localStorage.getItem("smart-classroom-theme") || "auto"; } catch {}
theme(saved);
$("theme").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; try { localStorage.setItem("smart-classroom-theme", b.dataset.th); } catch {} theme(b.dataset.th); safe(loadHistory); });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => safe(loadHistory));
if (window.SHOW_DEMO || new URLSearchParams(location.search).has("demo")) {
  $("demo").hidden = false;
  $("demo").addEventListener("change", (e) => { demo[e.target.dataset.demo] = e.target.value; renderHero(); });
}
const tabs = [...document.querySelectorAll(".tabs a")];
function markTab() { let cur = tabs[0]; for (const a of tabs) if (document.querySelector(a.hash).getBoundingClientRect().top < 160) cur = a; for (const a of tabs) a.classList.toggle("on", a === cur); }
addEventListener("scroll", markTab, { passive: true }); markTab();

safe(async () => { await refreshLatest(); await Promise.all([loadCharts(), loadTotal()]); });
setInterval(() => safe(refreshLatest), 30000);
setInterval(() => safe(() => Promise.all([loadCharts(), loadTotal()])), 60000);

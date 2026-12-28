const $ = (id) => document.getElementById(id);
const METRIC = {
  temperatur: { name: "Temperatur", unit: "°C", min: 10, max: 35 },
  luftfeuchte: { name: "Luftfeuchte", unit: "%", min: 0, max: 100 },
  luftdruck: { name: "Luftdruck", unit: "hPa", min: 950, max: 1050 },
};
const SEASON = { winter: "Winter", spring: "Frühling", summer: "Sommer", autumn: "Herbst" };
const SKY = { clear: "klar", partly: "leicht bewölkt", cloudy: "bewölkt", fog: "Nebel", rain: "Regen", snow: "Schneefall" };
let limits = null, latest = null, forecast = null, chart = null, page = "uebersicht";
const view = { metric: "temperatur", hours: "24" };
const demo = { action: "", weather: "", time: "" };

const de = (v, d = 1) => Number(v).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d, signDisplay: "negative" }).replace("-", "−");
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

/* ---------- Zusammenfassung ---------- */
function ring(share, size) {
  const r = size / 2 - 6, c = 2 * Math.PI * r, pct = Math.round(share * 100), m = size / 2;
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="${pct} Prozent"><circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="var(--line)" stroke-width="8"/>${pct ? `<circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="var(--ok)" stroke-width="8" stroke-dasharray="${c * share} ${c}" transform="rotate(-90 ${m} ${m})"/>` : ""}<text x="50%" y="50%" dy=".35em" text-anchor="middle" class="num" font-size="${size / 4.2}" font-weight="600" fill="var(--ink)">${pct}%</text></svg>`;
}
async function loadTotal() {
  const [t, h] = await Promise.all(["temperatur", "luftfeuchte"].map((m) => getJSON(`/api/history?metric=${m}&hours=24`)));
  if (!limits) return;
  const good = t.points.filter((p) => p.value > limits.temp_min && p.value < limits.temp_yellow).length + h.points.filter((p) => p.value < limits.humidity_yellow).length;
  const all = t.points.length + h.points.length, share = all ? good / all : 0;
  $("total-ring").innerHTML = ring(share, 84);
  $("total-text").textContent = all ? `${Math.round(share * 100)} % der Werte für Temperatur und Luftfeuchte lagen im grünen Bereich.` : "Noch keine Messwerte.";
}
function renderStats() {
  const age = latest.updated ? Date.now() / 1000 - latest.updated : Infinity;
  const sensors = new Set(latest.readings.filter((r) => Date.now() / 1000 - r.ts < 300).map((r) => r.sensor));
  const time = latest.updated ? new Date(latest.updated * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "–";
  $("stats").innerHTML = `<span class="stat ${sensors.size < 2 ? "old" : ""}"><b>${sensors.size}/2</b>Sensoren aktiv</span><span class="stat ${age > 300 ? "old" : ""}"><b>${time}</b>${age > 300 ? "letzte Messung, veraltet" : "letzte Messung"}</span>`;
  $("group").textContent = latest.group ? `Gruppe ${latest.group}, ` : "";
}

/* ---------- Empfehlung und Fensterszene ---------- */
// Jahreszeit nach dem Datum: Winter ab 1. Dezember, Frühling ab 1. März, Sommer ab 1. Juni, Herbst ab 1. September
const seasonNow = () => ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"][new Date().getMonth()];
function skyOf(w) {
  const code = w?.weather_code;
  if (code == null || code < 0) return null;
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "snow";
  if (code >= 51) return "rain";
  if (w.precipitation >= 0.1 && w.temperature != null) return w.temperature <= 0.5 ? "snow" : "rain";
  return code >= 45 ? "fog" : code >= 3 ? "cloudy" : code === 2 ? "partly" : "clear";
}
const strength = (code) => ([51, 53, 56, 61, 71, 77, 80, 85].includes(code) ? 0.5 : [65, 67, 75, 82, 86, 95, 96, 97, 99].includes(code) ? 1 : 0.75);
const DEMO_WEATHER = {
  spring: ["spring", { weather_code: 1 }], summer: ["summer", { weather_code: 0 }], autumn: ["autumn", { weather_code: 1 }], rain: ["autumn", { weather_code: 63 }],
  winter: ["winter", { weather_code: 2 }], winterrain: ["winter", { weather_code: 63 }], snow: ["winter", { weather_code: 73 }], fog: ["autumn", { weather_code: 45 }],
};
const DEMO_REC = { ok: ["green", "Raumluft in Ordnung"], soon: ["yellow", "Bald lüften"], close: ["yellow", "Zu kalt – Fenster schließen"], open: ["red", "Jetzt lüften"] };
function renderHero() {
  const [season, w] = DEMO_WEATHER[demo.weather] ?? [seasonNow(), latest?.weather], sky = skyOf(w), power = strength(w?.weather_code);
  const place = latest?.location ?? { latitude: 52.52, longitude: 13.41 }, when = new Date();
  if (demo.weather) when.setMonth({ spring: 3, summer: 6, autumn: 9, winter: 0 }[season], 15);
  if (demo.time !== "") when.setHours(Math.floor(demo.time), (demo.time % 1) * 60, 0, 0);
  const rec = demo.action ? { level: DEMO_REC[demo.action][0], headline: DEMO_REC[demo.action][1], action: demo.action, reasons: ["Vorschau"] } : latest?.recommendation;
  // Schnee liegt nur, wenn es schneit oder der Wetterdienst eine Schneedecke meldet
  const white = sky === "snow" || w?.snow_depth >= 0.01;
  Scene.set({
    ground: white ? "snow" : season, cloud: { clear: 0, partly: 0.35, cloudy: 1, fog: 1, rain: 1, snow: 1 }[sky] ?? 0.35,
    rain: sky === "rain" ? power : 0, snow: sky === "snow" ? power : 0, fog: sky === "fog" ? 0.85 : 0,
    sun: Scene.sunPosition(when, place.latitude, place.longitude), action: rec?.action ?? "ok",
  });
  const label = sky ? `${SEASON[season]}, ${SKY[sky]}` : `${SEASON[season]}, keine Wetterdaten`;
  $("scene-label").textContent = label; $("scene").setAttribute("aria-label", `Fenster mit Blick nach draußen: ${label}`);

  $("hero").dataset.level = rec?.level ?? "unknown";
  $("rec-title").textContent = rec?.headline ?? "Warte auf Messwerte";
  $("rec-reasons").textContent = rec ? rec.reasons.join(", ") || "Temperatur und Luftfeuchte liegen im grünen Bereich." : "Sobald ein Sensor Werte liefert, erscheint hier die Empfehlung.";
  const minutes = season === "winter" ? 5 : 10;
  $("rec-step").textContent = { ok: "Die Fenster können zu bleiben.", soon: `In der nächsten Pause ${minutes} Minuten lüften.`, open: `Fenster ganz öffnen, etwa ${minutes} Minuten lang.`, close: "Fenster schließen und die Heizung prüfen." }[rec?.action] ?? "";
}

/* ---------- Wetter und Tagesplan ---------- */
const ICON = {
  air: '<svg viewBox="0 0 44 44" aria-hidden="true" fill="none" stroke="var(--cu)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h36v28H4zM22 8v28"/><path d="M22 8l12 5v28l-12-5"/></svg>',
  heat: '<svg viewBox="0 0 44 44" aria-hidden="true" fill="none" stroke="var(--heat)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 19h30v18H7zM14 19v18M22 19v18M30 19v18"/><path d="M14 13c-2-3 2-4 0-8M22 13c-2-3 2-4 0-8M30 13c-2-3 2-4 0-8"/></svg>',
};
function renderPlan() {
  const p = forecast?.plan;
  $("today").hidden = !p;
  $("place").textContent = forecast ? forecast.location.name || `Standort ${de(forecast.location.latitude, 2)} / ${de(forecast.location.longitude, 2)} (Berlin ist voreingestellt). Den Ort eurer Schule legt ihr in den Einstellungen fest.` : "";
  if (!p) { $("plan").innerHTML = '<p class="block">Keine Vorhersage verfügbar. Der Raspberry Pi braucht dafür Internet.</p>'; $("hours24").innerHTML = ""; $("days").innerHTML = ""; return; }
  $("today").innerHTML = `<a class="plan" href="#wetter">${ICON.air}<div><p class="cap">Lüften</p><h3>${esc(p.ventilation.title)}</h3></div></a><a class="plan" href="#wetter">${ICON.heat}<div><p class="cap">Heizen</p><h3>${esc(p.heating.title)}</h3></div></a>`;
  $("plan").innerHTML = `<article class="plan">${ICON.air}<div><p class="cap">Lüften</p><h3>${esc(p.ventilation.title)}</h3><p>${esc(p.ventilation.detail)}</p><p>Dauer: etwa ${p.ventilation.minutes} Minuten mit weit offenem Fenster.</p></div></article>
    <article class="plan">${ICON.heat}<div><p class="cap">Heizen</p><h3>${esc(p.heating.title)}</h3><p>${esc(p.heating.detail)}</p></div></article>
    ${p.notes.length ? `<ul class="notes">${p.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}`;
  const today = forecast.now.slice(0, 10);
  $("days").innerHTML = forecast.days.map((d) => `<article class="day">${weatherIcon({ weather_code: d.weather_code, is_day: 1 })}<div><b>${d.date === today ? "Heute" : new Date(`${d.date}T12:00`).toLocaleDateString("de-DE", { weekday: "long" })}</b><div class="num">${de(d.max, 0)}° / ${de(d.min, 0)}°</div><div class="small">${esc(d.description)}${d.precipitation_probability >= 20 ? `, ${de(d.precipitation_probability, 0)} %` : ""}</div></div></article>`).join("");
  drawHours();
}
function drawHours() { // Temperaturkurve, Niederschlag und geplante Zeiten für die nächsten 24 Stunden
  const box = $("hours24"), W = box.clientWidth, hs = forecast?.hours; if (!W || !hs?.length) return;
  const H = 250, L = 10, n = hs.length, step = (W - 2 * L) / n, x = (i) => L + (i + .5) * step, ts = hs.map((h) => h.temperature);
  const lo = Math.min(...ts), hi = Math.max(...ts), y = (v) => 150 - 62 * (v - lo) / Math.max(hi - lo, 3), at = (iso) => (new Date(iso) - new Date(hs[0].time)) / 36e5;
  const band = (e, color, name) => { if (!e?.from) return ""; const a = Math.max(0, at(e.from)), b = Math.min(n, at(e.to)); return b <= a ? "" : `<rect x="${L + a * step}" y="24" width="${(b - a) * step}" height="184" fill="${color}" opacity=".14"/><rect x="${L + a * step}" y="24" width="${(b - a) * step}" height="3" fill="${color}"/><text x="${L + (a + b) / 2 * step}" y="17" text-anchor="middle" style="fill:var(--ink);font-weight:600">${name}</text>`; };
  const every = W < 560 ? 4 : W < 900 ? 3 : 2;
  const line = hs.map((h, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(h.temperature).toFixed(1)}`).join("");
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Temperatur zwischen ${de(lo, 0)} und ${de(hi, 0)} Grad in den nächsten 24 Stunden">${band(forecast.plan?.ventilation, "var(--cu)", "Lüften")}${band(forecast.plan?.heating, "var(--heat)", "Heizen")}
    ${hs.map((h, i) => h.precipitation > 0 ? `<rect x="${x(i) - step * .32}" y="${208 - Math.min(40, 6 + h.precipitation * 12)}" width="${step * .64}" height="${Math.min(40, 6 + h.precipitation * 12)}" fill="var(--cu)" opacity=".55"/>` : "").join("")}
    <path d="M${L} 208H${W - L}" stroke="var(--line)"/><path d="${line}" fill="none" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>
    ${hs.map((h, i) => i % every ? "" : `<text x="${x(i)}" y="${y(h.temperature) - 12}" text-anchor="middle" class="num" style="fill:var(--ink);font-weight:600">${de(h.temperature, 0)}°</text><g transform="translate(${x(i) - 14} 30)">${weatherIcon(h, 28)}</g><text x="${x(i)}" y="228" text-anchor="middle" class="num">${Number(h.time.slice(11, 13))}</text>`).join("")}
    <text x="${W - L}" y="246" text-anchor="end">Uhrzeit, Balken: Niederschlag</text></svg>`;
}
async function loadForecast() {
  try { forecast = await getJSON("/api/forecast"); } catch { forecast = null; }
  renderPlan();
}
new ResizeObserver(() => drawHours()).observe($("hours24"));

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
function weatherIcon(w, size = 92) {
  const sky = skyOf(w), night = w.is_day === 0, line = 'fill="none" stroke-width="4.5" stroke-linecap="round"';
  const sun = night ? '<path d="M55 20a21 21 0 1 0 15 35a25 25 0 0 1-15-35Z" fill="none" stroke="var(--mut)" stroke-width="4.5" stroke-linejoin="round"/>' : `<circle cx="46" cy="42" r="14" fill="none" stroke="var(--warn)" stroke-width="4.5"/><path d="M46 14v7M46 63v7M18 42h7M67 42h7M26 22l5 5M61 57l5 5M66 22l-5 5M31 57l-5 5" stroke="var(--warn)" ${line}/>`;
  const cloud = `<path d="M28 62a14 14 0 0 1 1-28a19 19 0 0 1 36 4a12 12 0 0 1 1 24Z" fill="var(--card)" stroke="var(--mut)" stroke-width="4.5" stroke-linejoin="round"/>`;
  const extra = { rain: `<path d="M34 70l-3 9M48 70l-3 9M62 70l-3 9" stroke="var(--cu)" ${line}/>`, snow: `<path d="M32 74h.1M47 80h.1M62 74h.1" stroke="var(--cu)" ${line.replace("4.5", "7")}/>`, fog: `<path d="M24 72h44M30 81h32" stroke="var(--mut)" ${line}/>` }[sky] ?? "";
  return `<svg width="${size}" height="${size}" viewBox="0 0 92 92" aria-hidden="true">${sky === "clear" ? sun : sky === "partly" ? `<g transform="translate(10 -8) scale(.8)">${sun}</g>${cloud}` : cloud + extra}</svg>`;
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
  $("chart-note").textContent = `${Number(view.hours) > 48 ? "Angezeigt werden Stundenmittel. " : ""}Alle Messwerte bleiben mindestens 30 Tage gespeichert.`;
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
const loadCharts = () => page === "verlauf" ? loadHistory() : page === "auswertung" ? loadAnalysis() : null;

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
  $(id).addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; view[id] = b.value; press(id, b.value); safe(async () => { await loadCharts(); }); });
}
function theme(t) { if (t === "auto") delete document.documentElement.dataset.uth; else document.documentElement.dataset.uth = t; press("theme", t); }
let saved = "auto"; try { saved = localStorage.getItem("smart-classroom-theme") || "auto"; } catch {}
theme(saved);
$("theme").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; try { localStorage.setItem("smart-classroom-theme", b.dataset.th); } catch {} theme(b.dataset.th); safe(async () => { await loadCharts(); }); });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => safe(async () => { await loadCharts(); }));
$("place-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const msg = $("place-msg");
  try {
    const place = await getJSON("/api/location", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: event.target.elements.name.value }) });
    msg.className = "good"; msg.textContent = `Gespeichert: ${place.name}`;
    await Promise.all([refreshLatest(), loadForecast()]);
  } catch (error) { msg.className = "badt"; msg.textContent = `Nicht gespeichert: ${error.message}`; }
});
if (window.SHOW_DEMO || new URLSearchParams(location.search).has("demo")) {
  $("demo").hidden = false;
  const clock = document.querySelector("[data-demo=time]"), now = new Date(); clock.value = now.getHours() + now.getMinutes() / 60;
  $("demo").addEventListener("input", (e) => {
    demo[e.target.dataset.demo] = e.target.value;
    if (demo.time !== "") $("demo-time").textContent = `${Math.floor(demo.time)}:${String((demo.time % 1) * 60).padStart(2, "0")}`;
    renderHero();
  });
}

/* ---------- Seiten ---------- */
const PAGES = { uebersicht: "Übersicht", wetter: "Wetter", verlauf: "Verlauf", auswertung: "Auswertung", einstellungen: "Einstellungen" };
function show() {
  page = PAGES[location.hash.slice(1)] ? location.hash.slice(1) : "uebersicht";
  for (const e of document.querySelectorAll("[data-page]")) e.hidden = !e.dataset.page.split(" ").includes(page);
  for (const a of document.querySelectorAll(".tabs a")) {
    const on = a.getAttribute("href") === `#${page}`; a.classList.toggle("on", on);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  document.title = `${PAGES[page]} – Smart Classroom`; $("charts-title").textContent = PAGES[page];
  scrollTo(0, 0); safe(async () => { await loadCharts(); });
}
addEventListener("hashchange", show);

show();
safe(async () => { await refreshLatest(); await Promise.all([loadCharts(), loadTotal(), loadForecast()]); });
setInterval(() => safe(refreshLatest), 30000);
setInterval(() => safe(async () => { await Promise.all([loadCharts(), loadTotal(), loadForecast()]); }), 60000);

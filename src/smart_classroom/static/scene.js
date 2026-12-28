/* Blick aus dem Fenster: Jahreszeit, Wetter und Tageszeit als Canvas-Animation.
   Benutzung: Scene.set({ season: "winter", sky: "snow", day: true }) */
const Scene = (() => {
  const W = 360, H = 245, TAU = Math.PI * 2;
  const canvas = document.getElementById("view"), main = canvas.getContext("2d");
  const land = document.createElement("canvas"), landCtx = land.getContext("2d"); // Landschaft, nur bei Änderung gezeichnet
  let ctx = main;
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const LOOK = {
    winter: { sky: ["#86a9d1", "#e6eff8"], hills: ["#b9cbe2", "#d6e2f0", "#f7fafd"] },
    spring: { sky: ["#6db4ee", "#e2f3fc"], hills: ["#a5cfae", "#84bd83", "#69a968"] },
    summer: { sky: ["#2f8fe6", "#bfe5fb"], hills: ["#86bd7c", "#5fa65c", "#468f4a"] },
    autumn: { sky: ["#7fa3c8", "#f3e3cf"], hills: ["#c9ac74", "#b98a4d", "#96693a"] },
  };
  const TREES = [[34, 196, 1], [66, 206, .75], [292, 192, 1.1], [330, 204, .8], [246, 202, .6]];
  let now = { season: "summer", sky: "clear", day: true }, parts = [], visible = true, last = 0;
  const rnd = (a, b) => a + Math.random() * (b - a);

  // Schneekristall mit sechs verzweigten Armen, einmal gezeichnet und dann wiederverwendet
  const crystal = document.createElement("canvas");
  crystal.width = crystal.height = 64;
  {
    const c = crystal.getContext("2d");
    c.translate(32, 32); c.strokeStyle = "#fff"; c.lineWidth = 4; c.lineCap = "round";
    for (let i = 0; i < 6; i++) {
      c.rotate(TAU / 6); c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -28);
      for (const [y, l] of [[-11, 6], [-19, 8]]) { c.moveTo(-l, y - l * .7); c.lineTo(0, y); c.lineTo(l, y - l * .7); }
      c.stroke();
    }
  }

  const kind = () => now.sky === "rain" ? "rain" : now.sky === "snow" || now.season === "winter" ? "snow"
    : { spring: "petal", autumn: "leaf" }[now.season];
  const COUNT = { rain: 130, snow: 60, petal: 20, leaf: 22 };
  function particle(k, anywhere) {
    const z = Math.random(); // Tiefe: 0 = weit weg, 1 = nah
    const p = { z, x: rnd(-20, W + 20), y: anywhere ? rnd(-10, H) : -14, a: rnd(0, TAU), va: rnd(-.9, .9), ph: rnd(0, TAU), hue: Math.floor(rnd(0, 3)) };
    p.v = { rain: 330 + 190 * z, snow: 13 + 27 * z, petal: 15 + 17 * z, leaf: 22 + 24 * z }[k];
    p.s = { rain: 7 + 9 * z, snow: 1.6 + 7.4 * z * z, petal: 2.4 + 2 * z, leaf: 3.4 + 3 * z }[k];
    return p;
  }
  function reset() {
    const k = kind(), n = k ? COUNT[k] * (now.sky === "snow" ? 2 : 1) : 0;
    parts = Array.from({ length: n }, () => particle(k, true)).sort((a, b) => a.z - b.z);
  }

  function hill(y, amp, off, color) {
    ctx.beginPath(); ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 6) ctx.lineTo(x, y + Math.sin(x / 62 + off) * amp + Math.sin(x / 27 + off * 2) * amp * .22);
    ctx.lineTo(W, H); ctx.fillStyle = color; ctx.fill();
  }
  const disc = (x, y, r, c) => { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); };
  function tree(x, y, s) {
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    ctx.fillStyle = "#6a5344"; ctx.fillRect(-2.5, -14, 5, 18);
    if (now.season === "winter") {
      for (const [ty, w] of [[-10, 17], [-24, 13.5], [-37, 9.5]]) {
        ctx.fillStyle = "#2f6553"; ctx.beginPath(); ctx.moveTo(0, ty - 22); ctx.lineTo(w, ty); ctx.lineTo(-w, ty); ctx.fill();
        ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(0, ty - 22); ctx.lineTo(w * .62, ty - 8); ctx.quadraticCurveTo(w * .25, ty - 11, 0, ty - 7); ctx.quadraticCurveTo(-w * .3, ty - 12, -w * .62, ty - 8); ctx.fill();
      }
    } else {
      const c = { spring: ["#e58fb4", "#f3b3cd", "#fad3e2"], summer: ["#2f7a45", "#3f9152", "#58a862"], autumn: ["#b5502a", "#d57a2c", "#e9a03b"] }[now.season];
      disc(-9, -25, 12, c[0]); disc(10, -26, 12, c[0]); disc(0, -36, 14, c[1]); disc(-5, -30, 8, c[1]); disc(-4, -41, 6, c[2]); disc(8, -32, 5, c[2]);
    }
    ctx.restore();
  }
  function cloud(x, y, s, color) {
    ctx.fillStyle = color; ctx.beginPath();
    for (const [dx, dy, r] of [[-20, 3, 11], [-6, -5, 15], [11, -2, 13], [25, 4, 9]]) { ctx.moveTo(x + (dx + r) * s, y + dy * s); ctx.arc(x + dx * s, y + dy * s, r * s, 0, TAU); }
    ctx.rect(x - 20 * s, y + 2 * s, 45 * s, 12 * s); ctx.fill();
  }
  function sun(t, low) {
    const x = 268, y = low ? 74 : 52, r = low ? 15 : 21;
    const g = ctx.createRadialGradient(x, y, r * .6, x, y, r * 4.6);
    g.addColorStop(0, "rgba(255,232,150,.85)"); g.addColorStop(1, "rgba(255,232,150,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    if (!low) {
      ctx.save(); ctx.translate(x, y); ctx.rotate(t * .12); ctx.fillStyle = "rgba(255,214,84,.9)";
      for (let i = 0; i < 12; i++) { ctx.rotate(TAU / 12); const l = r + 13 + 3 * Math.sin(t * 1.6 + i * 2.1); ctx.beginPath(); ctx.moveTo(-2.7, -r - 4); ctx.lineTo(0, -l); ctx.lineTo(2.7, -r - 4); ctx.fill(); }
      ctx.restore();
    }
    disc(x, y, r, low ? "#ffeeb8" : "#ffd23f");
  }

  function drawLand() {
    const look = LOOK[now.season];
    land.width = canvas.width; land.height = canvas.height; ctx = landCtx;
    ctx.setTransform(land.width / W, 0, 0, land.height / H, 0, 0);
    hill(168, 11, .6, look.hills[0]); hill(188, 9, 2.4, look.hills[1]);
    for (const [x, y, s] of TREES) tree(x, y, s);
    hill(216, 6, 4.4, look.hills[2]);
    if (!now.day) { ctx.globalCompositeOperation = "source-atop"; ctx.fillStyle = "rgba(12,26,62,.6)"; ctx.fillRect(0, 0, W, H); }
    ctx = main;
  }

  function draw(t, dt) {
    const look = LOOK[now.season], grey = now.sky !== "clear", k = kind();
    const g = ctx.createLinearGradient(0, 0, 0, H * .8);
    const sky = now.day ? (grey ? ["#8495ad", "#d3dbe5"] : look.sky) : ["#0b1838", grey ? "#33435f" : "#355285"];
    g.addColorStop(0, sky[0]); g.addColorStop(1, sky[1]); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

    if (!now.day && !grey) for (let i = 0; i < 46; i++) disc((i * 73.7) % W, (i * 37.3) % 130, .5 + (i % 3) * .35, `rgba(255,255,255,${(.55 + .4 * Math.sin(t * 1.3 + i)).toFixed(2)})`);
    if (!now.day && !grey) { disc(272, 52, 17, "#f3efd9"); disc(279, 47, 14.5, "#142650"); }
    if (now.day && !grey) sun(t, now.season === "winter");
    const shade = now.day ? (grey ? "rgba(236,240,246,.92)" : "rgba(255,255,255,.9)") : "rgba(110,128,165,.55)";
    const clouds = grey ? [[0, 44, 1.5, 5], [120, 70, 1.15, 7], [230, 38, 1.7, 4], [330, 74, 1.2, 6]] : [[60, 58, .85, 6], [250, 88, .62, 4]];
    for (const [x, y, s, v] of clouds) cloud(((x + t * v) % (W + 130)) - 65, y, s, shade);

    ctx.drawImage(land, 0, 0, W, H);

    if (now.season === "summer" && now.day && !grey) { // Vögel
      ctx.strokeStyle = "#1f3b63"; ctx.lineWidth = 1.6; ctx.lineCap = "round";
      for (const [o, y] of [[0, 96], [24, 106], [40, 92]]) { const x = ((t * 16 + o) % (W + 80)) - 30, f = Math.sin(t * 7 + o) * 3.4; ctx.beginPath(); ctx.moveTo(x - 6, y - f); ctx.quadraticCurveTo(x - 2, y - 2, x, y); ctx.quadraticCurveTo(x + 2, y - 2, x + 6, y - f); ctx.stroke(); }
    }

    for (let i = 0; i < parts.length; i++) {
      const p = parts[i];
      p.y += p.v * dt; p.a += p.va * dt;
      p.x += (k === "rain" ? -55 : Math.sin(t * .8 + p.ph) * (7 + 12 * p.z) - (k === "leaf" ? 9 : 3)) * dt;
      if (p.y > H + 14) { Object.assign(p, particle(k, false), { z: p.z, v: p.v, s: p.s }); }
      if (p.x < -24) p.x = W + 20;
      if (k === "rain") { ctx.strokeStyle = `rgba(214,232,250,${.35 + .4 * p.z})`; ctx.lineWidth = .7 + p.z * .8; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + p.s * .17, p.y - p.s); ctx.stroke(); continue; }
      if (k === "snow" && p.s < 4) { disc(p.x, p.y, p.s * .55, "rgba(255,255,255,.9)"); continue; }
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.a);
      if (k === "snow") { ctx.globalAlpha = .95; ctx.drawImage(crystal, -p.s, -p.s, p.s * 2, p.s * 2); }
      else {
        ctx.scale(1, .45 + .55 * Math.abs(Math.cos(t * 1.4 + p.ph)));
        ctx.fillStyle = (k === "leaf" ? ["#c4552a", "#e08a2e", "#a8401f"] : ["#f7bdd4", "#fbd9e6", "#ee9dbf"])[p.hue];
        ctx.beginPath(); ctx.moveTo(-p.s, 0); ctx.quadraticCurveTo(0, -p.s * 1.1, p.s, 0); ctx.quadraticCurveTo(0, p.s * 1.1, -p.s, 0); ctx.fill();
        if (k === "leaf") { ctx.strokeStyle = "rgba(70,30,10,.5)"; ctx.lineWidth = .6; ctx.beginPath(); ctx.moveTo(-p.s * 1.35, 0); ctx.lineTo(p.s * .8, 0); ctx.stroke(); }
      }
      ctx.restore();
    }
  }
  function fit() {
    const d = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w) return;
    canvas.width = Math.round(w * d); canvas.height = Math.round(h * d);
    ctx.setTransform(canvas.width / W, 0, 0, canvas.height / H, 0, 0);
    ctx.imageSmoothingQuality = "high"; drawLand();
    if (still.matches) draw(4, 0);
  }
  function loop(ms) {
    requestAnimationFrame(loop);
    if (!visible || still.matches || ms - last < 30) return; // rund 30 Bilder pro Sekunde reichen
    const dt = Math.min((ms - last) / 1000, .1); last = ms; draw(ms / 1000, dt);
  }
  new ResizeObserver(fit).observe(canvas);
  new IntersectionObserver((e) => { visible = e[e.length - 1].isIntersecting; }).observe(canvas);
  reset(); requestAnimationFrame(loop);
  return {
    set(next) {
      if (next.season === now.season && next.sky === now.sky && next.day === now.day) return;
      now = next; reset(); drawLand(); if (still.matches) draw(4, 0);
    },
  };
})();

/* Fensterszene (WebGL 2): gerenderter Raum + gerenderte Landschaft, dazu Himmel, Wetter und Licht live berechnet.
   Scene.set({ ground, cloud, rain, snow, fog, sun: { elevation, azimuth }, action }) */
const Scene = (() => {
  const canvas = document.getElementById("view"), gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "low-power" });
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const DIR = window.SCENE_FILES ? (n) => window.SCENE_FILES[n] : (n) => `/static/scene/${n}.webp`;
  const OPEN = 9, AJAR = 5; // Zahl der gerenderten Fensterstellungen: b00…b09 (beide Flügel), r01…r05 (rechter Flügel)
  const pad = (n) => String(n).padStart(2, "0");
  let want = null, cur = null, action = "ok", started = 0, visible = true, last = 0;

  /* Sonnenstand in Grad für Ort und Zeitpunkt (Näherung, auf etwa 1 Grad genau) */
  function sunPosition(date, lat, lon) {
    const rad = Math.PI / 180, d = date / 864e5 - 10957.5, g = (357.529 + .98560028 * d) * rad, L = 280.459 + .98564736 * d;
    const l = (L + 1.915 * Math.sin(g) + .02 * Math.sin(2 * g)) * rad, e = 23.439 * rad;
    const ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)), dec = Math.asin(Math.sin(e) * Math.sin(l));
    const H = ((280.46062 + 360.98564737 * d + lon) * rad) - ra;
    const el = Math.asin(Math.sin(lat * rad) * Math.sin(dec) + Math.cos(lat * rad) * Math.cos(dec) * Math.cos(H));
    const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(lat * rad) - Math.sin(lat * rad) * Math.cos(H));
    return { elevation: el / rad, azimuth: (az / rad + 360) % 360 };
  }

  const VS = `#version 300 es
in vec2 p; out vec2 uv; void main(){ uv = p*.5+.5; uv.y = 1.-uv.y; gl_Position = vec4(p,0,1); }`;
  const FS = `#version 300 es
precision highp float;
in vec2 uv; out vec4 o;
uniform sampler2D landSun, landGrey, roomA, roomB;
uniform float mixer, t, cloud, rain, snow, fog, elev, az, openess, air, lamp;
const vec4 BOX = vec4(.20,.10,.60,.72); // Fensteröffnung im Bild: x, y, Breite, Höhe

float h1(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
vec2 h2(vec2 p){ float n = h1(p); return vec2(n, h1(p+n+3.7)); }
float noise(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<5;i++){ s+=a*noise(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5; } return s; }

vec3 tint(){ // Farbe des Tageslichts nach Sonnenhöhe
  vec3 night=vec3(.085,.115,.21), blue=vec3(.24,.31,.48), gold=vec3(1.04,.79,.58), day=vec3(1.);
  vec3 c = mix(night, blue, smoothstep(-13.,-4.,elev));
  c = mix(c, gold, smoothstep(-4.,2.5,elev)); c = mix(c, day, smoothstep(3.,15.,elev));
  vec3 g = vec3(dot(c,vec3(.3,.55,.15)));
  return mix(c, g*vec3(.93,.98,1.05), cloud*.85);
}
vec3 sky(vec2 q, vec3 L){ // q: 0..1 im Fensterbild, y nach unten; Horizont bei etwa .47
  float up = clamp((.50-q.y)/.50,0.,1.);
  float dayf = smoothstep(-7.,10.,elev), dusk = smoothstep(-9.,-1.,elev)*(1.-smoothstep(4.,16.,elev));
  vec3 c = mix(vec3(.66,.80,.93), vec3(.20,.43,.78), pow(up,.65));
  c = mix(mix(vec3(.075,.105,.19),vec3(.018,.030,.075),up), c, dayf);
  vec2 sp = vec2(.5+(az-180.)/95., .47-elev*.0105);
  vec2 dv = (q-sp)*vec2(1.45,1.); float ds = length(dv);
  c = mix(c, mix(vec3(1.,.60,.33),vec3(.47,.50,.66),smoothstep(0.,.85,up)), dusk*(.85-.45*smoothstep(0.,.9,abs(q.x-sp.x))));
  float clear = 1.-cloud;
  if(elev>-2.) c += clear*(vec3(1.,.93,.78)*smoothstep(.026,.018,ds)*3. + vec3(1.,.80,.50)*(.32*exp(-ds*9.)+.12*exp(-ds*3.)))*smoothstep(-2.,1.,elev);
  if(elev<-6.){ // Sterne und Mond
    vec2 g=q*vec2(90.,62.), id=floor(g); vec2 r=h2(id); float s=step(.93,r.x)*smoothstep(.12,.0,length(fract(g)-.5-(r.yx-.5)*.5));
    c += clear*s*(.5+.5*sin(t*(.7+r.y)+r.x*40.))*.75;
    vec2 m=(q-vec2(.27,.17))*vec2(1.45,1.); float dm=length(m);
    c += clear*(vec3(.93,.92,.86)*smoothstep(.031,.028,dm)*(.70+.35*fbm(m*60.)) + vec3(.20,.24,.34)*exp(-dm*9.)*.6);
  }
  // Wolken: perspektivisch auf eine Ebene projiziert, zur Sonne hin beleuchtet
  float z = max(.52-q.y,.035); vec2 w = vec2((q.x-.5)/z*.55, 1./z*.42) + vec2(t*.006, t*.002);
  float n = fbm(w*1.25), n2 = fbm(w*1.25+vec2((sp.x-q.x)*.35,-.16));
  float cover = mix(.60,.20,cloud), den = smoothstep(cover,cover+.27,n)*smoothstep(.035,.12,.52-q.y+.03);
  float lit = clamp(.72+(n-n2)*2.4,0.,1.25);
  vec3 cc = mix(vec3(.60,.65,.73),vec3(1.),lit); cc = mix(cc, vec3(.50,.54,.60)+.26*(n-.4), cloud);
  cc *= mix(vec3(.05,.065,.10), vec3(1.), dayf); cc = mix(cc, cc*vec3(1.25,.72,.55), dusk*(1.-cloud));
  c = mix(c, vec3(.60,.65,.71)*max(L*1.02,vec3(.02)), cloud*.94);
  return mix(c, cc, den*mix(.92,.62,cloud));
}
vec3 outside(vec2 q, float blur){
  vec3 L = tint();
  vec2 l = vec2(q.x*.94+.03, q.y*.90+.06);
  vec4 a = mix(texture(landSun,l,blur), texture(landGrey,l,blur), cloud);
  vec3 c = sky(q,L)*(1.-a.a) + a.rgb*L;
  float depth = smoothstep(.95,.50,q.y)*.75+.25; // zum Horizont hin dichter
  vec3 fc = vec3(.74,.78,.82)*(.05+.95*dot(L,vec3(.33)));
  return mix(c, fc, clamp(fog*depth + rain*.30*depth*depth + snow*.42*depth*depth,0.,.96));
}
// Regentropfen auf der Scheibe: liefert Versatz (xy) und Deckung (z)
vec3 drops(vec2 q){
  vec3 r=vec3(0.);
  for(int k=0;k<2;k++){
    float s=k==0?17.:29.; vec2 g=q*vec2(1.45,1.)*s, id=floor(g), f=fract(g)-.5; vec2 n=h2(id+float(k)*17.);
    float life=fract(n.x+t*.05*(.4+n.y)); vec2 d=f-(n-.5)*.55; float rad=(.10+.17*n.y)*smoothstep(0.,.12,life)*smoothstep(1.,.8,life);
    float m=smoothstep(rad,rad*.72,length(d*vec2(1.,.86)))*step(1.-rain*.85,h1(id+5.3)); r+=vec3(d/s*m*2.6,m);
  }
  vec2 g=q*vec2(1.45,1.)*vec2(13.,2.2); float col=floor(g.x), hn=h1(vec2(col,3.)); g.y-=t*.16*(.4+hn); // ablaufende Tropfen
  vec2 id=vec2(col,floor(g.y)), f=fract(g)-.5; float hr=h1(id); float wob=(hr-.5)*.45+.06*sin(q.y*38.+hr*20.);
  vec2 d=vec2(f.x-wob,(f.y+.18)*5.); float on=step(1.-rain*.6,hr);
  float head=smoothstep(.19,.12,length(d*vec2(1.,.62)))*on, trail=smoothstep(.055,.02,abs(d.x))*smoothstep(0.,-.06,f.y+.18)*smoothstep(-.32,-.10,f.y)*on*.5;
  return r+vec3(d/vec2(13.,11.)*head*2.1,max(head,trail));
}
float streaks(vec2 q){ // fallender Regen in drei Tiefen
  float s=0.;
  for(int i=0;i<3;i++){ float k=float(i), sc=26.+k*24.; vec2 g=vec2(q.x*1.45+q.y*.055,q.y); g.x*=sc; float c=floor(g.x), r=h1(vec2(c,k)); g.y*=2.1+k*.8; g.y-=t*(3.6+r*1.5); float id=floor(g.y+r*7.), a=h1(vec2(c+k*31.,id));
    float y=fract(g.y+r*7.); s+=step(1.-rain*.62,a)*smoothstep(.5,.0,abs(fract(g.x)-.5)*(3.4-k*.6))*smoothstep(0.,.35,y)*smoothstep(.62,.35,y)*(.22-.05*k); }
  return s;
}
float flakes(vec2 q){ // Schneefall: weiche Flocken in fünf Tiefenebenen
  float s=0.;
  for(int i=0;i<5;i++){ float k=float(i), sc=5.+k*k*1.3+k*3.; vec2 g=q*vec2(1.45,1.)*sc; g.y-=t*(1.25+k*.16)*(.55+.05*k); g.x+=sin(t*.35+k*1.9+q.y*2.5)*.45+t*.12;
    vec2 id=floor(g), n=h2(id+k*13.); vec2 d=fract(g)-.5-(n-.5)*.62; float r=.055+.075*n.x; s+=step(1.-snow*.85,h1(id+k*7.7))*smoothstep(r,r*(i==0?.05:.35),length(d))*(i==0?.45:.88); }
  return min(s,1.);
}
void main(){
  vec2 ruv=uv; // Vorhänge bewegen sich im Luftzug
  float cur = smoothstep(.02,.07,uv.x)*smoothstep(.20,.16,uv.x)+smoothstep(.81,.85,uv.x)*smoothstep(.98,.93,uv.x);
  ruv.x += cur*air*pow(uv.y,1.6)*(.010*sin(t*1.7+uv.y*4.+uv.x*9.)+.005*sin(t*3.1+uv.y*9.));
  vec4 room = mix(texture(roomA,ruv), texture(roomB,ruv), mixer);
  vec3 L = tint(); vec3 c = vec3(0.);
  if(room.a<.998){
    vec2 q=(uv-BOX.xy)/BOX.zw; float glass=1.-openess; vec3 d=vec3(0.);
    if(rain>.01) d=drops(q)*glass;
    c = outside(q-d.xy*3.2, d.z>.3?0.:rain*glass*1.6);
    if(rain>.01){ c+=streaks(q)*vec3(.55,.60,.66)*(.12+.88*dot(L,vec3(.33))); c+=d.z*.05*L; }
    if(snow>.01) c=mix(c,vec3(.95,.97,1.)*(.10+.88*dot(L,vec3(.33))),flakes(q)*.9);
  }
  // Raumlicht: folgt dem Tageslicht, abends und nachts mit warmer Lampe
  vec2 w=(uv-vec2(.5,.45))*vec2(1.25,1.); float near=exp(-dot(w,w)*3.2);
  float lum=dot(L,vec3(.3,.55,.15));
  vec3 inner = mix(vec3(lum), L, .34)*mix(.98,1.22,near)*mix(1.,.86,cloud);
  inner += (1.-smoothstep(.15,.75,lum))*vec3(.56,.44,.31)*(.80+.55*exp(-dot(uv-vec2(.86,.05),uv-vec2(.86,.05))*2.4))*lamp;
  c = room.rgb*inner + c*(1.-room.a);
  // feiner Dunst der einströmenden Luft
  if(air>.01){ vec2 a=uv-vec2(.5,.62); float an=atan(a.x,a.y), rr=length(a*vec2(1.3,1.)); float n=fbm(vec2(an*3.2,rr*5.-t*.55)); c=mix(c,vec3(.80,.89,1.)*max(lum,.25),air*smoothstep(.50,.80,n)*smoothstep(.10,.26,rr)*smoothstep(.75,.35,rr)*smoothstep(.55,.72,uv.y)*.18); }
  c += (h1(uv*vec2(961.,541.)+fract(t))-.5)*.012;
  o=vec4(c,1.);
}`;

  if (!gl) { // sehr alte Geräte: Standbild
    canvas.hidden = true;
    return { set(s) { document.getElementById("scene").style.background = `url(${DIR("b00")}) center/cover, url(${DIR(`${s.ground}_grey`)}) center/62% no-repeat #b9c7d8`; }, sunPosition };
  }
  const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s)); return s; };
  const prog = gl.createProgram();
  gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const U = new Proxy({}, { get: (c, n) => (n in c ? c[n] : (c[n] = gl.getUniformLocation(prog, n))) });
  ["landSun", "landGrey", "roomA", "roomB"].forEach((n, i) => gl.uniform1i(U[n], i));
  const textures = {};
  function tex(name) { // lädt ein Bild beim ersten Bedarf
    if (textures[name]) return textures[name];
    const e = textures[name] = { ready: false, t: gl.createTexture() }, img = new Image();
    img.onload = () => {
      gl.activeTexture(gl.TEXTURE7); gl.bindTexture(gl.TEXTURE_2D, e.t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      e.ready = true; if (still.matches) frame(performance.now(), true);
    };
    img.src = DIR(name); return e;
  }
  const bind = (unit, e) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, e.t); };
  const ease = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

  /* Fensterstellung 0…1 über die Zeit, je nach Empfehlung */
  function windowState(s) {
    if (still.matches) return { soon: 1, open: 1 }[action] ?? 0;
    if (action === "open") { const c = s % 16; return ease((c - 1) / 2.4) * (1 - ease((c - 13) / 2.4)); }
    if (action === "soon") { const c = s % 12; return ease((c - 1.5) / 1.8) * (1 - ease((c - 9) / 1.8)); }
    if (action === "close") { const c = s % 11; return 1 - ease((c - 1.6) / 2.2) + ease((c - 10.2) / .8); }
    return 0;
  }
  const names = () => action === "soon" ? ["b00", ...Array.from({ length: AJAR }, (_, i) => `r${pad(i + 1)}`)] : action === "open" || action === "close" ? Array.from({ length: OPEN + 1 }, (_, i) => `b${pad(i)}`) : ["b00"];

  function frame(ms, force) {
    if (!force) { requestAnimationFrame(frame); if (!visible || still.matches || ms - last < 32) return; }
    const dt = Math.min((ms - last) / 1000, .1); last = ms;
    if (!want) return;
    const land = [tex(`${want.ground}_sun`), tex(`${want.ground}_grey`)], list = names().map(tex);
    if (!list[0].ready || !land[0].ready || !land[1].ready) return;
    const k = cur && !force ? 1 - Math.exp(-dt * 1.4) : 1; // Wetter und Licht gehen weich ineinander über
    const target = { cloud: want.cloud, rain: want.rain, snow: want.snow, fog: want.fog, elev: want.sun.elevation, az: want.sun.azimuth };
    cur ??= { ...target }; for (const n in target) cur[n] += (target[n] - cur[n]) * k;
    const open = windowState((ms - started) / 1000), at = open * (list.length - 1), i = Math.min(Math.floor(at), Math.max(0, list.length - 2));
    const a = list[i], b = list[Math.min(i + 1, list.length - 1)];
    bind(0, land[0]); bind(1, land[1]); bind(2, a.ready ? a : list[0]); bind(3, b.ready ? b : list[0]);
    gl.viewport(0, 0, canvas.width, canvas.height);
    for (const n in target) gl.uniform1f(U[n], cur[n]);
    gl.uniform1f(U.mixer, at - i); gl.uniform1f(U.t, (ms / 1000) % 3600); gl.uniform1f(U.lamp, 1);
    gl.uniform1f(U.openess, action === "soon" ? open * .3 : open);
    gl.uniform1f(U.air, action === "open" || action === "soon" ? ease((open - .35) / .65) * (action === "soon" ? .5 : 1) : 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  new ResizeObserver(() => requestAnimationFrame(() => {
    const w = Math.min(Math.round(canvas.clientWidth * Math.min(devicePixelRatio || 1, 2)), 1100); if (!w) return;
    canvas.width = w; canvas.height = Math.round(w * 9 / 16); if (still.matches) frame(performance.now(), true);
  })).observe(canvas);
  new IntersectionObserver((e) => { visible = e[e.length - 1].isIntersecting; }).observe(canvas);
  requestAnimationFrame(frame);
  return {
    sunPosition,
    set(next) { if (next.action !== action) { action = next.action; started = performance.now(); } want = next; if (still.matches) frame(performance.now(), true); },
  };
})();

// A night sky whose brightest stars spell a name.
{
  const $ = id => document.getElementById(id);
  const canvas = $("sky"), g = canvas.getContext("2d", { alpha: false });
  const title = $("title"), start = $("start"), hint = $("hint"), again = $("again");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const LOVE = "I love you";

  // Each letter: stars in the order she touches them (x, y, note), the lines between
  // them, and a line that closes by itself. y runs down from 0 to 1.9.
  const A = shift => ({
    stars: [[0, 1.9, "G4"], [.24, 1.16, "B4"], [.5, 0, "G5"], [.78, 1.1, "D5"], [1.02, 1.86, "B4"]],
    lines: [[0, 1], [1, 2], [2, 3], [3, 4]], close: [1, 3, "E5"], shift,
  });
  const LETTERS = [
    { stars: [[0, 1.88, "D4"], [.07, .04, "B4"], [.52, 1.02, "G4"], [.96, 0, "D5"], [1.05, 1.9, "B4"]], lines: [[0, 1], [1, 2], [2, 3], [3, 4]], shift: .05 },
    A(-.07),
    { stars: [[0, 0, "D5"], [.5, .92, "A4"], [1, .05, "E5"], [.47, 1.9, "D4"]], lines: [[0, 1], [1, 2], [1, 3]], shift: .04 },
    A(-.03),
  ];
  const PLACE = [0, 1.44, 2.6, 3.74], WIDE = 4.76;      // where each letter starts, spaced by eye

  const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v;
  const ease = t => t < .5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2;
  const mix = (a, b, t) => a + (b - a) * t;
  let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const sheet = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };

  // ---------- star pictures ----------
  const TINTS = [[176, 204, 255], [226, 236, 255], [255, 240, 214], [255, 208, 150]];
  const glow = ([r, gr, b], core) => {
    const c = sheet(64, 64), x = c.getContext("2d"), f = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    f.addColorStop(0, "#fff"); f.addColorStop(core, `rgba(${r},${gr},${b},.95)`);
    f.addColorStop(core * 2.2, `rgba(${r},${gr},${b},.28)`); f.addColorStop(.55, `rgba(${r},${gr},${b},.06)`); f.addColorStop(1, `rgba(${r},${gr},${b},0)`);
    x.fillStyle = f; x.fillRect(0, 0, 64, 64); return c;
  };
  const DOTS = TINTS.map(t => glow(t, .16));
  const flare = (() => {                              // the named stars: soft halo and four fine rays
    const c = sheet(256, 256), x = c.getContext("2d"); x.translate(128, 128);
    let f = x.createRadialGradient(0, 0, 0, 0, 0, 128);
    f.addColorStop(0, "#fff"); f.addColorStop(.05, "#fffaf0"); f.addColorStop(.1, "rgba(255,232,180,.55)");
    f.addColorStop(.28, "rgba(255,214,140,.13)"); f.addColorStop(1, "rgba(255,200,120,0)");
    x.fillStyle = f; x.fillRect(-128, -128, 256, 256);
    x.globalCompositeOperation = "lighter";
    for (const [len, turn] of [[122, 0], [122, 1], [122, 2], [122, 3]]) {
      x.save(); x.rotate(turn * Math.PI / 2);
      f = x.createLinearGradient(0, 0, len, 0); f.addColorStop(0, "rgba(255,246,224,.9)"); f.addColorStop(1, "rgba(255,226,170,0)");
      x.fillStyle = f; x.beginPath(); x.moveTo(0, -3); x.quadraticCurveTo(len * .3, 0, len, 0); x.quadraticCurveTo(len * .3, 0, 0, 3); x.fill(); x.restore();
    }
    return c;
  })();

  // ---------- the scene, rebuilt when the screen changes size ----------
  let W, H, D, unit, nameY, horizon, stars, letters, galaxy, land, flowers, mirror, love;
  const GX = 1.7, GY = 1.35;                          // the galaxy picture is bigger than the screen

  const noise = (() => {
    const T = new Float32Array(65536); for (let i = 0; i < T.length; i++) T[i] = rnd();
    const at = (x, y) => T[((y & 255) << 8) | (x & 255)];
    return (x, y) => {
      const i = Math.floor(x), j = Math.floor(y); let u = x - i, v = y - j; u *= u * (3 - 2 * u); v *= v * (3 - 2 * v);
      return mix(mix(at(i, j), at(i + 1, j), u), mix(at(i, j + 1), at(i + 1, j + 1), u), v);
    };
  })();
  const cloud = (x, y, n) => { let s = 0, a = .5; for (let k = 0; k < n; k++) { s += a * noise(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= .5; } return s; };
  // distance from the middle of the Milky Way, which leans across the sky
  const band = (x, y) => { const a = -.95, u = x * Math.cos(a) - y * Math.sin(a), v = x * Math.sin(a) + y * Math.cos(a); return [u, v + .07 * Math.sin(u * 3)]; };

  function paintGalaxy() {
    const k = 460 / Math.max(W * GX, H * GY), w = Math.round(W * GX * k), h = Math.round(H * GY * k);
    const c = sheet(w, h), x = c.getContext("2d"), im = x.createImageData(w, h), p = im.data, s = 1 / Math.max(w, h);
    for (let j = 0, i = 0; j < h; j++) for (let q = 0; q < w; q++, i += 4) {
      const X = (q - w / 2) * s, Y = (j - h * .42) * s, [u, v] = band(X, Y);
      const wide = Math.exp(-(v * v) / .022), thin = Math.exp(-(v * v) / .0045);
      const n = cloud(X * 7 + 40, Y * 7 + 40, 5), dust = clamp((cloud(X * 11 + 90, Y * 11 + 12, 5) - .44) * 5) * Math.exp(-((v - .012) ** 2) / .004);
      const haze = wide * clamp(n * 1.9 - .45) * .75, heart = thin * clamp(n * 2 - .5) * Math.exp(-(u * u) / .12), dim = 1 - dust * .72;
      const d = (Math.random() - .5) * 2.4;           // breaks up banding
      p[i] = (haze * 62 + heart * 92) * dim + d; p[i + 1] = (haze * 82 + heart * 74) * dim + d; p[i + 2] = (haze * 122 + heart * 62) * dim + d; p[i + 3] = 255;
    }
    x.putImageData(im, 0, 0); return c;
  }

  function paintLand() {                              // far hills and a line of firs on the shore
    const h = H * .16, m = W * .1, c = sheet((W + 2 * m) * D, h * D), x = c.getContext("2d"); x.scale(D, D);
    const ridge = (base, tall, rough, top, low) => {
      const f = x.createLinearGradient(0, h - tall * 1.2, 0, h); f.addColorStop(0, top); f.addColorStop(1, low);
      x.fillStyle = f; x.beginPath(); x.moveTo(0, h);
      for (let i = 0; i <= W + 2 * m; i += 2) x.lineTo(i, h - base - tall * cloud(i / unit * rough + base, 3 + rough, 4));
      x.lineTo(W + 2 * m, h); x.fill();
    };
    ridge(h * .16, h * .8, .42, "#16304a", "#24405a");
    ridge(h * .04, h * .55, .8, "#0c1f35", "#13293f");
    x.fillStyle = "#050d1b"; x.beginPath(); x.moveTo(0, h);
    for (let i = -4; i < W + 2 * m;) {
      const side = Math.abs(i / (W + 2 * m) - .5) * 2, t = h * (.05 + .3 * side ** 1.6) * (.65 + .7 * rnd()), w = t * .34 + 1.5;
      x.lineTo(i, h - 2); x.lineTo(i + w * .5, h - 2 - t); x.lineTo(i + w, h - 2); i += w * (.72 + rnd() * .3);
    }
    x.lineTo(W + 2 * m, h); x.fill(); return { c, h, m };
  }

  function paintFlower(size, tall, face, lit) {       // one sunflower; the lit copy fades in at the end
    const w = size * 3.4, h = tall + size * 1.7, c = sheet(w * D, h * D), x = c.getContext("2d"); x.scale(D, D); x.translate(w / 2, h);
    const col = lit ? { stem: "#35522a", leaf: "#2c4a28", edge: "#6f8f45", back: "#c97a12", petal: "#f0ad24", tip: "#ffdb6b", eye: "#3a1c0c", ring: "#7c4313" }
                    : { stem: "#0d1f22", leaf: "#0a1a20", edge: "#1a3436", back: "#231b18", petal: "#3a2c1d", tip: "#58452b", eye: "#070a10", ring: "#1a1412" };
    const hx = face * size * .45, hy = -tall;
    x.strokeStyle = col.stem; x.lineWidth = size * .13; x.lineCap = "round"; x.beginPath(); x.moveTo(0, 4); x.quadraticCurveTo(-face * size * .3, hy * .5, hx, hy); x.stroke();
    for (const [at, dir] of [[.3, 1], [.5, -1], [.68, 1]]) {
      x.save(); x.translate(-face * size * .12, hy * at); x.scale(dir, 1); x.rotate(-.35);
      const l = size * 1.15; x.fillStyle = col.leaf; x.beginPath(); x.moveTo(0, 0); x.bezierCurveTo(l * .25, -l * .5, l * .8, -l * .35, l, .08 * l); x.bezierCurveTo(l * .6, l * .2, l * .25, l * .18, 0, 0); x.fill();
      x.strokeStyle = col.edge; x.lineWidth = .9; x.beginPath(); x.moveTo(0, 0); x.quadraticCurveTo(l * .5, -l * .12, l, .08 * l); x.stroke(); x.restore();
    }
    x.translate(hx, hy); x.rotate(face * .3); x.scale(1, .86);
    for (const [n, r, off, c1] of [[17, 1.02, .2, col.back], [15, .92, 0, col.petal]]) for (let i = 0; i < n; i++) {
      x.save(); x.rotate((i + off) / n * Math.PI * 2 + Math.sin(i * 7) * .06);
      const l = size * r * (.94 + .1 * Math.sin(i * 5)), f = x.createLinearGradient(size * .3, 0, l, 0); f.addColorStop(0, c1); f.addColorStop(1, c1 === col.back ? c1 : col.tip);
      x.fillStyle = f; x.beginPath(); x.moveTo(size * .25, 0); x.quadraticCurveTo(l * .62, -size * .24, l, 0); x.quadraticCurveTo(l * .62, size * .24, size * .25, 0); x.fill(); x.restore();
    }
    x.fillStyle = col.ring; x.beginPath(); x.arc(0, 0, size * .44, 0, 7); x.fill();
    x.fillStyle = col.eye; x.beginPath(); x.arc(0, 0, size * .3, 0, 7); x.fill();
    x.fillStyle = lit ? "#b26a1e" : "#2a2018";
    for (let i = 0; i < 90; i++) { const r = size * .42 * Math.sqrt(i / 90), a = i * 2.39996; x.beginPath(); x.arc(r * Math.cos(a), r * Math.sin(a), size * .016 + .2, 0, 7); x.fill(); }
    return c;
  }

  function paintLove() {
    const s = Math.min(unit * 1.02, H * (W > H ? .08 : .1)), w = s * 5, h = s * 1.9, c = sheet(w * D, h * D), x = c.getContext("2d"); x.scale(D, D);
    x.font = `${s}px "Great Vibes", cursive`; x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = "#ffe6ac";
    x.shadowColor = "rgba(255,196,96,.55)"; x.shadowBlur = 16 * D; x.fillText(LOVE, w / 2, h / 2);
    x.shadowBlur = 0; x.fillStyle = "#fff4d8"; x.fillText(LOVE, w / 2, h / 2);
    return { c, w, h, wide: x.measureText(LOVE).width, tmp: sheet(w * D, h * D) };
  }

  function build() {
    W = innerWidth; H = innerHeight; D = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * D); canvas.height = Math.round(H * D);
    seed = 11;
    unit = Math.min(W * .87 / WIDE, H * (W > H ? .25 : .3) / 1.9); nameY = H * (W > H ? .27 : .335); horizon = H * .7;
    const left = (W - WIDE * unit) / 2, top = nameY - .95 * unit;
    letters = LETTERS.map((l, i) => {
      const s = l.stars.map(([x, y, note]) => ({ x: left + (PLACE[i] + x) * unit, y: top + (y + l.shift) * unit, note, at: null }));
      return { ...l, stars: s, cx: left + (PLACE[i] + .51) * unit, cy: top + (.95 + l.shift) * unit, n: 0, closed: null };
    });
    galaxy = paintGalaxy(); land = paintLand(); love = paintLove();
    const count = Math.round(clamp(W * H / 260, 900, 2600)), big = Math.max(W, H);
    stars = [];
    while (stars.length < count) {
      const x = (rnd() - .5) * GX, y = (rnd() - .5) * GY, [, v] = band(x * W / big, y * H / big);
      if (rnd() > .34 + .66 * Math.exp(-(v * v) / .015)) continue;
      const m = rnd() ** 9;
      // keep strong stars out of the name's way
      const inName = Math.abs(x * W) < WIDE * unit * .54 && Math.abs(y * H + H / 2 - nameY) < unit * 1.15;
      const r = .55 + (inName ? Math.min(m, .12) : m) * 2.6;
      stars.push({ x: x * W, y: y * H, r, a: .3 + .5 * rnd() + m * .3, dot: DOTS[Math.floor(rnd() ** .8 * 4)], tw: .6 + rnd() * 2.4, ph: rnd() * 7, deep: .35 + .3 * rnd() });
    }
    flowers = [];
    const f = Math.min(W * .085, H * .05), many = Math.max(3, Math.round(W / 230) + 2);
    for (const side of [-1, 1]) for (let i = many - 1; i >= 0; i--) {
      const size = f * (.74 + .5 * rnd()) * (1 - i * .05), tall = H * (.2 - .042 * i + .025 * rnd()) , x = W / 2 + side * (W * .5 - f * .55 - i * f * 1.35 - rnd() * f * .3);
      flowers.push({ x, size, tall, w: size * 3.4, h: tall + size * 1.7, ph: rnd() * 6, dark: paintFlower(size, tall, -side, false), lit: paintFlower(size, tall, -side, true) });
    }
    mirror = sheet(W * D / 2, H * .7 * D / 2);
  }

  // ---------- camera ----------
  let cam, from, to, moveAt, moveFor;
  const home = () => ({ x: W / 2, y: H / 2, z: 1 });
  const zoomTo = l => ({ x: l.cx, y: l.cy, z: calm ? 1.3 : Math.min(W * .6 / unit, H * .5 / (1.9 * unit)) });
  const fly = (target, secs) => { from = { ...cam }; to = target; moveAt = now; moveFor = secs; };
  const camera = () => {
    if (!to) return;
    const t = clamp((now - moveAt) / moveFor), e = ease(t);
    let z = Math.exp(mix(Math.log(from.z), Math.log(to.z), e)), k = e;
    if (Math.abs(from.z - to.z) > .01) k = (1 / z - 1 / from.z) / (1 / to.z - 1 / from.z);
    else z *= 1 - .16 * Math.sin(Math.PI * e);        // lift a little while crossing to the next letter
    cam = { x: mix(from.x, to.x, k), y: mix(from.y, to.y, k), z };
    if (t === 1) to = null;
  };
  const sx = x => (x - cam.x) * cam.z + W / 2, sy = y => (y - cam.y) * cam.z + H / 2;

  // ---------- story ----------
  let now = 0, phase = "intro", which = 0, music = null, waitSince = 0, doneAt = null, endAt = null, finger = null, meteors = [], touched = false, wished = false, nextMeteor = 5;
  const say = text => { if (text) hint.textContent = text; hint.classList.toggle("on", !!text); };

  function sound() {
    if (music) { if (music.ctx.state !== "running") music.ctx.resume(); return; }
    try {
      if (navigator.audioSession) navigator.audioSession.type = "playback";   // iPhone: play even on silent
      const ctx = new (window.AudioContext || window.webkitAudioContext)(); ctx.resume();
      music = new Music(ctx);
    } catch { music = null; }
  }
  function reset() {
    letters.forEach(l => { l.n = 0; l.closed = null; l.stars.forEach(s => s.at = null); });
    which = 0; doneAt = endAt = null; meteors = []; touched = wished = false; say(""); hint.classList.remove("high");
  }
  function open() {
    reset(); sound(); if (music) { music.song = null; music.bar = 0; music.next = music.ctx.currentTime + .05; }
    title.classList.add("off"); start.classList.add("off"); again.classList.add("off"); window.gift?.end(false);
    phase = "trace"; fly(zoomTo(letters[0]), 3.6); waitSince = now + 3.6;
  }
  const ready = () => phase === "trace" && !doneAt && (!to || now - moveAt > moveFor * .8);
  function light() {
    const l = letters[which], s = l.stars[l.n];
    s.at = now; l.n++; waitSince = now;
    music?.bell(s.note, undefined, 1, (s.x / W - .5)); navigator.vibrate?.(8);
    if (l.n === l.stars.length) { doneAt = now; say(""); }
  }
  function finale() {
    phase = "end"; endAt = now; doneAt = null; finger = null; fly(home(), calm ? 2.5 : 5.2); music?.begin();
    nextMeteor = now + 7;
  }
  function shoot(x, y, loud) {
    const a = 2.55 + Math.random() * .25, v = Math.max(W, H) * (.55 + .2 * Math.random());
    meteors.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, at: now, life: .95 });
    if (loud) music?.whoosh();
  }

  function story() {
    if (phase === "trace") {
      const l = letters[which];
      if (doneAt) {
        if (l.close && !l.closed && now - doneAt > .45) { l.closed = now; music?.bell(l.close[2], undefined, .8); }
        if (now - doneAt > (l.close ? 1.7 : 1.3)) {
          if (which === 3) finale();
          else { which++; doneAt = null; fly(zoomTo(letters[which]), 1.9); waitSince = now + 1.9; }
        }
      } else if (ready()) {
        if (which === 0 && !touched) say("Touch the brightest star");
        // if she only watches, the stars join up on their own
        if (now - waitSince > (touched ? 6 : l.n || which ? 1.1 : 7)) light();
      }
    }
    if (phase === "end") {
      if (now - endAt > 14 && !wished) hint.classList.add("high"), say("Touch the sky and make a wish");
      if (now - endAt > 24) again.classList.remove("off"), say(""), window.gift?.end();
    }
    if (phase !== "trace" && now > nextMeteor && !calm) { shoot(W * (.45 + .6 * Math.random()), H * (.02 + .14 * Math.random())); nextMeteor = now + 6 + Math.random() * 7; }
    meteors = meteors.filter(m => now - m.at < m.life + .5);
  }

  // ---------- drawing ----------
  const dot = (img, x, y, r, a) => { g.globalAlpha = a; g.drawImage(img, x - r, y - r, r * 2, r * 2); };

  function drawSky() {
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
    const hy = Math.max(sy(horizon), H * .3), f = g.createLinearGradient(0, Math.min(sy(-H * .1), 0), 0, hy);
    f.addColorStop(0, "#030817"); f.addColorStop(.45, "#071630"); f.addColorStop(.74, "#0f2c4c"); f.addColorStop(.9, "#2a5068"); f.addColorStop(1, "#6d7a74");
    g.fillStyle = f; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = "lighter";
    const layer = d => { const s = cam.z ** d; return [s, W / 2 - (cam.x - W / 2) * .55 * s, H / 2 - (cam.y - H / 2) * .55 * s]; };
    let [s, ox, oy] = layer(.35);
    g.drawImage(galaxy, ox - W * GX / 2 * s, oy - H * GY / 2 * s, W * GX * s, H * GY * s);
    for (const p of stars) {
      s = cam.z ** p.deep; const x = W / 2 + (p.x - (cam.x - W / 2) * .55) * s, y = H / 2 + (p.y - (cam.y - H / 2) * .55) * s;
      if (x < -9 || x > W + 9 || y < -9 || y > hy) continue;
      const low = clamp((hy - y) / (H * .16));        // stars sink into the haze
      dot(p.dot, x, y, p.r * 2.7 * s ** .5, p.a * (.75 + .25 * Math.sin(now * p.tw + p.ph)) * low);
    }
  }

  function drawMeteors() {
    for (const m of meteors) {
      const t = now - m.at, k = clamp(t / m.life), hx = m.x + m.vx * k, hy = m.y + m.vy * k, a = Math.min(1, t * 9) * (1 - k) ** .7;
      const tail = .3 * Math.min(1, t * 4), tx = hx - m.vx * tail, ty = hy - m.vy * tail, f = g.createLinearGradient(hx, hy, tx, ty);
      f.addColorStop(0, `rgba(255,250,236,${a})`); f.addColorStop(.3, `rgba(190,214,255,${a * .45})`); f.addColorStop(1, "rgba(150,190,255,0)");
      g.globalAlpha = 1; g.fillStyle = f; const n = Math.hypot(m.vx, m.vy), px = -m.vy / n * 1.5, py = m.vx / n * 1.5;
      g.beginPath(); g.moveTo(hx + px, hy + py); g.lineTo(tx, ty); g.lineTo(hx - px, hy - py); g.fill();
      dot(DOTS[1], hx, hy, 9, a);
    }
  }

  function drawName() {
    const big = cam.z ** .45, shine = phase === "end" ? clamp((now - endAt - 3) / 2.5) : 0;
    g.lineCap = "round";
    const line = (a, b, t, age) => {
      if (t <= 0) return;
      const x1 = sx(a.x), y1 = sy(a.y), x2 = mix(x1, sx(b.x), t), y2 = mix(y1, sy(b.y), t), fresh = Math.exp(-age * 1.6), pulse = shine * (.12 * Math.sin(now * 1.3 - a.x / W * 5) + .12);
      for (const [w, al] of [[9, .05], [4, .13], [1.3, .62]]) {
        g.globalAlpha = clamp(al * (1 + fresh * .9 + shine * .35 + pulse)); g.strokeStyle = "#ffe2a0"; g.lineWidth = w * big ** .8;
        g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
      }
      if (shine) for (let k = 0; k < 2; k++) {          // light running along the lines
        const q = (now * .22 + k * .5 + a.y * .013) % 1; dot(DOTS[2], mix(x1, x2, q), mix(y1, y2, q), 4.5, .75 * shine * Math.sin(q * Math.PI));
      }
    };
    letters.forEach((l, i) => {
      l.lines.forEach(([a, b]) => { const s = l.stars[b]; if (s.at !== null) line(l.stars[a], s, ease(clamp((now - s.at) / .4)), now - s.at); });
      if (l.closed) line(l.stars[l.close[0]], l.stars[l.close[1]], ease(clamp((now - l.closed) / .6)), now - l.closed);
      l.stars.forEach((s, k) => {
        const x = sx(s.x), y = sy(s.y); if (x < -90 || x > W + 90 || y < -90 || y > H + 90) return;
        const tw = Math.sin(now * 2 + s.x), isNext = i === which && k === l.n && ready();
        if (s.at !== null) {
          const age = now - s.at, burst = Math.exp(-age * 3);
          dot(flare, x, y, (21 + 3 * tw * .6 + burst * 34) * big, 1);
          if (age < .9) { g.globalAlpha = (1 - age / .9) ** 2 * .7; g.strokeStyle = "#ffe9b8"; g.lineWidth = 1.2; g.beginPath(); g.arc(x, y, 12 + ease(age / .9) * 60, 0, 7); g.stroke(); }
        } else if (isNext) {
          const wait = Math.max(0, now - waitSince), b = .5 + .5 * Math.sin(wait * 4 - 1.5);
          dot(flare, x, y, (24 + 13 * b) * big, .85);
          const q = (wait * .7) % 1; g.globalAlpha = (1 - q) * .55; g.strokeStyle = "#ffe9b8"; g.lineWidth = 1.4; g.beginPath(); g.arc(x, y, 10 + q * 34, 0, 7); g.stroke();
        } else dot(DOTS[1], x, y, 5.5 * big, .62 + .1 * tw);
      });
    });
    const l = letters[which];
    if (finger && ready() && l.n) {                   // a thread from the last star to her finger
      const a = l.stars[(l.lines[l.n - 1] || [0])[0]], x = sx(a.x), y = sy(a.y), f = g.createLinearGradient(x, y, finger.x, finger.y);
      f.addColorStop(0, "rgba(255,226,160,.6)"); f.addColorStop(1, "rgba(255,226,160,.08)");
      g.globalAlpha = 1; g.strokeStyle = f; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y); g.lineTo(finger.x, finger.y); g.stroke();
    }
  }

  function drawLove() {
    const t = phase === "end" ? clamp((now - endAt - 6.4) / 3) : 0; if (!t) return;
    const { c, w, h, wide, tmp } = love, x = tmp.getContext("2d"), edge = mix(w / 2 - wide / 2 - 30, w / 2 + wide / 2 + 40, t);
    let img = c;
    if (t < 1) {                                      // written from left to right
      x.globalCompositeOperation = "copy"; x.setTransform(1, 0, 0, 1, 0, 0); x.drawImage(c, 0, 0);
      x.globalCompositeOperation = "destination-in"; x.setTransform(D, 0, 0, D, 0, 0);
      const f = x.createLinearGradient(edge - 34, 0, edge, 0); f.addColorStop(0, "#000"); f.addColorStop(1, "transparent"); x.fillStyle = f; x.fillRect(0, 0, w, h); img = tmp;
    }
    const X = W / 2 - w / 2, Y = Math.min(nameY + unit * 1.12 + 6, horizon - h - H * .035);
    g.globalAlpha = 1; g.drawImage(img, X, Y, w, h);
    if (t < 1) { const py = Y + h / 2 + Math.sin(t * 34) * h * .12; dot(flare, X + edge - 18, py, 20, Math.sin(t * Math.PI) ** .4); }
  }

  function drawLake() {
    const hy = sy(horizon); if (hy > H + H * .2) return;
    const z = cam.z; g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
    g.drawImage(land.c, sx(-land.m), hy - (land.h - 2) * z, (W + 2 * land.m) * z, land.h * z);
    if (hy >= H) return;
    const deep = H * .3 * z, squash = .5, tall = deep / squash, topY = hy - tall, m = mirror.getContext("2d");
    m.globalCompositeOperation = "copy"; m.drawImage(canvas, 0, Math.max(0, topY) * D, W * D, (hy - Math.max(0, topY)) * D, 0, mirror.height * clamp(-topY / tall), mirror.width, mirror.height * (1 - clamp(-topY / tall)));
    g.fillStyle = "#071426"; g.fillRect(0, hy, W, H - hy);
    for (let y = Math.round(hy * D) / D, step; y < H; y += step) {
      const d = (y - hy) / deep; if (d >= 1) break; step = Math.round((1.5 + d) * D) / D;
      const amp = (.6 + 7 * d) * (calm ? .4 : 1), dx = Math.sin(d * 95 / (1 + d) + now * 1.5) * amp * .5 + Math.sin(d * 41 - now * .9) * amp * .45;
      const src = mirror.height * (1 - d) - 2;
      g.globalAlpha = .86 - .3 * d; g.drawImage(mirror, 0, Math.max(0, src), mirror.width, 1.6, dx - 9, y, W + 18, step);
    }
    g.globalAlpha = 1; const f = g.createLinearGradient(0, hy, 0, H); f.addColorStop(0, "rgba(150,190,200,.16)"); f.addColorStop(.05, "rgba(20,50,80,.06)"); f.addColorStop(1, "rgba(2,7,18,.62)"); g.fillStyle = f; g.fillRect(0, hy, W, H - hy);
  }

  function drawFlowers() {
    const base = sy(H + 6), z = cam.z; if (base - H * .3 * z > H) return;
    const lit = phase === "end" ? ease(clamp((now - endAt - 4.5) / 4)) : 0;
    g.globalCompositeOperation = "source-over";
    for (const f of flowers) {
      g.save(); g.translate(sx(f.x), base); g.scale(z, z); g.rotate(calm ? 0 : Math.sin(now * .7 + f.ph) * .022);
      g.globalAlpha = 1; g.drawImage(f.dark, -f.w / 2, -f.h, f.w, f.h);
      if (lit) { g.globalAlpha = lit * .8; g.drawImage(f.lit, -f.w / 2, -f.h, f.w, f.h); }
      g.restore();
    }
  }

  function frame() {
    g.setTransform(D, 0, 0, D, 0, 0);
    camera(); story(); drawSky(); drawMeteors(); drawName(); drawLove(); drawLake(); drawFlowers();
    music?.tick();
  }

  // ---------- hands ----------
  const near = (e, r) => { const l = letters[which], s = l.stars[l.n]; return s && Math.hypot(sx(s.x) - e.clientX, sy(s.y) - e.clientY) < r; };
  canvas.addEventListener("pointerdown", e => {
    if (music) sound();
    if (phase === "end" && now - endAt > 6) { wished = true; say(""); if (sy(horizon) > e.clientY) shoot(e.clientX, e.clientY, true); return; }
    if (!ready()) return;
    finger = { x: e.clientX, y: e.clientY }; touched = true; say(""); light();   // any touch counts, so she can't get stuck
  });
  canvas.addEventListener("pointermove", e => {
    if (!finger) return; finger = { x: e.clientX, y: e.clientY };
    if (ready() && near(e, 34)) light();
  });
  for (const n of ["pointerup", "pointercancel"]) addEventListener(n, () => finger = null);
  start.addEventListener("click", open);
  again.addEventListener("click", open);
  document.addEventListener("visibilitychange", () => { if (music) document.hidden ? music.ctx.suspend() : music.ctx.resume(); });

  let resizing;
  addEventListener("resize", () => { clearTimeout(resizing); resizing = setTimeout(() => {
    if (innerWidth === W && innerHeight === H) return;
    const old = letters; build();
    letters.forEach((l, i) => { l.n = old[i].n; l.closed = old[i].closed; l.stars.forEach((s, k) => s.at = old[i].stars[k].at); });
    to = null; cam = phase === "trace" ? zoomTo(letters[which]) : home();
  }, 120); });

  build(); cam = home();
  document.fonts?.load('40px "Great Vibes"', LOVE).then(() => { love = paintLove(); }).catch(() => {});
  let last = performance.now();
  const loop = t => { now += clamp((t - last) / 1000, 0, .1); last = t; frame(); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}

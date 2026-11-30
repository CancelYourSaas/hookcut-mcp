// Scene helpers of the dev-news format. scenes.js imports them.
// Everything is drawn with s.draw on the canvas, in frame pixels, so the look
// is the same on every size. Colors match dev-news-look.json.

const C = {
  ground: '#f3f3f9',
  ink: '#0e1220',
  blue: '#1b6fe7',
  red: '#e03131',
  green: '#33a551',
  amber: '#f2a516',
  muted: '#6b7280',
  slate: '#5b667c',
  pale: '#e8f0ff',
  line: '#e6e9f1',
};
export const colors = C;

const SANS = 'Inter, system-ui, sans-serif';
const MONO = '"JetBrains Mono", ui-monospace, monospace';
const font = (weight, size, family = SANS) => `${weight} ${size}px ${family}`;

const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const outCubic = (p) => 1 - (1 - p) ** 3;
const outBack = (p) => 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2;
const unit = (s) => s.W / 1080;

// The part of the frame for pictures: from the top of the content area down to
// just above the first caption line. `at(f)` is the y that is f (0 to 1) of the
// way down it. Pass it as `y` to place a helper.
export function area(s) {
  const u = unit(s);
  const top = s.safe.y;
  const bottom = s.H * 0.76 - 92 * u;
  return { top, bottom, h: bottom - top, cx: s.cx, w: s.safe.w, at: (f) => top + (bottom - top) * f };
}

// Seconds of a cue. A negative number means "already on screen" (-Infinity).
const when = (s, v) => (typeof v === 'number' && v < 0 ? -Infinity : s.time(v ?? 0));

function rrect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

// Canvas shadows are in device pixels, so they follow the current scale.
function soft(ctx, blur = 48, dy = 18, a = 0.15) {
  const m = ctx.getTransform();
  const k = Math.hypot(m.a, m.b);
  ctx.shadowColor = `rgba(22,34,84,${a})`;
  ctx.shadowBlur = blur * k;
  ctx.shadowOffsetY = dy * k;
}
function noShadow(ctx) {
  ctx.shadowColor = 'transparent';
  ctx.shadowBlur = 0;
  ctx.shadowOffsetY = 0;
}

function measure(s, text, f, ls = 0) {
  const c = s.ctx;
  c.save();
  c.font = f;
  c.letterSpacing = `${ls}px`;
  const w = c.measureText(text).width;
  c.restore();
  return w;
}

// Draws `fn` with an entrance at `at` and an exit at `out`, around (cx, cy).
// enter: pop | rise | fade | slam | none. sfx: the sound at `at`, or false.
function layer(s, o, cx, cy, fn) {
  const t0 = when(s, o.at);
  const t1 = o.out === undefined ? Infinity : s.time(o.out);
  const enter = o.enter ?? 'pop';
  const dur = (o.dur ?? (enter === 'slam' ? 0.22 : 0.34)) / s.pace;
  if (o.sfx && t0 >= 0) s.sfx(o.sfx, t0, { gain: o.gain ?? 0.5 });
  s.draw({ at: o.at ?? 0, out: Number.isFinite(t1) ? t1 + 0.3 : undefined, exit: 'none', enter: 'none', sfx: false }, (ctx) => {
    const p = clamp((s.t - t0) / dur);
    const q = clamp((s.t - t1) / 0.25);
    let k = 1;
    let dy = 0;
    let a = 1;
    if (enter === 'pop') { k = 0.84 + 0.16 * outBack(p); a = clamp(p * 3); }
    else if (enter === 'rise') { dy = (1 - outCubic(p)) * 46; a = outCubic(p); }
    else if (enter === 'fade') a = outCubic(p);
    else if (enter === 'slam') { k = 1 + 0.9 * (1 - outCubic(p)); a = clamp(p * 4); }
    a *= 1 - q;
    k *= 1 - 0.04 * q;
    ctx.save();
    ctx.globalAlpha = a;
    ctx.translate(cx, cy + dy);
    ctx.scale(k, k);
    ctx.translate(-cx, -cy);
    fn(ctx, { p, t: s.t - t0, base: a });
    ctx.restore();
  });
}

const box = (x, y, w, h) => ({ x, y, w, h, left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 });

// ---------- backdrop ----------

// Near-white ground with a faint dot grid and large, very blurred pastel blobs
// that drift slowly. Call it first in every scene. `camera` is the s.camera
// key list for the scene (none by default: the picture stays still).
const BLOBS = [
  { c: '169,200,245', x: 0.06, y: 0.16, r: 0.66, ax: 0.1, ay: 0.05, w: 0.37, ph: 0.0, a: 0.95 },
  { c: '184,230,192', x: 1.0, y: 0.5, r: 0.58, ax: 0.08, ay: 0.07, w: 0.31, ph: 1.9, a: 0.9 },
  { c: '251,232,166', x: 0.27, y: 0.9, r: 0.56, ax: 0.12, ay: 0.04, w: 0.43, ph: 3.6, a: 0.95 },
  { c: '169,200,245', x: 0.95, y: 0.93, r: 0.42, ax: 0.07, ay: 0.05, w: 0.29, ph: 5.1, a: 0.55 },
];

export function backdrop(s, { camera = [] } = {}) {
  s.camera(camera);
  s.draw({ at: -1, enter: 'none', sfx: false }, (ctx) => {
    const { W, H, T } = s;
    ctx.fillStyle = C.ground;
    ctx.fillRect(0, 0, W, H);
    for (const b of BLOBS) {
      const x = (b.x + b.ax * Math.sin(T * b.w + b.ph)) * W;
      const y = (b.y + b.ay * Math.cos(T * b.w * 0.8 + b.ph)) * H;
      const r = b.r * W;
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, `rgba(${b.c},${b.a})`);
      g.addColorStop(0.3, `rgba(${b.c},${b.a * 0.72})`);
      g.addColorStop(0.6, `rgba(${b.c},${b.a * 0.3})`);
      g.addColorStop(0.85, `rgba(${b.c},${b.a * 0.07})`);
      g.addColorStop(1, `rgba(${b.c},0)`);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);
    }
    const step = W / 30;
    ctx.fillStyle = 'rgba(110,122,160,0.28)';
    ctx.beginPath();
    for (let y = step / 2; y < H; y += step) {
      for (let x = step / 2; x < W; x += step) {
        ctx.moveTo(x + 1.6, y);
        ctx.arc(x, y, 1.6, 0, Math.PI * 2);
      }
    }
    ctx.fill();
  });
}

// A quick push-in and back on a cue, for a hit: pass it as
// backdrop(s, { camera: punch(s, '#num') }). Join several with [...a, ...b],
// at least 1.5 s apart. It also counts as a change for explainroo's check.
export function punch(s, at, { zoom = 1.06 } = {}) {
  const t = s.time(at);
  return [
    { at: t, x: s.cx, y: s.cy, zoom, dur: 0.16 },
    { at: t + 0.7, x: s.cx, y: s.cy, zoom: 1, dur: 0.4 },
  ];
}

// ---------- captions ----------

const SENTENCE_END = /[.!?;:…]["'’”)\]]*$/;
const COMMA = /[,–—]["'’”)\]]*$/;
const norm = (t) => t.toLowerCase().replace(/[^\p{L}\p{N}']/gu, '');

// Groups the spoken words into chunks of up to 4 words, never across a
// sentence end or a pause. Each word is marked 'blue' (a *starred* word),
// 'red' (in `red`), 'num' (a number or money) or null.
function chunks(words, red) {
  const redSet = new Set(red.flatMap((r) => r.toLowerCase().split(/\s+/)).map(norm));
  const marked = words.map((w) => ({
    text: w.text.replace(/[,.;:]+(["'’”)\]]*)$/, '$1').toUpperCase(),
    start: w.start,
    end: w.end,
    kind: redSet.has(norm(w.text)) ? 'red' : w.key ? 'blue' : /\p{Nd}|^[$€£¥₹]/u.test(w.text) ? 'num' : null,
    raw: w.text,
  })).filter((w) => w.text);
  const runs = [];
  let run = [];
  marked.forEach((w, i) => {
    run.push(w);
    const next = marked[i + 1];
    if (!next || SENTENCE_END.test(w.raw) || next.start - w.end > 0.35) { runs.push(run); run = []; }
  });
  const out = [];
  for (const list of runs) {
    const groups = [];
    let cur = [];
    let chars = 0;
    for (const w of list) {
      const prev = cur.at(-1);
      // A keyword phrase stays in one chunk, so its box is never cut in two.
      const glued = prev && (w.kind === 'blue' || w.kind === 'red') && prev.kind === w.kind;
      if (cur.length && !glued && (cur.length >= 4 || chars + 1 + w.text.length > 24)) { groups.push(cur); cur = []; chars = 0; }
      cur.push(w);
      chars += (cur.length > 1 ? 1 : 0) + w.text.length;
      if (cur.length >= 2 && COMMA.test(w.raw)) { groups.push(cur); cur = []; chars = 0; }
    }
    if (cur.length) groups.push(cur);
    const last = groups.length - 1;
    if (last > 0 && groups[last].length === 1) {
      const prev = groups[last - 1];
      const [x, y] = [prev.at(-1), prev.at(-2)];
      // Moving a word over must not cut a keyword box in two.
      const cuts = y && (x.kind === 'blue' || x.kind === 'red') && x.kind === y.kind;
      if (prev.length >= 3 && !cuts) groups[last].unshift(prev.pop());
      else if (prev.length < 3) prev.push(...groups.pop());
    }
    for (const g of groups) out.push({ words: g, start: g[0].start, end: g.at(-1).end });
  }
  out.forEach((c, i) => {
    const next = out[i + 1];
    c.until = next && next.start - c.end < 0.6 ? next.start : c.end + 0.45;
    if (next) c.until = Math.min(c.until, next.start);
  });
  return out;
}

// The captions of a scene: big uppercase words, 2 to 4 at a time, centred
// below the pictures. A *starred* word gets a solid blue box with white text,
// numbers are blue, and the words in `red` (like ['crashes']) get a red box.
// Call it once in every scene, after the pictures. explainroo's own captions
// can't draw boxes, so video.json has "captions": false and this draws them.
export function captions(s, { red = [], size = 72 } = {}) {
  const list = chunks(s.words, red);
  const u = unit(s);
  const sz = size * u;
  const y0 = s.H * 0.76;
  const maxW = s.safe.w * 0.96;
  s.draw({ at: 0, enter: 'none', sfx: false }, (ctx) => {
    const ch = list.find((c) => s.t >= c.start - 0.05 && s.t < c.until);
    if (!ch) return;
    ctx.save();
    ctx.font = font(900, sz);
    ctx.letterSpacing = `${sz * 0.005}px`;
    const space = sz * 0.3;
    const padX = sz * 0.25;
    const widths = ch.words.map((w) => ctx.measureText(w.text).width);
    const span = (a, b) => widths.slice(a, b).reduce((t, v) => t + v, 0) + space * (b - a - 1);
    // One line when it fits, else the best split in two: the narrowest widest
    // line, preferring a break where a keyword box begins or ends.
    let lines = [[0, ch.words.length]];
    if (span(0, ch.words.length) + padX * 2 > maxW || (ch.words.length > 2 && ch.words.some((w) => w.kind === 'blue' || w.kind === 'red') && span(0, ch.words.length) > maxW * 0.62)) {
      let best = null;
      for (let i = 1; i < ch.words.length; i++) {
        const cut = ch.words[i - 1].kind !== ch.words[i].kind;
        const cost = Math.max(span(0, i), span(i, ch.words.length)) - (cut ? sz * 2.5 : 0);
        if (!best || cost < best.cost) best = { cost, i };
      }
      if (best) lines = [[0, best.i], [best.i, ch.words.length]];
    }
    const boxed = (k) => k === 'blue' || k === 'red';
    // Runs of neighbouring words that share a keyword box (or have none).
    const runsOf = ([a, b]) => {
      const runs = [];
      for (let i = a; i < b; ) {
        let j = i;
        while (j + 1 < b && ch.words[j + 1].kind === ch.words[i].kind && boxed(ch.words[i].kind)) j++;
        runs.push({ i, j, kind: ch.words[i].kind, w: span(i, j + 1) + (boxed(ch.words[i].kind) ? padX * 2 : 0) });
        i = j + 1;
      }
      return runs;
    };
    const laid = lines.map((l) => {
      const runs = runsOf(l);
      return { runs, w: runs.reduce((t, r) => t + r.w, 0) + space * (runs.length - 1) };
    });
    const fit = Math.min(1, maxW / Math.max(...laid.map((l) => l.w)));
    const k = clamp((s.t - (ch.start - 0.05)) / 0.14);
    const pop = outBack(k);
    const fade = 1 - clamp((s.t - (ch.until - 0.06)) / 0.06);
    ctx.globalAlpha = Math.min(1, k * 3) * fade;
    ctx.translate(s.cx, y0);
    ctx.scale((0.8 + 0.2 * pop) * fit, (0.8 + 0.2 * pop) * fit);
    ctx.textBaseline = 'alphabetic';
    ctx.textAlign = 'left';
    const cap = sz * 0.727;
    const pitch = sz * 1.16;
    laid.forEach((line, li) => {
      const cy = li * pitch;
      let x = -line.w / 2;
      for (const r of line.runs) {
        let tx = x;
        if (boxed(r.kind)) {
          ctx.fillStyle = r.kind === 'red' ? C.red : C.blue;
          rrect(ctx, x, cy - sz * 0.565, r.w, sz * 1.13, sz * 0.06);
          ctx.fill();
          tx = x + padX;
        }
        for (let m = r.i; m <= r.j; m++) {
          ctx.fillStyle = boxed(r.kind) ? '#ffffff' : ch.words[m].kind === 'num' ? C.blue : C.ink;
          ctx.fillText(ch.words[m].text, tx, cy + cap / 2);
          tx += widths[m] + space;
        }
        x += r.w + space;
      }
    });
    ctx.restore();
  });
}

// ---------- logo, kicker, label ----------

// A big centred logo tile. `icon` is a Lucide icon name (explainroo icons
// <word>), `image` a file in assets/ with the brand's own mark. With neither,
// `name` is drawn as a letter-spaced wordmark. `label: false` leaves the name
// out under a tile.
export function logo(s, name, { icon, image, color = C.blue, size = 250, x, y, at, out, label = true, sfx = 'pop' } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const sz = size * u;
  const cy = y ?? a.at(0.14);
  if (!icon && !image) {
    const f = font(800, 96 * u);
    const wm = String(name).toUpperCase();
    const fit = Math.min(1, (a.w * 0.9) / measure(s, wm, f, 14 * u));
    layer(s, { at, out, sfx, enter: 'fade' }, cx, cy, (ctx) => {
      ctx.font = font(800, 96 * u * fit);
      ctx.letterSpacing = `${14 * u * fit}px`;
      ctx.fillStyle = C.ink;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(wm, cx + 7 * u * fit, cy + 35 * u * fit);
    });
    return box(cx, cy, a.w * 0.9 * fit, 100 * u);
  }
  const lh = label && name ? 84 * u : 0;
  layer(s, { at, out, sfx }, cx, cy, (ctx) => {
    ctx.save();
    soft(ctx, 50, 20, 0.16);
    ctx.fillStyle = '#ffffff';
    rrect(ctx, cx - sz / 2, cy - sz / 2, sz, sz, sz * 0.24);
    ctx.fill();
    ctx.restore();
    if (label && name) {
      ctx.font = font(800, 52 * u);
      ctx.fillStyle = C.ink;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(name, cx, cy + sz / 2 + 66 * u);
    }
  });
  if (image) s.image(image, { x: cx, y: cy, w: sz * 0.62, h: sz * 0.62, fit: 'contain', frame: 'none', shadow: false, at: at ?? 0, out, sfx: false, camera: false });
  else s.icon(icon, { x: cx, y: cy, size: sz * 0.52, color, at: at ?? 0, out, outDur: 0.25, enter: 'pop', sfx: false, camera: false });
  return box(cx, cy + lh / 2, sz, sz + lh);
}

// A mono pill with a dot, like "JUST OPEN-SOURCED": blue words on pale blue.
export function kicker(s, text, { x, y, at, out, sfx = 'tick' } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.3);
  const f = font(700, 31 * u, MONO);
  const t = String(text).toUpperCase();
  const tw = measure(s, t, f, 1.5 * u);
  const w = tw + 90 * u;
  const h = 72 * u;
  layer(s, { at, out, sfx, gain: 0.35 }, cx, cy, (ctx) => {
    ctx.save();
    soft(ctx, 24, 8, 0.1);
    ctx.fillStyle = C.pale;
    rrect(ctx, cx - w / 2, cy - h / 2, w, h, h / 2);
    ctx.fill();
    ctx.restore();
    ctx.strokeStyle = 'rgba(27,111,231,0.22)';
    ctx.lineWidth = 2 * u;
    rrect(ctx, cx - w / 2, cy - h / 2, w, h, h / 2);
    ctx.stroke();
    ctx.fillStyle = C.blue;
    ctx.beginPath();
    ctx.arc(cx - w / 2 + 38 * u, cy, 8 * u, 0, Math.PI * 2);
    ctx.fill();
    ctx.font = f;
    ctx.letterSpacing = `${1.5 * u}px`;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(t, cx - w / 2 + 62 * u, cy + 10.5 * u);
  });
  return box(cx, cy, w, h);
}

// Small grey letter-spaced mono text above a card, like "ANDROIDWORLD BENCHMARK".
export function label(s, text, { x, y, at, out, size = 26 } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.04);
  const t = String(text).toUpperCase();
  const f = font(700, size * u, MONO);
  const ls = size * u * 0.3;
  const w = measure(s, t, f, ls);
  const fit = Math.min(1, (a.w * 0.96) / w);
  layer(s, { at, out, enter: 'fade', sfx: false }, cx, cy, (ctx) => {
    ctx.font = font(700, size * u * fit, MONO);
    ctx.letterSpacing = `${ls * fit}px`;
    ctx.fillStyle = '#566070';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(t, cx + (ls * fit) / 2, cy + size * u * 0.35);
  });
  return box(cx, cy, Math.min(w, a.w * 0.96), size * u * 1.4);
}

// ---------- numbers ----------

// A heavy blue number that counts up, with a mono label under it.
// bigNumber(s, 98, { suffix: '%', label: 'TASK SUCCESS RATE', at: '#num' }).
// Options: from, decimals, prefix, suffix, size, dur, color, x, y, at, out.
export function bigNumber(s, value, { suffix = '', prefix = '', decimals = 0, from = 0, label: lab, size = 260, dur = 1.1, color = C.blue, x, y, at, out, sfx = true } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.62);
  const fmt = (v) => prefix + v.toFixed(decimals).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + suffix;
  const widest = fmt(value);
  const fit = Math.min(1, (a.w * 0.94) / measure(s, widest, font(900, size * u), -0.02 * size * u));
  const sz = size * u * fit;
  const cap = sz * 0.727;
  const t0 = when(s, at);
  const d = dur / s.pace;
  if (sfx && t0 >= 0) s.sfx('rise', t0, { dur: d, gain: 0.3 });
  layer(s, { at, out, enter: 'pop', sfx: false }, cx, cy, (ctx, L) => {
    const v = from + (value - from) * outCubic(clamp((s.t - t0) / d));
    ctx.font = font(900, sz);
    ctx.letterSpacing = `${-0.02 * sz}px`;
    ctx.fillStyle = color;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(fmt(v), cx, cy + cap / 2);
    if (lab) {
      ctx.font = font(700, 28 * u, MONO);
      ctx.letterSpacing = `${28 * u * 0.28}px`;
      ctx.fillStyle = '#566070';
      ctx.fillText(String(lab).toUpperCase(), cx, cy + cap / 2 + 78 * u);
    }
  });
  return box(cx, cy + (lab ? 39 * u : 0), a.w * 0.94 * fit, cap + (lab ? 78 * u + 28 * u : 0));
}

// ---------- cards ----------

// The rows card behind screenCard and leaderboard. A row is
// { label, value, bar (0 to 1), rank, check }.
function rowsCard(s, o) {
  const a = area(s);
  const u = unit(s);
  const rows = o.rows ?? [];
  const w = o.w ?? a.w;
  const pad = 30 * u;
  const headH = o.title || o.subtitle ? (o.subtitle ? 92 : 64) * u : 0;
  const rh = (o.rowH ?? 54) * u;
  const h = pad + headH + rows.length * rh + pad * 0.7;
  const cx = o.x ?? a.cx;
  const cy = o.y ?? a.at(0.3);
  const left = cx - w / 2;
  const top = cy - h / 2;
  const hlT = o.highlight === undefined ? Infinity : when(s, o.highlightAt ?? o.at) + (o.highlightAt === undefined ? 0.6 : 0);
  if (o.highlight !== undefined && hlT >= 0 && Number.isFinite(hlT)) s.sfx('blip', hlT, { gain: 0.4 });
  layer(s, { at: o.at, out: o.out, sfx: o.sfx ?? 'pop' }, cx, cy, (ctx, L) => {
    const base = ctx.globalAlpha;
    ctx.save();
    soft(ctx, 60, 22, 0.15);
    ctx.fillStyle = '#ffffff';
    rrect(ctx, left, top, w, h, 34 * u);
    ctx.fill();
    ctx.restore();
    ctx.strokeStyle = 'rgba(20,30,70,0.06)';
    ctx.lineWidth = 2;
    rrect(ctx, left, top, w, h, 34 * u);
    ctx.stroke();
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    if (o.title) { ctx.font = font(800, 34 * u); ctx.fillStyle = C.ink; ctx.fillText(o.title, left + pad, top + pad + 28 * u); }
    if (o.subtitle) { ctx.font = font(500, 22 * u); ctx.fillStyle = C.muted; ctx.fillText(o.subtitle, left + pad, top + pad + 62 * u); }
    const y0 = top + pad + headH;
    const hasRank = rows.some((r) => r.rank !== undefined);
    const hasBar = rows.some((r) => r.bar !== undefined);
    const hasCheck = rows.some((r) => r.check);
    const rankW = hasRank ? 56 * u : 0;
    const checkW = hasCheck ? 50 * u : 0;
    const valW = rows.some((r) => r.value !== undefined) ? 118 * u : 0;
    const labelX = left + pad + rankW + checkW;
    ctx.font = font(700, 26 * u);
    const labelW = hasBar ? Math.min(Math.max(...rows.map((r) => ctx.measureText(String(r.label)).width)), 270 * u) : 0;
    const barX = labelX + labelW + 22 * u;
    const barEnd = left + w - pad - valW - 12 * u;
    rows.forEach((r, i) => {
      const ry = y0 + i * rh;
      const mid = ry + rh / 2;
      const ra = clamp((L.t - 0.12 - i * 0.07) / 0.25);
      ctx.globalAlpha = base * ra;
      const hl = o.highlight === i;
      if (i > 0) { ctx.fillStyle = C.line; ctx.fillRect(left + pad, ry, w - pad * 2, 1.5); }
      if (hl) { ctx.fillStyle = 'rgba(27,111,231,0.06)'; rrect(ctx, left + 12 * u, ry + 3 * u, w - 24 * u, rh - 6 * u, 14 * u); ctx.fill(); }
      if (r.rank !== undefined) { ctx.font = font(700, 20 * u, MONO); ctx.fillStyle = hl ? C.blue : '#8a93a3'; ctx.fillText(`#${r.rank}`, left + pad, mid + 7 * u); }
      if (r.check) {
        ctx.fillStyle = C.green;
        ctx.beginPath(); ctx.arc(left + pad + 15 * u, mid, 15 * u, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 3.4 * u; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
        ctx.beginPath(); ctx.moveTo(left + pad + 8 * u, mid + 1 * u); ctx.lineTo(left + pad + 13 * u, mid + 6.5 * u); ctx.lineTo(left + pad + 23 * u, mid - 6 * u); ctx.stroke();
      }
      ctx.font = font(hl ? 800 : 700, 26 * u);
      ctx.fillStyle = C.ink;
      let text = String(r.label);
      const room = (hasBar ? labelW : barEnd + 12 * u - labelX - valW) + 2;
      while (text.length > 3 && ctx.measureText(text).width > room) text = `${text.slice(0, -2)}…`;
      ctx.fillText(text, labelX, mid + 9 * u);
      if (r.bar !== undefined) {
        const g = outCubic(clamp((L.t - 0.25 - i * 0.07) / 0.5));
        ctx.fillStyle = '#eceef5';
        rrect(ctx, barX, mid - 10 * u, barEnd - barX, 20 * u, 10 * u); ctx.fill();
        if (g > 0.01) {
          const bw = Math.max(20 * u, (barEnd - barX) * clamp(r.bar) * g);
          let fill = r.color ?? C.slate;
          if (hl) { const gr = ctx.createLinearGradient(barX, 0, barX + bw, 0); gr.addColorStop(0, '#4b8ff2'); gr.addColorStop(1, C.blue); fill = gr; }
          ctx.fillStyle = fill;
          rrect(ctx, barX, mid - 10 * u, bw, 20 * u, 10 * u); ctx.fill();
        }
      }
      if (r.value !== undefined) {
        ctx.font = font(700, 24 * u, MONO);
        ctx.fillStyle = hl ? C.blue : '#39414f';
        ctx.textAlign = 'right';
        ctx.fillText(String(r.value), left + w - pad, mid + 8 * u);
        ctx.textAlign = 'left';
      }
    });
    ctx.globalAlpha = base;
    if (o.highlight !== undefined) {
      const hp = clamp((s.t - hlT) / 0.3);
      if (hp > 0) {
        const ry = y0 + o.highlight * rh;
        const k = 1 + 0.06 * (1 - outCubic(hp));
        const hx = cx;
        const hy = ry + rh / 2;
        ctx.save();
        ctx.globalAlpha = base * clamp(hp * 3);
        ctx.translate(hx, hy); ctx.scale(k, k); ctx.translate(-hx, -hy);
        ctx.strokeStyle = C.blue;
        ctx.lineWidth = 5 * u;
        rrect(ctx, left + 10 * u, ry + 2 * u, w - 20 * u, rh - 4 * u, 16 * u);
        ctx.stroke();
        ctx.restore();
      }
    }
  });
  return box(cx, cy, w, h);
}

// A white rounded card with a soft shadow. Either `image` (a screenshot file in
// assets/) or drawn rows: screenCard(s, { title, subtitle, rows: [{ label,
// value, bar, check }], highlight: 1, highlightAt: '#word', at }). `highlight`
// is the index of the row that gets a blue outline. Options: w, x, y (centre),
// rowH, out. Returns the card's box.
export function screenCard(s, o = {}) {
  if (!o.image) return rowsCard(s, o);
  const a = area(s);
  const w = o.w ?? a.w;
  const cx = o.x ?? a.cx;
  const cy = o.y ?? a.at(0.3);
  const el = s.image(o.image, { x: cx, y: cy, w, frame: 'card', radius: 34 * unit(s), at: o.at ?? 0, out: o.out, enter: 'pop', sfx: o.sfx === false ? false : undefined, camera: false });
  return el ?? box(cx, cy, w, w * 0.6);
}

// Rows with bars, the best one outlined in blue:
// leaderboard(s, { title, subtitle, rows: [{ name, value }], highlight: 0,
// unit: '%', at, highlightAt }). Bars are scaled to the largest value; rows are
// drawn in the order given and ranked 1, 2, 3 unless a row has its own `rank`.
export function leaderboard(s, { rows = [], unit: suffix = '%', decimals = 1, ...o } = {}) {
  const max = Math.max(...rows.map((r) => r.value));
  return rowsCard(s, {
    ...o,
    rows: rows.map((r, i) => ({ label: r.name, rank: r.rank ?? i + 1, value: `${r.value.toFixed(decimals)}${suffix}`, bar: r.value / max, color: r.color })),
  });
}

// A simple phone: a dark frame, an island, a title and app rows, each
// { name, color, tag }. `highlight` outlines one row on `highlightAt`.
// phone(s, { title: 'Settings', apps: [...], highlight: 2, at: '#phone' }).
export function phone(s, { apps = [], title = 'Apps', h, x, y, at, out, highlight, highlightAt, sfx = 'pop' } = {}) {
  const a = area(s);
  const u = unit(s);
  const ph = h ?? Math.min(a.h * 0.86, 700 * u);
  const pw = ph * 0.49;
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.5);
  const left = cx - pw / 2;
  const top = cy - ph / 2;
  const bez = pw * 0.035;
  const sl = left + bez;
  const st = top + bez;
  const sw = pw - bez * 2;
  const sh = ph - bez * 2;
  const rowH = pw * 0.19;
  const rows0 = st + pw * 0.3;
  const hlT = highlight === undefined ? Infinity : when(s, highlightAt ?? at) + (highlightAt === undefined ? 0.7 : 0);
  if (highlight !== undefined && hlT >= 0 && Number.isFinite(hlT)) s.sfx('blip', hlT, { gain: 0.4 });
  layer(s, { at, out, sfx }, cx, cy, (ctx, L) => {
    const base = ctx.globalAlpha;
    ctx.save();
    soft(ctx, 70, 28, 0.22);
    ctx.fillStyle = '#161922';
    rrect(ctx, left, top, pw, ph, pw * 0.15);
    ctx.fill();
    ctx.restore();
    ctx.strokeStyle = '#2b3040';
    ctx.lineWidth = 2;
    rrect(ctx, left, top, pw, ph, pw * 0.15);
    ctx.stroke();
    ctx.save();
    rrect(ctx, sl, st, sw, sh, pw * 0.115);
    ctx.clip();
    ctx.fillStyle = '#f7f8fc';
    ctx.fillRect(sl, st, sw, sh);
    ctx.textBaseline = 'alphabetic';
    ctx.textAlign = 'left';
    ctx.font = font(700, pw * 0.05, MONO);
    ctx.fillStyle = C.ink;
    ctx.fillText('9:41', sl + pw * 0.09, st + pw * 0.095);
    ctx.fillStyle = '#161922';
    rrect(ctx, cx - pw * 0.13, st + pw * 0.03, pw * 0.26, pw * 0.07, pw * 0.035);
    ctx.fill();
    ctx.fillStyle = C.ink;
    rrect(ctx, sl + sw - pw * 0.2, st + pw * 0.06, pw * 0.1, pw * 0.045, pw * 0.012);
    ctx.fill();
    ctx.font = font(900, pw * 0.1);
    ctx.fillStyle = C.ink;
    ctx.fillText(title, sl + pw * 0.08, st + pw * 0.24);
    apps.forEach((app, i) => {
      const ry = rows0 + i * rowH;
      const ra = clamp((L.t - 0.15 - i * 0.09) / 0.25);
      ctx.globalAlpha = base * ra;
      ctx.fillStyle = '#ffffff';
      rrect(ctx, sl + pw * 0.05, ry, sw - pw * 0.1, rowH * 0.86, pw * 0.04);
      ctx.fill();
      ctx.fillStyle = app.color ?? C.blue;
      rrect(ctx, sl + pw * 0.08, ry + rowH * 0.12, rowH * 0.62, rowH * 0.62, rowH * 0.18);
      ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.font = font(900, rowH * 0.34);
      ctx.textAlign = 'center';
      ctx.fillText(String(app.name)[0].toUpperCase(), sl + pw * 0.08 + rowH * 0.31, ry + rowH * 0.12 + rowH * 0.31 + rowH * 0.12);
      ctx.textAlign = 'left';
      ctx.fillStyle = C.ink;
      ctx.font = font(800, pw * 0.062);
      ctx.fillText(app.name, sl + pw * 0.08 + rowH * 0.62 + pw * 0.04, ry + rowH * 0.5);
      if (app.tag) {
        ctx.font = font(700, pw * 0.042, MONO);
        ctx.fillStyle = C.muted;
        ctx.textAlign = 'right';
        ctx.fillText(app.tag, sl + sw - pw * 0.09, ry + rowH * 0.5);
        ctx.textAlign = 'left';
      }
    });
    ctx.globalAlpha = base;
    if (highlight !== undefined) {
      const hp = clamp((s.t - hlT) / 0.3);
      if (hp > 0) {
        ctx.globalAlpha = base * clamp(hp * 3);
        ctx.strokeStyle = C.blue;
        ctx.lineWidth = pw * 0.014;
        rrect(ctx, sl + pw * 0.04, rows0 + highlight * rowH - pw * 0.01, sw - pw * 0.08, rowH * 0.86 + pw * 0.02, pw * 0.05);
        ctx.stroke();
      }
    }
    ctx.restore();
    ctx.fillStyle = 'rgba(14,18,32,0.3)';
    ctx.globalAlpha = base;
    rrect(ctx, cx - pw * 0.15, top + ph - bez - pw * 0.04, pw * 0.3, pw * 0.014, pw * 0.007);
    ctx.fill();
  });
  return box(cx, cy, pw, ph);
}

// ---------- stamp, strike ----------

// A red rotated stamp that slams down, like "SELF-REPORTED". Use \n for two
// lines. x and y are its centre (the middle of the pictures by default).
export function stamp(s, text, { x, y, rotate = -8, size = 58, color = C.red, at, out, sfx = 'thud' } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx + a.w * 0.16;
  const cy = y ?? a.at(0.35);
  const lines = String(text).toUpperCase().split('\n');
  const sz = size * u;
  const f = font(900, sz);
  const ls = sz * 0.06;
  const tw = Math.max(...lines.map((l) => measure(s, l, f, ls)));
  const w = tw + sz * 1.1;
  const h = lines.length * sz * 1.05 + sz * 0.7;
  layer(s, { at, out, enter: 'slam', sfx, gain: 0.7 }, cx, cy, (ctx) => {
    ctx.translate(cx, cy);
    ctx.rotate((rotate * Math.PI) / 180);
    ctx.fillStyle = 'rgba(255,255,255,0.78)';
    rrect(ctx, -w / 2, -h / 2, w, h, sz * 0.14);
    ctx.fill();
    ctx.strokeStyle = color;
    ctx.lineWidth = sz * 0.1;
    rrect(ctx, -w / 2, -h / 2, w, h, sz * 0.14);
    ctx.stroke();
    ctx.lineWidth = sz * 0.035;
    rrect(ctx, -w / 2 + sz * 0.17, -h / 2 + sz * 0.17, w - sz * 0.34, h - sz * 0.34, sz * 0.07);
    ctx.stroke();
    ctx.font = f;
    ctx.letterSpacing = `${ls}px`;
    ctx.fillStyle = color;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    lines.forEach((l, i) => ctx.fillText(l, ls / 2, -((lines.length - 1) * sz * 1.05) / 2 + i * sz * 1.05 + sz * 0.36));
  });
  return box(cx, cy, w, h);
}

// Big text that gets a red strike-through on a cue, for "this is over":
// strike(s, 'MANUAL TESTING', { at: '#words', strikeAt: '#over' }). Use \n for
// two lines. The struck text turns grey.
export function strike(s, text, { x, y, size = 130, at, strikeAt, out, sfx = false } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.3);
  const lines = String(text).toUpperCase().split('\n');
  const f = font(900, size * u);
  const fit = Math.min(1, (a.w * 0.94) / Math.max(...lines.map((l) => measure(s, l, f))));
  const sz = size * u * fit;
  const pitch = sz * 1.12;
  const t1 = strikeAt === undefined ? Infinity : s.time(strikeAt);
  if (Number.isFinite(t1)) s.sfx('swipe', t1, { gain: 0.6 });
  layer(s, { at, out, sfx }, cx, cy, (ctx) => {
    const k = clamp((s.t - t1) / (0.28 / s.pace));
    const grey = clamp((s.t - t1) / 0.3);
    ctx.font = font(900, sz);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = grey > 0 ? `rgb(${14 + grey * 140},${18 + grey * 140},${32 + grey * 130})` : C.ink;
    lines.forEach((l, i) => {
      const ly = cy - ((lines.length - 1) * pitch) / 2 + i * pitch;
      ctx.fillText(l, cx, ly + sz * 0.364);
    });
    if (k > 0) {
      ctx.strokeStyle = C.red;
      ctx.lineWidth = sz * 0.1;
      ctx.lineCap = 'round';
      lines.forEach((l, i) => {
        const ly = cy - ((lines.length - 1) * pitch) / 2 + i * pitch;
        ctx.font = font(900, sz);
        const lw = ctx.measureText(l).width / 2 + sz * 0.12;
        const kk = outCubic(clamp(k * lines.length - i));
        ctx.beginPath();
        ctx.moveTo(cx - lw, ly + sz * 0.04);
        ctx.lineTo(cx - lw + lw * 2 * kk, ly + sz * 0.04 - sz * 0.02 * kk);
        ctx.stroke();
      });
    }
  });
  return box(cx, cy, a.w * 0.94 * fit, lines.length * pitch);
}

// ---------- follow card ----------

// The closing card for the creator's own channel. `name` and `handle` stay
// empty (a grey placeholder shows) until you pass the real ones; never invent
// a handle. `text` is the headline, *stars* make words blue, \n breaks a line.
// `tapAt` flips the button to "Following" on a cue.
export function followCard(s, { name = '', handle = '', text = 'Follow for more\n*AI dev news*', button = 'Follow', x, y, at, out, tapAt, sfx = 'chime' } = {}) {
  const a = area(s);
  const u = unit(s);
  const cx = x ?? a.cx;
  const cy = y ?? a.at(0.45);
  const hs = 100 * u;
  const hf = font(900, hs);
  const parse = (line) => {
    const out2 = [];
    let on = false;
    for (const part of line.split('*')) { if (part) out2.push({ t: part, on }); on = !on; }
    return out2;
  };
  const lines = String(text).split('\n').map(parse);
  const plain = (l) => l.map((p) => p.t).join('');
  const fit = Math.min(1, (a.w * 0.96) / Math.max(...lines.map((l) => measure(s, plain(l), hf))));
  const sz = hs * fit;
  const cardW = Math.min(a.w, 880 * u);
  const cardH = 176 * u;
  const headH = lines.length * sz * 1.1;
  const gap = 56 * u;
  const total = headH + gap + cardH;
  const top = cy - total / 2;
  const cardY = top + headH + gap + cardH / 2;
  const t1 = tapAt === undefined ? Infinity : s.time(tapAt);
  if (Number.isFinite(t1)) s.sfx('click', t1, { gain: 0.6 });
  layer(s, { at, out, sfx }, cx, cy, (ctx) => {
    ctx.font = hf.replace(/\d+(\.\d+)?px/, `${sz}px`);
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    lines.forEach((l, i) => {
      const lw = l.reduce((t, p) => t + ctx.measureText(p.t).width, 0);
      let px = cx - lw / 2;
      const ly = top + i * sz * 1.1 + sz * 0.82;
      for (const p of l) { ctx.fillStyle = p.on ? C.blue : C.ink; ctx.fillText(p.t, px, ly); px += ctx.measureText(p.t).width; }
    });
    const left = cx - cardW / 2;
    const cardTop = cardY - cardH / 2;
    ctx.save();
    soft(ctx, 60, 22, 0.15);
    ctx.fillStyle = '#ffffff';
    rrect(ctx, left, cardTop, cardW, cardH, 40 * u);
    ctx.fill();
    ctx.restore();
    // avatar: a blue disc with a four-point sparkle, or the first letter of the name
    const ar = 58 * u;
    const ax = left + 36 * u + ar;
    const g = ctx.createLinearGradient(ax - ar, cardY - ar, ax + ar, cardY + ar);
    g.addColorStop(0, '#5a9bf5');
    g.addColorStop(1, C.blue);
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(ax, cardY, ar, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff';
    if (name) {
      ctx.font = font(900, ar * 1.05);
      ctx.textAlign = 'center';
      ctx.fillText(name[0].toUpperCase(), ax, cardY + ar * 0.37);
    } else {
      const r = ar * 0.5;
      ctx.beginPath();
      ctx.moveTo(ax, cardY - r); ctx.quadraticCurveTo(ax + r * 0.12, cardY - r * 0.12, ax + r, cardY);
      ctx.quadraticCurveTo(ax + r * 0.12, cardY + r * 0.12, ax, cardY + r);
      ctx.quadraticCurveTo(ax - r * 0.12, cardY + r * 0.12, ax - r, cardY);
      ctx.quadraticCurveTo(ax - r * 0.12, cardY - r * 0.12, ax, cardY - r);
      ctx.fill();
    }
    const tx = ax + ar + 28 * u;
    ctx.textAlign = 'left';
    if (name || handle) {
      if (name) { ctx.font = font(800, 38 * u); ctx.fillStyle = C.ink; ctx.fillText(name, tx, cardY - (handle ? 4 : -13) * u); }
      if (handle) { ctx.font = font(700, 26 * u, MONO); ctx.fillStyle = C.muted; ctx.fillText(handle, tx, cardY + 36 * u); }
    } else {
      ctx.fillStyle = '#e4e8f1';
      rrect(ctx, tx, cardY - 26 * u, 190 * u, 22 * u, 11 * u); ctx.fill();
      ctx.fillStyle = '#eef0f6';
      rrect(ctx, tx, cardY + 10 * u, 120 * u, 18 * u, 9 * u); ctx.fill();
    }
    const bw = 214 * u;
    const bh = 80 * u;
    const bx = left + cardW - 36 * u - bw;
    const done = s.t >= t1;
    ctx.fillStyle = done ? '#ffffff' : C.blue;
    rrect(ctx, bx, cardY - bh / 2, bw, bh, bh / 2);
    ctx.fill();
    if (done) { ctx.strokeStyle = '#cfd6e6'; ctx.lineWidth = 3 * u; rrect(ctx, bx, cardY - bh / 2, bw, bh, bh / 2); ctx.stroke(); }
    ctx.font = font(800, 32 * u);
    ctx.fillStyle = done ? C.ink : '#fff';
    ctx.textAlign = 'center';
    ctx.fillText(done ? 'Following' : button, bx + bw / 2, cardY + 11 * u);
  });
  return box(cx, cy, cardW, total);
}

// Scene helpers of the dev-editorial format: calm, magazine-like AI/dev-news
// explainers. scenes.js imports them. Everything is placed from s.safe and drawn
// with the s.ui kit and s.draw, so check sees the text. Times are seconds, spoken
// words or "#markers"; at: -1 means "already on screen at frame 0, no sound".

const RED = '#e75151';
const BLUE = '#517bed';
const INK = '#1b1b1b';
const MONO = 'JetBrains Mono';
const GREY = '#8f8b8b';

const toneColor = (tone) => (tone === 'good' ? BLUE : RED);

// Where things go, from s.safe: the kicker row, the two headline baselines, the
// middle zone for one object, and the caption line at 70% of the height.
export function lay(s) {
  const { left, right, top, bottom, w } = s.safe;
  const zoneTop = top + 410;
  return { cx: s.cx, left, right, top, bottom, w, kickerY: top + 44, y1: top + 215, y2: top + 355, zoneTop, zoneH: bottom - zoneTop, capY: Math.round(s.H * 0.78) };
}

// 0 to 1 progress of an entrance at `at` (1 when at is before the start).
const prog = (s, at, dur = 0.5, ease = 'out') => (s.time(at) < 0 ? 1 : s.p(at, dur, ease));

// ---------- ground and captions ----------

// Chunks of 2 to 5 words from the scene's spoken words: a chunk ends at a
// sentence end, a pause, a comma after two words, or when it gets long.
function chunks(words) {
  const out = [];
  let cur = [];
  const flush = () => { if (cur.length) out.push(cur); cur = []; };
  words.forEach((w, i) => {
    cur.push(w);
    const next = words[i + 1];
    const chars = cur.reduce((n, x) => n + x.text.length + 1, 0);
    if (!next || /[.!?;:]["'’)]*$/.test(w.text) || next.start - w.end > 0.35 || cur.length >= 5 || chars + next.text.length > 28 || (cur.length >= 2 && /,$/.test(w.text))) flush();
  });
  if (out.length > 1 && out.at(-1).length === 1) out.at(-2).push(...out.pop());
  return out;
}

// The captions of the scene, word by word: words appear as they are spoken, the
// words still to come show light grey, keywords (*stars* and numbers) are blue.
function captions(s, { size = 56 } = {}) {
  const list = chunks(s.words);
  const y = lay(s).capY;
  s.draw({ at: 0 }, (c) => {
    const i = list.findIndex((ch, k) => {
      const next = list[k + 1];
      const until = next ? Math.min(next[0].start, ch.at(-1).end + 0.5) : ch.at(-1).end + 0.5;
      return s.t >= ch[0].start - 0.06 && s.t < until;
    });
    if (i < 0) return;
    const ch = list[i];
    const next = list[i + 1];
    const until = next ? Math.min(next[0].start, ch.at(-1).end + 0.5) : ch.at(-1).end + 0.5;
    const show = ch.map((w) => ({ w, text: w.text.replace(/[,.;:]+(["'’)]*)$/, '$1') }));
    c.save();
    c.font = s.ui.fontString(size, 700, 'Inter');
    c.textBaseline = 'middle';
    const space = c.measureText(' ').width;
    const widths = show.map((x) => c.measureText(x.text).width);
    const total = widths.reduce((a, b) => a + b, 0) + space * (show.length - 1);
    let x = s.cx - total / 2;
    c.globalAlpha = s.clamp((until - s.t) / 0.08, 0, 1);
    show.forEach((it, n) => {
      const spoken = s.t >= it.w.start - 0.02;
      const e = spoken ? s.ease.out(s.clamp((s.t - (it.w.start - 0.02)) / 0.16, 0, 1)) : 0;
      const key = it.w.key || /\d/.test(it.w.text);
      c.save();
      c.globalAlpha *= spoken ? 0.55 + 0.45 * e : 1;
      c.fillStyle = spoken ? (key ? BLUE : INK) : '#c7c0c0';
      c.fillText(it.text, x, y + (1 - e) * (spoken ? 6 : 0));
      c.restore();
      x += widths[n] + space;
    });
    c.restore();
  });
}

// Call first in every scene: the camera stays still, the warm ground with a soft
// glow in the middle, and the captions. `captionSize` is in px on a 1080 frame.
export function ground(s, { captionSize = 56, camera = [] } = {}) {
  s.camera(camera);
  s.bg(s.ui.colors.background);
  s.draw({ at: 0 }, (c) => {
    const g = c.createRadialGradient(s.cx, s.H * 0.5, 0, s.cx, s.H * 0.5, s.H * 0.5);
    g.addColorStop(0, 'rgba(255,252,247,0.62)');
    g.addColorStop(1, 'rgba(255,252,247,0)');
    c.fillStyle = g;
    c.fillRect(0, 0, s.W, s.H);
  });
  captions(s, { size: captionSize });
}

// ---------- headline, kicker, chapters ----------

// Two lines of serif centred at `y1` and `y2`: line 1 roman ink, line 2 italic in
// the tone colour. Both blur in word by word.
function pair(s, l1, l2, { size, y1, y2, color, at, at2, out, out2 }) {
  const u = s.ui;
  const fit = (t) => Math.min(size, (size * s.safe.w * 0.98) / Math.max(1, u.measure(t.replace(/\*/g, ''), size, 400, 'headline', /\*/.test(t))));
  u.headline(l1, s.cx, y1, { size: fit(l1), at, out });
  if (l2) {
    const t = `*${l2.replace(/\*/g, '')}*`;
    u.headline(t, s.cx, y2, { size: fit(t), at: at2 ?? at, out: out2 ?? out, accent: color });
  }
}

// headline(s, 'MCP is', 'dying.', { tone: 'bad', at: -1 })
// Line 1 in ink, line 2 in italic red (tone 'bad') or blue ('good'). `at` is line
// 1's cue, `at2` the cue of line 2 (default: with line 1). `out` makes both leave
// (`out2` for line 2 only): call headline() again at the same cue for the next
// one. at: -1 puts it on the first frame.
export function headline(s, line1, line2, { tone = 'bad', at = 0, at2, out, out2, size = 124 } = {}) {
  const L = lay(s);
  pair(s, line1, line2, { size, y1: L.y1, y2: L.y2, color: toneColor(tone), at, at2, out, out2 });
}

// The red (tone 'bad') or blue ('good') pill above the headline: "● BREAKING".
export function kicker(s, text = 'BREAKING', { at = -1, out, tone = 'bad', y } = {}) {
  const u = s.ui;
  const L = lay(s);
  const cy = y ?? L.kickerY;
  const size = 28;
  const label = text.toUpperCase();
  const w = u.measure(label, size, 600, MONO, false, 2) + 36 + size * 1.2;
  const h = size * 2;
  const q = out === undefined ? 0 : s.p(out, 0.3, 'in');
  if (q >= 1) return;
  u.pop(at, L.cx, cy, () => {
    const c = s.ctx;
    c.save();
    c.globalAlpha *= 1 - q;
    c.beginPath();
    c.roundRect(L.cx - w / 2, cy - h / 2, w, h, h / 2);
    c.fillStyle = toneColor(tone);
    c.fill();
    c.beginPath();
    c.arc(L.cx - w / 2 + 26, cy, size * 0.2, 0, Math.PI * 2);
    c.fillStyle = '#ffffff';
    c.fill();
    u.text(label, L.cx - w / 2 + 26 + size * 0.5, cy + 1, { size, weight: 600, font: MONO, color: '#ffffff', tracking: 2, badge: true });
    c.restore();
  });
}

// The chapter row: chapters(s, 2, ['THE PROBLEM', 'THE WALL', 'CODE MODE']).
// Chapter n (1-based) is a black pill "02 · THE WALL", earlier ones grey discs,
// later ones outlined circles, each with its number.
export function chapters(s, n, labels, { at = -1, out } = {}) {
  const u = s.ui;
  const L = lay(s);
  const size = 26;
  const d = 66;
  const gap = 14;
  const pad = 26;
  const num = (i) => String(i + 1).padStart(2, '0');
  const widths = labels.map((l, i) => (i + 1 === n ? u.measure(`${num(i)} · ${l.toUpperCase()}`, size, 600, MONO, false, 1.5) + pad * 2 : d));
  const total = widths.reduce((a, b) => a + b, 0) + gap * (labels.length - 1);
  const q = out === undefined ? 0 : s.p(out, 0.3, 'in');
  if (q >= 1) return;
  u.pop(at, L.cx, L.kickerY, () => {
    const c = s.ctx;
    c.save();
    c.globalAlpha *= 1 - q;
    let x = L.cx - total / 2;
    labels.forEach((l, i) => {
      const w = widths[i];
      const cy = L.kickerY;
      c.beginPath();
      c.roundRect(x, cy - d / 2, w, d, d / 2);
      if (i + 1 === n) {
        c.fillStyle = INK;
        c.fill();
        u.text(`${num(i)} · ${l.toUpperCase()}`, x + pad, cy + 1, { size, weight: 600, font: MONO, color: '#ffffff', tracking: 1.5, badge: true });
      } else {
        if (i + 1 < n) { c.fillStyle = 'rgba(27,27,27,0.09)'; c.fill(); } else { c.strokeStyle = 'rgba(27,27,27,0.16)'; c.lineWidth = 2; c.stroke(); }
        u.text(num(i), x + w / 2, cy + 1, { size, font: MONO, color: '#7a7575', align: 'center', badge: true });
      }
      x += w + gap;
    });
    c.restore();
  });
}

// bigNumber(s, '2,500+', 'endpoints', { at, at2, out, tone: 'good' }): the same
// serif pair, larger: the number roman in ink, the label italic in the tone colour.
export function bigNumber(s, number, label, { tone = 'good', at = 0, at2, out, out2, size = 150, y } = {}) {
  const L = lay(s);
  const y1 = y ?? L.zoneTop + 170;
  pair(s, number, label, { size, y1, y2: y1 + size * 0.95, color: toneColor(tone), at, at2, out, out2 });
}

// ---------- cards ----------

// One ECG-like beat around d = 0, for the heartbeat line of darkCard.
function beat(d) {
  const g = (x, w) => Math.exp(-((x / w) ** 2));
  return g(d + 0.12, 0.07) - 0.6 * g(d - 0.08, 0.06) + 0.18 * g(d - 0.55, 0.18) + 0.12 * g(d + 0.7, 0.15);
}

// darkCard(s, { title, subtitle, icon, status, tone, chart, flatAt, number, at })
// The dark UI card: icon tile, bold title, mono subtitle, outlined status pill,
// a glowing line chart and a counting serif number with a mono label.
//   chart: 'flatline' (a heartbeat that flattens on the cue `flatAt`) or 'rise'
//          (a line that climbs); tone 'bad' is red, 'good' is blue.
//   number: { from, to, label, at, dur }: counts from `from` to `to` on a cue.
// Returns the card's box.
export function darkCard(s, { title, subtitle, icon = 'box', status, tone = 'bad', chart = 'flatline', flatAt, chartAt, number, at = -1, out, y, h = 470 } = {}) {
  const u = s.ui;
  const L = lay(s);
  const w = L.w;
  const x = L.left;
  const top = y ?? L.zoneTop;
  const col = toneColor(tone);
  const pad = 40;
  u.panel(x, top, w, h, { at, out, fill: INK, border: false, lift: 1.2, rise: 24 }, () => {
    const c = s.ctx;
    // Faint grid.
    c.save();
    c.strokeStyle = 'rgba(255,255,255,0.045)';
    c.lineWidth = 1;
    for (let gx = x + 36; gx < x + w; gx += 54) { c.beginPath(); c.moveTo(gx, top + 130); c.lineTo(gx, top + h - 100); c.stroke(); }
    for (let gy = top + 130; gy < top + h - 100; gy += 54) { c.beginPath(); c.moveTo(x, gy); c.lineTo(x + w, gy); c.stroke(); }
    c.restore();
    // Icon tile, title, subtitle.
    c.beginPath();
    c.roundRect(x + pad, top + pad, 88, 88, 20);
    c.fillStyle = '#ffffff';
    c.fill();
    u.icon(icon, x + pad + 44, top + pad + 44, 48, INK);
    u.text(title, x + pad + 112, top + pad + 28, { size: 42, weight: 700, color: '#ffffff' });
    u.text(subtitle ?? '', x + pad + 112, top + pad + 72, { size: 26, font: MONO, color: GREY });
    // Status pill.
    if (status) {
      const label = `● ${status.toUpperCase()}`;
      const pw = u.measure(label, 26, 500, MONO, false, 1.5) + 40;
      const px = x + w - pad - pw;
      c.beginPath();
      c.roundRect(px, top + pad + 4, pw, 56, 28);
      c.fillStyle = tone === 'good' ? 'rgba(81,123,237,0.16)' : 'rgba(231,81,81,0.16)';
      c.fill();
      c.strokeStyle = tone === 'good' ? 'rgba(81,123,237,0.55)' : 'rgba(231,81,81,0.5)';
      c.lineWidth = 2;
      c.stroke();
      u.text(label, px + 20, top + pad + 33, { size: 26, weight: 500, font: MONO, color: col, tracking: 1.5, badge: true });
    }
    // Line chart.
    const x0 = x + 14;
    const x1 = x + w - 14;
    const mid = top + h * 0.5;
    const amp = h * 0.2;
    const ca = chartAt ?? at;
    const reveal = s.ease.inOut(prog(s, ca, 1.4, 'linear'));
    const alive = flatAt === undefined ? 1 : 1 - s.ease.inOut(prog(s, flatAt, 1.5, 'linear'));
    const beats = [0.17, 0.44, 0.74];
    const amps = [1, 0.8, 0.45];
    const f = (u01) => {
      if (chart === 'rise') {
        const e = (Math.exp(3.2 * u01) - 1) / (Math.exp(3.2) - 1);
        return -(e * 1.9 - 0.95) + 0.07 * Math.sin(u01 * 38) * (0.4 + u01);
      }
      let v = 0;
      beats.forEach((b, i) => { v += amps[i] * beat((u01 - b) / 0.075); });
      return -v * alive;
    };
    const n = 360;
    const lastX = x0 + (x1 - x0) * reveal;
    if (reveal > 0.002) {
      const path = () => {
        c.beginPath();
        for (let i = 0; i <= n; i++) {
          const px = x0 + ((x1 - x0) * i) / n;
          if (px > lastX) break;
          const py = mid + f(i / n) * amp;
          if (i === 0) c.moveTo(px, py); else c.lineTo(px, py);
        }
      };
      c.save();
      c.lineJoin = 'round';
      c.lineCap = 'round';
      if (chart === 'rise') {
        path();
        c.lineTo(Math.min(lastX, x1), top + h - 100);
        c.lineTo(x0, top + h - 100);
        const g = c.createLinearGradient(0, mid - amp, 0, top + h - 100);
        g.addColorStop(0, 'rgba(81,123,237,0.28)');
        g.addColorStop(1, 'rgba(81,123,237,0)');
        c.fillStyle = g;
        c.fill();
      }
      c.shadowColor = col;
      c.shadowBlur = 16 * u.k;
      c.strokeStyle = col;
      c.lineWidth = 5;
      path();
      c.stroke();
      c.shadowBlur = 0;
      c.restore();
    }
    // Label and counting number.
    if (number) {
      u.text((number.label ?? '').toUpperCase(), x + pad, top + h - 52, { size: 26, font: MONO, color: GREY, tracking: 1.5 });
      const na = number.at ?? ca;
      const v = u.count(number.to, na, number.dur ?? 1.6, number.from ?? 0);
      const shown = (number.format ?? ((q) => String(q)))(v);
      u.text(shown, x + w - pad - 44, top + h - 48, { size: 118, font: 'headline', color: col, align: 'right', base: 'alphabetic', tracking: -1 });
      u.icon(number.to < (number.from ?? 0) ? 'arrow-down' : 'arrow-up', x + w - pad - 16, top + h - 70, 36, GREY);
    }
  });
  return { x, y: top, w, h, left: x, right: x + w, top, bottom: top + h };
}

// codeCard(s, { lines, label, at, highlight })
// A white card with mono code typed line by line. lines: [{ text, at, tick }]:
// each line types on its cue, and `tick: true` adds a blue tick when it is done.
// highlight: { line, token, at } puts a blue highlight on `token` in line `line`
// (0-based). `label` is the small blue tab on the top edge. Returns the box.
export function codeCard(s, { lines, label = 'sandbox', at = 0, out, y, size = 31, cps = 34, highlight, h } = {}) {
  const u = s.ui;
  const L = lay(s);
  const w = L.w;
  const x = L.left;
  const lh = size * 1.85;
  const hh = h ?? Math.round(lines.length * lh + 90);
  const top = y ?? L.zoneTop + 34;
  const gutter = 70;
  u.panel(x, top, w, hh, { at, out, lift: 1, rise: 24 }, () => {
    const c = s.ctx;
    // The label tab sits on the top edge.
    if (label) {
      const tw = u.measure(label, 26, 600, MONO, false, 0.5) + 44;
      c.beginPath();
      c.roundRect(x + 30, top - 25, tw, 50, 25);
      c.fillStyle = BLUE;
      c.fill();
      u.text(label, x + 30 + 22, top + 1, { size: 26, weight: 600, font: MONO, color: '#ffffff', tracking: 0.5, badge: true });
    }
    const cw = u.measure('MMMMMMMMMM', size, 400, MONO) / 10;
    lines.forEach((ln, i) => {
      const ly = top + 56 + lh * (i + 0.5);
      const typed = u.typed(ln.text, ln.at, cps, { gain: 0.18 });
      if (!typed) return;
      const done = typed.length === ln.text.length;
      const tx = x + gutter;
      const comment = /^\s*\/\//.test(ln.text);
      u.text(typed, tx, ly, { size, font: MONO, color: comment ? '#9a9494' : INK });
      if (highlight && highlight.line === i) {
        const at0 = s.time(highlight.at ?? ln.at) + (highlight.at === undefined ? ln.text.length / cps / s.pace : 0);
        const pH = s.p(at0, 0.4, 'out');
        const k = ln.text.indexOf(highlight.token);
        if (done && pH > 0 && k >= 0) {
          const hx = tx + cw * k - 8;
          const hw = cw * highlight.token.length + 16;
          c.save();
          c.fillStyle = '#ffffff';
          c.fillRect(hx - 2, ly - lh * 0.4, hw + 4, lh * 0.8);
          c.globalAlpha = pH;
          c.beginPath();
          c.roundRect(hx, ly - size * 0.78, hw, size * 1.56, 10);
          c.fillStyle = 'rgba(81,123,237,0.16)';
          c.fill();
          c.strokeStyle = 'rgba(81,123,237,0.5)';
          c.lineWidth = 2;
          c.stroke();
          c.restore();
          c.save();
          c.globalAlpha = pH;
          u.text(highlight.token, tx + cw * k, ly, { size, weight: 700, font: MONO, color: BLUE, check: false });
          c.restore();
        }
      }
      if (ln.tick) {
        const pt = s.p(s.time(ln.at) + ln.text.length / cps / s.pace + 0.08, 0.3, 'outBack');
        if (done && pt > 0) {
          c.save();
          c.globalAlpha = Math.min(1, pt * 2);
          u.icon('check', x + 42, ly, 34 * (0.6 + 0.4 * pt), BLUE, 3);
          c.restore();
        }
      }
    });
  });
  return { x, y: top, w, h: hh, left: x, right: x + w, top, bottom: top + hh };
}

// nodes(s, [{ id, label, icon, x, y, at }], [{ from, to, at }], { out })
// White rounded nodes joined by thin blue connectors. x and y are fractions
// (0 to 1) of the middle zone, so one layout fits every size. A node pops in on
// its `at`, a connector draws on its own `at`. Returns { id: box }.
export function nodes(s, list, links = [], { out } = {}) {
  const u = s.ui;
  const L = lay(s);
  const boxes = {};
  list.forEach((nd) => {
    const size = 30;
    const iw = nd.icon ? 56 : 0;
    const w = Math.max(210, u.measure(nd.label, size, 600) + 56 + iw);
    const h = 110;
    const cx = L.left + L.w * nd.x;
    const cy = L.zoneTop + L.zoneH * nd.y;
    boxes[nd.id] = { x: cx - w / 2, y: cy - h / 2, w, h, cx, cy };
  });
  links.forEach((ln) => {
    const a = boxes[ln.from];
    const b = boxes[ln.to];
    const edge = (p, q) => {
      const dx = q.cx - p.cx;
      const dy = q.cy - p.cy;
      const t = Math.min(dx ? p.w / 2 / Math.abs(dx) : Infinity, dy ? p.h / 2 / Math.abs(dy) : Infinity);
      return [p.cx + dx * t, p.cy + dy * t];
    };
    s.line([edge(a, b), edge(b, a)], { color: BLUE, width: 3.5, at: ln.at ?? list.find((n) => n.id === ln.to)?.at, out, sfx: false, overlap: true });
  });
  list.forEach((nd) => {
    const b = boxes[nd.id];
    s.ui.panel(b.x, b.y, b.w, b.h, { at: nd.at ?? 0, out, lift: 0.8, r: 24, rise: 18 }, () => {
      const size = 30;
      const iw = nd.icon ? 56 : 0;
      const lw = u.measure(nd.label, size, 600);
      const start = b.cx - (lw + iw) / 2;
      if (nd.icon) u.icon(nd.icon, start + 20, b.cy, 40, nd.color ?? INK);
      u.text(nd.label, start + iw, b.cy + 1, { size, weight: 600, color: INK });
    });
  });
  return boxes;
}

// logoTiles(s, [{ icon, label }], { at, stagger })
// A row of white rounded tiles with an icon (a Lucide name) and a small mono
// label, each a little tilted, popping in one after the other. Use your own
// pictures with s.image if you need real logos. Returns nothing.
export function logoTiles(s, tiles, { at = 0, stagger = 0.3, out, y, size = 190 } = {}) {
  const u = s.ui;
  const L = lay(s);
  const gap = 36;
  const n = tiles.length;
  const tile = Math.min(size, (L.w - gap * (n - 1)) / n);
  const total = tile * n + gap * (n - 1);
  const cy = y ?? L.zoneTop + L.zoneH * 0.5;
  const q = out === undefined ? 0 : s.p(out, 0.35, 'in');
  if (q >= 1) return;
  const tilt = [-4, 3, -2, 4];
  tiles.forEach((t, i) => {
    const cx = L.cx - total / 2 + tile / 2 + i * (tile + gap);
    const a = t.at ?? (typeof at === 'number' ? at + i * stagger : `${at}`);
    u.pop(a, cx, cy, () => {
      const c = s.ctx;
      c.save();
      c.globalAlpha *= 1 - q;
      c.translate(cx, cy);
      c.rotate((tilt[i % tilt.length] * Math.PI) / 180);
      c.translate(-cx, -cy);
      u.card(cx - tile / 2, cy - tile / 2, tile, tile, { r: tile * 0.24, border: '#e2dcd6', lift: 1 });
      u.icon(t.icon, cx, cy, tile * 0.42, t.color ?? INK, 2);
      c.restore();
      if (t.label) u.text(t.label.toUpperCase(), cx, cy + tile / 2 + 40, { size: 26, font: MONO, color: GREY, align: 'center', tracking: 1.5, alpha: 1 - q });
    }, { sfx: false });
  });
}

// ---------- cursor, tag, follow card ----------

// cursor(s, [{ at, x, y }, { at, x, y, dur }, { at, click: true }], { out })
// A plain blue arrow. The first key places it, each later key with x and y
// glides it there (ease in and out, `dur` 0.7 s by default), and a key with
// click: true presses (a small scale pulse, a ripple and a quiet click). Draw it
// last in the scene so it sits on top. Returns { x, y }.
export function cursor(s, keys, { out, size = 52 } = {}) {
  const ease = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
  const first = keys[0];
  const start = s.time(first.at ?? 0);
  let x = first.x;
  let y = first.y;
  let press = 0;
  const ripples = [];
  for (let i = 1; i < keys.length; i++) {
    const k = keys[i];
    const a = s.time(k.at);
    if (k.click) s.sfx('click', a, { gain: 0.6 });
    if (s.t < a) continue;
    if (k.x !== undefined) {
      const p = ease(s.clamp((s.t - a) / ((k.dur ?? 0.7) / s.pace), 0, 1));
      const dx = k.x - x;
      const dy = k.y - y;
      const arc = Math.sin(Math.PI * p) * (k.arc ?? 0.08);
      const nx = x + (k.x - x) * p - dy * arc;
      y = y + (k.y - y) * p + dx * arc;
      x = nx;
    }
    if (k.click) {
      const since = s.t - a;
      const b = since / (0.26 / s.pace);
      press = Math.max(press, b > 0 && b < 1 ? Math.sin(Math.PI * b) : 0);
      if (since >= 0 && since < 0.6 / s.pace) ripples.push({ x, y, p: since / (0.6 / s.pace) });
    }
  }
  s.draw({ at: start, out, enter: 'fade', dur: 0.25 }, (c) => {
    for (const r of ripples) {
      c.save();
      c.beginPath();
      c.arc(r.x, r.y, 8 + 52 * s.ease.out(r.p), 0, Math.PI * 2);
      c.strokeStyle = `rgba(81,123,237,${0.5 * (1 - r.p)})`;
      c.lineWidth = 4;
      c.stroke();
      c.fillStyle = `rgba(81,123,237,${0.14 * (1 - r.p)})`;
      c.fill();
      c.restore();
    }
    c.save();
    c.translate(x, y);
    const sc = (size / 24) * (1 - 0.16 * press);
    c.scale(sc, sc);
    c.shadowColor = 'rgba(40,60,120,0.35)';
    c.shadowBlur = 8 * scaleOf(c);
    c.shadowOffsetY = 3 * scaleOf(c);
    const arrow = new Path2D('M1 1 L1 19.5 L5.6 15.3 L8.7 22.4 L11.9 21 L8.9 14.1 L15 14.1 Z');
    c.lineJoin = 'round';
    c.fillStyle = BLUE;
    c.fill(arrow);
    c.shadowColor = 'transparent';
    c.strokeStyle = 'rgba(255,255,255,0.9)';
    c.lineWidth = 1.6;
    c.stroke(arrow);
    c.restore();
  });
  return { x, y };
}

// Canvas shadows are in device pixels, so they follow the scale of the transform.
function scaleOf(c) {
  const m = c.getTransform();
  return Math.hypot(m.a, m.b);
}

// tag(s, '→ replacing it?', { x, y, at, out })
// A small blue pill with white mono text, centred on x and y. Drop it near the
// cursor or an object. Returns its box.
export function tag(s, text, { x, y, at = 0, out, size = 30 } = {}) {
  const ui = s.ui;
  const w = ui.measure(text, size, 500, MONO) + 56;
  const h = size * 1.9;
  const q = out === undefined ? 0 : s.p(out, 0.3, 'in');
  if (q < 1) {
    ui.pop(at, x, y, () => {
      const c = s.ctx;
      c.save();
      c.globalAlpha *= 1 - q;
      c.shadowColor = 'rgba(81,123,237,0.45)';
      c.shadowBlur = 20 * ui.k;
      c.shadowOffsetY = 6 * ui.k;
      c.beginPath();
      c.roundRect(x - w / 2, y - h / 2, w, h, h / 2);
      c.fillStyle = BLUE;
      c.fill();
      c.shadowColor = 'transparent';
      ui.text(text, x, y + 1, { size, weight: 500, font: MONO, color: '#ffffff', align: 'center', badge: true });
      c.restore();
    }, { sfx: false });
  }
  return { x: x - w / 2, y: y - h / 2, w, h, left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 };
}

// followCard(s, { name, handle, line1, line2, at, at2 })
// The closing card for YOUR channel: the headline pair "Follow for more" /
// italic blue "AI dev news" at the top, an icon tile below it (your
// brand.logo when video.json sets one, a bell otherwise) and, when you give a
// name or a handle, a white row with them and a "Follow" pill. Leave name and
// handle empty and the row stays out: nothing is invented.
export function followCard(s, { name = '', handle = '', line1 = 'Follow for more', line2 = 'AI dev news', at = 0, at2, out } = {}) {
  const u = s.ui;
  const L = lay(s);
  headline(s, line1, line2, { tone: 'good', at, at2, out, size: 112 });
  const logo = s.engine?.config?.brand?.logo;
  const cy = L.zoneTop + L.zoneH * 0.28;
  u.pop(at, L.cx, cy, () => {
    u.card(L.cx - 100, cy - 100, 200, 200, { r: 48, border: '#e2dcd6', lift: 1.2 });
    if (logo) u.logo(L.cx, cy, 130);
    else u.icon('bell-ring', L.cx, cy, 92, BLUE, 2);
  }, { sfx: false });
  if (name || handle) {
    const rw = Math.min(L.w, 820);
    const rh = 150;
    const ry = cy + 100 + 90;
    u.panel(L.cx - rw / 2, ry, rw, rh, { at: typeof at === 'number' ? at + 0.35 : at, out, lift: 1, rise: 20 }, () => {
      const c = s.ctx;
      c.beginPath();
      c.arc(L.cx - rw / 2 + 80, ry + rh / 2, 40, 0, Math.PI * 2);
      c.fillStyle = 'rgba(81,123,237,0.14)';
      c.fill();
      u.text((name || handle).replace(/^@/, '').charAt(0).toUpperCase(), L.cx - rw / 2 + 80, ry + rh / 2 + 2, { size: 40, weight: 700, color: BLUE, align: 'center' });
      if (name) u.text(name, L.cx - rw / 2 + 142, ry + rh / 2 - (handle ? 16 : 0), { size: 40, weight: 700 });
      if (handle) u.text(handle, L.cx - rw / 2 + 142, ry + rh / 2 + (name ? 28 : 0), { size: 28, font: MONO, color: GREY });
      const bw = 170;
      c.beginPath();
      c.roundRect(L.cx + rw / 2 - 36 - bw, ry + rh / 2 - 32, bw, 64, 32);
      c.fillStyle = BLUE;
      c.fill();
      u.text('Follow', L.cx + rw / 2 - 36 - bw / 2, ry + rh / 2 + 1, { size: 32, weight: 700, color: '#ffffff', align: 'center', badge: true });
    });
  }
}

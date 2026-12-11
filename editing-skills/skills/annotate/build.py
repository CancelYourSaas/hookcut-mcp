#!/usr/bin/env python3
"""annotate: cards on a warm paper board, marks by hand. The speaker lives in a tilted photo card that springs
between positions; big bold text builds word by word as it is said; key words get a serif accent, a yellow highlighter
swipe, a hand-drawn circle or a hand-drawn underline. No full-frame footage.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md): video, start, end, out
  marks:   [{"word": "hard", "type": "highlight"}, ...]   type: serif | highlight | circle | underline
  leads:   {"word": "small grey lead text"}                 shown above the phrase that says the word
  phrases: ["word", {"at": "word", "layout": "left"}, ...]  where each phrase starts (default: sentences, <= 9 words)
  layouts: ["right", "low-left", ...]                       cycle of layouts (right left low-right low-left none)
  eye_y:   750                                              eye line of the speaker, for the card crop
"""
import html
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import Job, Comp, bare  # noqa: E402

ORANGE, RED, INK = '#D9774A', '#D9533A', '#141414'
CARD_W = 400                                   # outer width of the photo card (8 px paper edge around the photo)
# layout -> card (cx, cy, rotation, scale) or None, text box (x, y, w, h, vertical align, max font size)
LAYOUTS = {
    'right':     ((780, 820, 4, 1.0), (100, 440, 450, 760, 'center', 84)),
    'left':      ((300, 820, -4, 1.0), (530, 440, 450, 760, 'center', 84)),
    'low-right': ((730, 1150, 3, .85), (100, 300, 880, 560, 'flex-start', 84)),
    'low-left':  ((350, 1150, -3.5, .85), (100, 300, 880, 560, 'flex-start', 84)),
    'none':      (None, (100, 480, 880, 640, 'center', 100)),
}
ROTATION = ['right', 'low-left', 'left', 'low-right', 'none']
STOP = set('about after again also because been before being could does doing from have just like more most much only other '
           'over really should some such than that their them then there these they this those very want what when where '
           'which while with would your were will into'.split())
FILL = {'um', 'uh', 'uhm', 'hmm'}
LINKS = {'and', 'that', 'if', 'but', 'so', 'because', 'when', 'which', 'then'}


# ---------------------------------------------------------------- phrases
def split_long(ws, maxw=9):
    """a sentence longer than maxw words -> even pieces, broken at commas and before linking words"""
    n = math.ceil(len(ws) / maxw)
    out, lo = [], 0
    for k in range(1, n):
        target = round(k * len(ws) / n)

        def cost(b):                                    # b = number of words in the piece
            return abs(b - (target - lo)) - (2 if ws[lo + b - 1][0].endswith(',') else 0) \
                - (1.5 if bare(ws[lo + b][0]) in LINKS else 0)
        b = min(range(3, min(maxw, len(ws) - lo - 3) + 1), key=cost)
        out.append(ws[lo:lo + b])
        lo += b
    out.append(ws[lo:])
    return out


def build_phrases(j):
    ws = [x for x in j.words if bare(x[0]) and bare(x[0]) not in FILL]
    spec = j.get('phrases')
    if spec:
        cuts = []
        for it in spec:
            it = {'at': it} if isinstance(it, str) else it
            t = j.t(it['at'])
            cuts.append((next(i for i, w in enumerate(ws) if w[1] >= t - 0.001), it))
        return [(ws[a:(cuts[k + 1][0] if k + 1 < len(cuts) else len(ws))], it) for k, (a, it) in enumerate(cuts)]
    sents, cur = [], []
    for w in ws:
        cur.append(w)
        if w[0].endswith(('.', '?', '!')):
            sents.append(cur)
            cur = []
    if cur:
        sents.append(cur)
    ph = [p for s in sents for p in (split_long(s) if len(s) > 9 else [s])]
    i = 0
    while i < len(ph):                                  # one or two word phrases flash by: join them to a neighbour
        if len(ph[i]) < 3:
            if i + 1 < len(ph) and len(ph[i]) + len(ph[i + 1]) <= 10:
                ph[i:i + 2] = [ph[i] + ph[i + 1]]
                continue
            if i and len(ph[i - 1]) + len(ph[i]) <= 11:
                ph[i - 1:i + 1] = [ph[i - 1] + ph[i]]
                continue
        i += 1
    return [(p, {}) for p in ph]


# ---------------------------------------------------------------- text fitting (Inter 800 is ~0.56 em per character)
def fit(texts, w, h, smax, lead):
    """largest font size whose greedy wrap fits the box in at most 4 lines -> (size, lines)"""
    h -= 52 if lead else 0
    size = smax
    while True:
        lines, x = 1, 0.0
        for t in texts:
            ww = len(t) * .56 * size
            if x and x + .28 * size + ww > w:
                lines, x = lines + 1, 0.0
            x += (.28 * size if x else 0) + ww
        if (lines <= 4 and lines * size * 1.04 <= h and max(len(t) for t in texts) * .56 * size <= w) or size <= 54:
            return size, lines
        size -= 2


def mark_path(kind, W, H, seed):
    """hand-drawn stroke as a smoothed SVG path: kind circle (a loose, overshooting ellipse) or underline (a wavy line)"""
    r = random.Random(seed)
    if kind == 'circle':
        n, pts = 14, []
        for k in range(n + 3):
            a = math.radians(-100 + k * 360 / n * 1.0 + 12)
            f = 1 + r.uniform(-.05, .05) - (0.06 * (k - n) / 3 if k > n else 0)
            pts.append((W / 2 + W / 2 * .96 * f * math.cos(a), H / 2 + H / 2 * .9 * f * math.sin(a)))
    else:
        pts = [(W * k / 7, H * .5 + math.sin(k * 1.7) * H * .3 + r.uniform(-1.5, 1.5)) for k in range(8)]
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(pts, pts[1:])]
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f} L{mid[0][0]:.1f} {mid[0][1]:.1f}'
    for p, m in zip(pts[1:], mid[1:]):
        d += f' Q{p[0]:.1f} {p[1]:.1f} {m[0]:.1f} {m[1]:.1f}'
    return d + f' L{pts[-1][0]:.1f} {pts[-1][1]:.1f}'


def main(spec):
    j = Job(spec, 'annotate')
    c = Comp(j)
    marks = {bare(m['word']): m.get('type', 'serif') for m in j.get('marks', [])}
    leads = {bare(k): v for k, v in (j.get('leads') or {}).items()}
    cycle = j.get('layouts') or ROTATION
    phrases = build_phrases(j)
    if not phrases:
        sys.exit('no words in this stretch')

    # card crop: 4:5 window of the 1080x1920 frame, the eye line at 45% of the window
    zoom = float(j.get('zoom', 1.0))
    cw = 1080 / zoom
    chh = cw * 1.25
    top = min(max(float(j.get('eye_y', 750)) - .45 * chh, 0), 1920 - chh)
    iw = CARD_W - 16
    k = iw / cw
    vstyle = f'position:absolute;left:{-(540 - cw / 2) * k:.1f}px;top:{-top * k:.1f}px;width:{1080 * k:.1f}px;height:{1920 * k:.1f}px'
    c.css.append(f'''
#bd{{left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse at 50% 42%,#F4EFE7 0%,#F4EFE7 55%,#E9E1D3 100%)}}
#gr{{left:0;top:0;width:1080px;height:1920px;opacity:.1;mix-blend-mode:multiply;background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='360' height='360'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>") 0 0/360px 360px}}
#card{{left:0;top:0;width:{CARD_W}px;height:{iw * 1.25 + 16:.0f}px;padding:8px;background:#FFFEFA;border-radius:18px;opacity:0;
 box-shadow:0 26px 54px rgba(70,48,25,.24),0 4px 12px rgba(70,48,25,.14)}}
#card .ph{{position:relative;width:{iw}px;height:{iw * 1.25:.0f}px;border-radius:12px;overflow:hidden;background:#ddd}}
.ph{{position:absolute;visibility:hidden;display:flex;flex-direction:column}}
.tx{{color:{INK};font:800 var(--s)/1.04 'Inter';letter-spacing:-.035em}}
.w{{display:inline-block;opacity:0}}
.ld{{font:600 26px/1.2 'Inter';color:#8f877b;letter-spacing:-.01em;margin-bottom:22px;opacity:0}}
.m{{display:inline-block;position:relative;isolation:isolate}}
.m.serif{{font:italic 400 1.16em/1 'Instrument Serif';color:{ORANGE};letter-spacing:-.005em}}
.hl{{position:absolute;left:-9px;right:-9px;top:9%;bottom:0;background:rgba(246,211,107,.8);border-radius:11px;z-index:-1;
 transform-origin:0 50%;transform:scaleX(0)}}
.cs,.us{{position:absolute;overflow:visible;pointer-events:none;fill:none;stroke-linecap:round;stroke-linejoin:round}}
.cs{{left:-24px;top:-14px;width:calc(100% + 48px);height:calc(100% + 28px);z-index:2}}
.us{{left:-4px;bottom:-12px;width:calc(100% + 8px);height:20px}}
''')
    c.body.append('<div id="bd" class="a"></div><div id="gr" class="a"></div>')
    c.body.append(f'<div id="card" class="a"><div class="ph">{c.video(j.clip, vstyle, "face")}</div></div>')
    c.js.append('tl.set("#card",{xPercent:-50,yPercent:-50},0);')

    cur, prev_layout, free = None, None, 0.0      # free = when the previous phrase starts leaving
    for i, (ws, opt) in enumerate(phrases):
        t0 = max(0.0, ws[0][1] - .03)
        t_next = phrases[i + 1][0][0][1] if i + 1 < len(phrases) else None
        # words as shown: no trailing comma or full stop at the end of the phrase
        shown = [w[0] for w in ws]
        shown[-1] = shown[-1].rstrip(',.;:')
        parts = [re.match(r"^(\W*)(.*?)(\W*)$", s).groups() for s in shown]
        # one mark per marked word; a phrase with none gets its longest meaningful word in the serif
        kinds = [marks.get(bare(w[0])) for w in ws]
        if not any(kinds):
            cand = [n for n, w in enumerate(ws) if len(bare(w[0])) >= 4 and bare(w[0]) not in STOP and not bare(w[0]).isdigit()]
            if cand:
                kinds[max(cand, key=lambda n: (len(bare(ws[n][0])), n))] = 'serif'
        lead_t = next(((leads[bare(w[0])], w[1]) for w in ws if bare(w[0]) in leads), None)

        # layout: the spec's, else the cycle; a side layout that would make the text small becomes its "low" twin
        name = opt.get('layout') or cycle[i % len(cycle)]
        if name not in LAYOUTS:
            sys.exit(f'unknown layout {name}: use {", ".join(LAYOUTS)}')
        size, _ = fit([p[1] + p[2] for p in parts], LAYOUTS[name][1][2], LAYOUTS[name][1][3], LAYOUTS[name][1][5], lead_t)
        if size < 62 and name in ('right', 'left') and not opt.get('layout'):
            name = 'low-' + name
            size, _ = fit([p[1] + p[2] for p in parts], LAYOUTS[name][1][2], LAYOUTS[name][1][3], LAYOUTS[name][1][5], lead_t)
        if name == prev_layout and not opt.get('layout'):          # never the same layout twice in a row
            name = next(n for n in cycle[i % len(cycle):] + cycle if n != prev_layout and n in LAYOUTS)
            size, _ = fit([p[1] + p[2] for p in parts], LAYOUTS[name][1][2], LAYOUTS[name][1][3], LAYOUTS[name][1][5], lead_t)
        card, (x, y, w, h, va, smax) = LAYOUTS[name]

        spans = []
        for n, ((w_, t, _), (pre, core, post), kind) in enumerate(zip(ws, parts, kinds)):
            inner = html.escape(core)
            if kind == 'highlight':
                inner += f'<i class="hl" id="h{i}_{n}"></i>'
            elif kind == 'circle':
                bw, bh = len(core) * .56 * size + 48, size * 1.0 + 28
                inner += (f'<svg class="cs" viewBox="0 0 {bw:.0f} {bh:.0f}" preserveAspectRatio="none"><path id="s{i}_{n}" pathLength="100" '
                          f'd="{mark_path("circle", bw, bh, i * 50 + n)}" stroke="{ORANGE}" stroke-width="5" stroke-dasharray="100" stroke-dashoffset="100"/></svg>')
            elif kind == 'underline':
                bw = len(core) * .56 * size + 8
                inner += (f'<svg class="us" viewBox="0 0 {bw:.0f} 20" preserveAspectRatio="none"><path id="s{i}_{n}" pathLength="100" '
                          f'd="{mark_path("underline", bw, 20, i * 50 + n)}" stroke="{RED}" stroke-width="6" stroke-dasharray="100" stroke-dashoffset="100"/></svg>')
            body = f'{html.escape(pre)}<span class="m {"serif" if kind == "serif" else ""}">{inner}</span>{html.escape(post)}' if core else html.escape(pre + post)
            spans.append(f'<span class="w" id="w{i}_{n}">{body}</span>')
        lead = f'<div class="ld" id="l{i}">{html.escape(lead_t[0])}</div>' if lead_t else ''
        c.body.append(f'<div class="ph a" id="p{i}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;justify-content:{va}">{lead}'
                      f'<div class="tx" style="--s:{size}px">{" ".join(spans)}</div></div>')

        js = [f'tl.set("#p{i}",{{visibility:"visible"}},{t0:.3f});']
        if lead_t:
            js.append(f'tl.fromTo("#l{i}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:.3,ease:"power3.out"}},{max(t0, lead_t[1] - .03):.3f});')
        for n, ((w_, t, _), kind) in enumerate(zip(ws, kinds)):
            tw = max(0.0, t - .03)
            js.append(f'tl.fromTo("#w{i}_{n}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.26,ease:"power3.out"}},{tw:.3f});')
            if kind == 'highlight':
                js.append(f'tl.to("#h{i}_{n}",{{scaleX:1,duration:.32,ease:"power2.out"}},{tw + .08:.3f});')
            elif kind in ('circle', 'underline'):
                js.append(f'tl.to("#s{i}_{n}",{{strokeDashoffset:0,duration:{.38 if kind == "circle" else .3},ease:"power2.inOut"}},{tw + .06:.3f});')
        if t_next is not None:                      # the phrase gives way to the next one just before its first word
            es = min(max(t_next - .10, ws[-1][1] + .30), t_next + .05)      # a mark on the last word needs ~0.3 s to be seen
            d = .14
            nxt_free = es
            js.append(f'tl.to("#p{i}",{{opacity:0,y:-34,duration:{d:.3f},ease:"power2.in"}},{es:.3f});'
                      f'tl.set("#p{i}",{{visibility:"hidden"}},{es + d:.3f});')

        # the photo card: springs to its spot at the phrase start, pops in after a text-only phrase, shrinks away for one
        tc = max(0.0, t0 - .05, free)
        if card:
            cx, cy, rot, sc = card
            if cur:
                js.append(f'tl.to("#card",{{x:{cx},y:{cy},rotation:{rot},scale:{sc},duration:.62,ease:"back.out(1.35)"}},{tc:.3f});')
            else:
                js.append(f'tl.set("#card",{{x:{cx},y:{cy},rotation:{rot}}},{tc:.3f});'
                          f'tl.fromTo("#card",{{scale:{sc * .55:.2f},opacity:0}},{{scale:{sc},opacity:1,duration:.55,ease:"back.out(1.7)",'
                          f'immediateRender:false}},{tc:.3f});')
        elif cur:
            js.append(f'tl.to("#card",{{scale:{cur[3] * .6:.2f},opacity:0,duration:.25,ease:"power2.in"}},{tc:.3f});')
        c.js.append(''.join(js))
        cur, prev_layout, free = card, name, (nxt_free if t_next is not None else 0.0)
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

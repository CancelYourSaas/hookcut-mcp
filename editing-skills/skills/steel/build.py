#!/usr/bin/env python3
"""steel: premium dark/metallic reel. Footage full frame with chest captions (small caps lead + big serif italic key word),
huge metallic words BEHIND the speaker's head (over a dotted globe), full-screen ribbed charcoal plates, a gauge arc and a
3-step progress card, with a quick zoom-blur into and out of the plates.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md): video, start, end, out, tint (silver|gold), keys, behind, plates, gauge, steps, cap_top
"""
import html
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import Job, Comp, bare  # noqa: E402

STOP = set("""the and but that this with from they them their have has had was were are not for you your its it's i'm i'd i've we're
what when where which while would could should about because just like then than there these those into over also only really
very some more most much many such even still being been will can his her she him our out any all one two""".split())
TINTS = {  # metal gradient stops, plate base, plate light band, accent
    'silver': ('#fbfbfc 0%,#d3d6db 46%,#eceef0 51%,#8d939c 100%', '#15171a', '#2f3237', '#7cc4ff'),
    'gold': ('#fff3cf 0%,#e2b867 46%,#f6dca0 51%,#7d5719 100%', '#17120c', '#3a2f1c', '#ffc965'),
}
ICONS = ['<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
         '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6z" fill="#fff"/>',
         '<circle cx="8.5" cy="14.5" r="3.6" fill="none" stroke="#fff" stroke-width="2.2"/><path d="M11 12l8-8m-3 3l2.5 2.5" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>']


def score(w):
    b = bare(w)
    if not b or b in STOP or len(b) < 4 and not b.isdigit():
        return 0
    return len(b) + (6 if any(ch.isdigit() for ch in b) else 0) + (2 if w.endswith(('.', '?', '!')) else 0)


def autopick(ws, n, apart=2.5, taken=()):
    """strongest words (longest content words, numbers first), at least `apart` seconds from each other"""
    got = list(taken)
    out = []
    for w, t, _ in sorted(ws, key=lambda x: -score(x[0])):
        if score(w) and all(abs(t - g) >= apart for g in got) and t > 0.3:
            out.append((bare(w), t))
            got.append(t)
        if len(out) == n:
            break
    return sorted(out, key=lambda x: x[1])


def metal(text, cls, vid, top, size_cap, max_w, k=0.56, plate=False):
    """a metallic condensed word/phrase; two lines when long and it has a space. returns html with the font size fitted"""
    lines = [text]
    if len(text) > 9 and ' ' in text:
        words = text.split()
        best = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
        lines = [' '.join(words[:best]), ' '.join(words[best:])]
    size = min(size_cap, max_w / (k * max(len(x) for x in lines)))
    if plate:                                       # centre the block on y = top
        top -= size * 0.46 * len(lines)
    return (f'<div class="{cls}" id="{vid}" style="top:{top:.0f}px;font-size:{size:.0f}px"><span class="mt">'
            f'{"<br>".join(html.escape(x) for x in lines)}</span></div>'), top, size * 0.9 * len(lines)


def globe(cx, cy, r, tilt=0.35):
    dots = []
    for la in range(-84, 90, 12):
        rl = math.cos(math.radians(la))
        n = max(1, int(36 * rl))
        for i in range(n):
            lo = 2 * math.pi * i / n
            x, y, z = rl * math.sin(lo), math.sin(math.radians(la)), rl * math.cos(lo)
            y, z = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
            if z > -0.05:
                dots.append(f'<circle cx="{cx + r * x:.1f}" cy="{cy - r * y:.1f}" r="{1.4 + 2.2 * max(z, 0):.1f}" fill="#fff" opacity="{.2 + .6 * max(z, 0):.2f}"/>')
    return f'<svg id="globe" class="a hid" width="1080" height="1920" viewBox="0 0 1080 1920" style="left:0;top:0">{"".join(dots)}</svg>'


def gauge_svg(cx, cy, r):
    p = lambda th, rr: (cx + rr * math.cos(math.radians(th)), cy - rr * math.sin(math.radians(th)))
    a, b = p(160, r), p(20, r)
    d = f'M{a[0]:.1f} {a[1]:.1f}A{r} {r} 0 0 1 {b[0]:.1f} {b[1]:.1f}'
    ticks = ''.join('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#fff" stroke-width="%d" opacity=".75"/>' %
                    (*p(th, r + 16), *p(th, r + (46 if th % 30 == 10 else 32)), 4 if th % 30 == 10 else 2) for th in range(20, 161, 10))
    n0, n1 = p(160, r - 70), p(160, r + 26)
    arclen = math.radians(140) * r
    return f'''<svg id="gauge" class="a hid" width="1080" height="1920" viewBox="0 0 1080 1920" style="left:0;top:0">
<path d="{d}" fill="none" stroke="#fff" stroke-width="4" opacity=".35"/>{ticks}
<path id="garc" d="{d}" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" stroke-dasharray="{arclen:.0f}" stroke-dashoffset="{arclen:.0f}"/>
<g id="gneedle"><line x1="{n0[0]:.1f}" y1="{n0[1]:.1f}" x2="{n1[0]:.1f}" y2="{n1[1]:.1f}" stroke="#fff" stroke-width="6" stroke-linecap="round"/></g></svg>''', arclen


def cap_groups(ws, keys, maxc=22, maxw=4):
    """caption groups: (words, key_index or None). A key word ends its group so it can land under the lead line."""
    out, cur = [], []
    for w, t, _ in ws:
        b = bare(w)
        if not b:
            continue
        if cur and (len(' '.join(x for x, _ in cur + [(b, 0)])) > maxc or len(cur) >= maxw):
            out.append((cur, None))
            cur = []
        cur.append((b, t))
        if b in keys:
            out.append((cur, len(cur) - 1))
            cur = []
        elif w.endswith(('.', ',', '?', '!')) and len(cur) >= 2:
            out.append((cur, None))
            cur = []
    if cur:
        out.append((cur, None))
    return out


def main(spec):
    j = Job(spec, 'steel')
    c = Comp(j)
    tint = j.get('tint', 'silver')
    grad, base, band, acc = TINTS[tint]
    ws = j.words
    dur = c.dur
    # ---- spec with defaults: strongest word behind the head, one plate on the next strongest, serif keys on a few more
    behind = j.get('behind')
    if behind is None:
        behind = [{'word': w.upper(), 'at': w} for w, _ in autopick(ws, 1)[:1]]
    plates = j.get('plates')
    if plates is None:
        used = [j.t(b.get('at', b['word'])) for b in behind]
        plates = []
        for w, t in autopick(ws, 1, taken=used):
            i = [bare(x) for x, _, _ in ws].index(w)
            lead = ' '.join(bare(x) for x, _, _ in ws[max(0, i - 3):i]).upper()
            plates.append({'lead': lead, 'text': w.upper(), 'at': w})
    keys = j.get('keys')
    if keys is None:
        keys = [w for w, _ in autopick(ws, 3, 2.0, taken=[j.t(b.get('at', b['word'])) for b in behind])]
    keys = {bare(k) for k in keys}
    gauge, steps = j.get('gauge'), j.get('steps')
    cap_top = j.get('cap_top', 1220)
    skip = None                                     # no serif words while the steps card sits under the captions
    if steps:
        s0 = j.t(steps.get('at'), 1.0)
        skip = (s0, s0 + steps.get('dur', dur - s0))

    c.css.append(f'''
#stage{{left:0;top:0;width:1080px;height:1920px;transform-origin:50% 45%}}
.mt{{display:inline-block;transform:scaleX(.86);background:linear-gradient(180deg,{grad});-webkit-background-clip:text;background-clip:text;color:transparent}}
.bh{{position:absolute;left:-60px;width:1200px;text-align:center;font:900 330px/.92 'TikTok Sans';letter-spacing:-.01em;
 filter:drop-shadow(0 8px 22px rgba(0,0,0,.32));visibility:hidden}}
.lead{{position:absolute;left:0;width:1080px;top:{cap_top}px;text-align:center;font:600 34px/1.1 'Inter';letter-spacing:.04em;text-transform:uppercase;
 color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.6);visibility:hidden}}
.lead span{{opacity:0}}
.key{{position:absolute;left:0;width:1080px;top:{cap_top + 34}px;text-align:center;font:italic 400 112px/1.1 'Instrument Serif';color:#fff;
 text-shadow:0 4px 26px rgba(0,0,0,.55);visibility:hidden}}
.plate{{left:0;top:0;width:1080px;height:1920px;background:{base};visibility:hidden;overflow:hidden}}
.plate .ribs{{inset:0;background:repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 3px,rgba(0,0,0,.22) 3px 9px,rgba(255,255,255,0) 9px 28px)}}
.plate .band{{inset:0;clip-path:polygon(100% 0,100% 100%,0 100%);background:linear-gradient(145deg,rgba(255,255,255,0) 30%,{band} 85%)}}
.plate .edge{{inset:0;clip-path:polygon(100% 0,100% 100%,0 100%);background:linear-gradient(145deg,rgba(255,255,255,.2) 0,rgba(255,255,255,0) 7%)}}
.plate .vig{{inset:0;background:radial-gradient(ellipse at 50% 38%,rgba(0,0,0,0) 35%,rgba(0,0,0,.55) 100%)}}
.plead{{position:absolute;left:0;width:1080px;top:470px;text-align:center;font:600 34px/1.1 'Inter';letter-spacing:.06em;color:#fff;text-transform:uppercase}}
.pbig{{position:absolute;left:-60px;width:1200px;top:540px;text-align:center;font:900 200px/.9 'TikTok Sans';letter-spacing:-.01em;filter:drop-shadow(0 8px 20px rgba(0,0,0,.5))}}
.pill{{position:absolute;display:flex;align-items:center;gap:16px;padding:20px 34px 20px 24px;border-radius:34px;font:600 34px 'Inter';color:#fff;white-space:nowrap;
 background:linear-gradient(180deg,rgba(52,55,60,.92),rgba(20,21,23,.94));box-shadow:0 18px 40px rgba(0,0,0,.5),inset 0 0 0 1.5px rgba(255,255,255,.14)}}
.pill i{{width:30px;height:30px;border-radius:50%;background:radial-gradient(circle,{acc} 0 30%,rgba(255,255,255,.12) 34%);box-shadow:0 0 14px {acc}}}
#steps{{left:100px;top:1368px;width:880px;height:122px;border-radius:30px;visibility:hidden;
 background:repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 3px,rgba(0,0,0,.14) 3px 9px),linear-gradient(180deg,rgba(46,48,52,.94),rgba(17,18,20,.95));
 box-shadow:0 20px 50px rgba(0,0,0,.5),inset 0 0 0 1.5px rgba(255,255,255,.14)}}
#steps .track{{position:absolute;left:130px;width:620px;top:41px;height:4px;border-radius:2px;background:rgba(255,255,255,.18)}}
#steps .fill{{position:absolute;left:130px;width:620px;top:41px;height:4px;border-radius:2px;background:#fff;transform-origin:0 50%;transform:scaleX(0)}}
#steps .n{{position:absolute;top:18px;width:50px;height:50px;border-radius:50%;background:#26282c;box-shadow:inset 0 0 0 2px rgba(255,255,255,.22);display:flex;align-items:center;justify-content:center;opacity:.55}}
#steps .l{{position:absolute;top:82px;width:260px;margin-left:-130px;text-align:center;font:600 24px 'Inter';color:#fff;opacity:.5}}
''')
    # ---- stage: footage, behind-head layers, cutout, captions (everything a plate can cover and the zoom-blur can hit)
    c.body.append('<div id="stage" class="a">')
    c.body.append(c.video(j.clip, 'position:absolute;left:0;top:0;width:1080px;height:1920px', 'bg'))
    for i, b in enumerate(behind):
        t0 = j.t(b.get('at', b['word']))
        d = float(b.get('dur', 1.3))
        y = b.get('y', j.get('head_y', 250))
        c.body.append(metal(b['word'].upper(), 'bh', f'bh{i}', y, 330, 1000, 0.5)[0])
        c.js.append(f'tl.set("#bh{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#bh{i}",{{visibility:"hidden"}},{t0 + d:.3f});'
                    f'tl.fromTo("#bh{i}",{{scale:1.18,opacity:0,filter:"blur(14px) drop-shadow(0 8px 22px rgba(0,0,0,.32))"}},'
                    f'{{scale:1,opacity:1,filter:"blur(0px) drop-shadow(0 8px 22px rgba(0,0,0,.32))",duration:.28,ease:"power3.out"}},{t0:.3f});')
        if b.get('globe', True):
            c.body.append(globe(540, y + 120, 430).replace('id="globe"', f'id="gl{i}"'))
            c.js.append(f'tl.set("#gl{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#gl{i}",{{visibility:"hidden"}},{t0 + d:.3f});'
                        f'tl.fromTo("#gl{i}",{{scale:.9,opacity:0,rotation:-6,transformOrigin:"540px {y + 120}px"}},{{scale:1,opacity:1,rotation:6,duration:{d:.3f},ease:"sine.out"}},{t0:.3f});')
    c.body.append(c.video(j.cutout(), 'position:absolute;left:0;top:0;width:1080px;height:1920px', 'cut'))

    if gauge:
        g0, gd = j.t(gauge.get('at'), 1.0), float(gauge.get('dur', 1.6))
        cy = gauge.get('y', 720)
        svg, alen = gauge_svg(540, cy, 470)
        c.body.append(svg)
        c.js.append(f'tl.set("#gauge",{{visibility:"visible"}},{g0:.3f});tl.set("#gauge",{{visibility:"hidden"}},{g0 + gd:.3f});'
                    f'tl.fromTo("#gauge",{{opacity:0}},{{opacity:1,duration:.2}},{g0:.3f});'
                    f'tl.fromTo("#garc",{{strokeDashoffset:{alen:.0f}}},{{strokeDashoffset:0,duration:{gd - 0.2:.3f},ease:"power2.inOut"}},{g0:.3f});'
                    f'tl.fromTo("#gneedle",{{rotation:0,svgOrigin:"540 {cy}"}},{{rotation:140,svgOrigin:"540 {cy}",duration:{gd - 0.2:.3f},ease:"power2.inOut"}},{g0:.3f});'
                    f'tl.to("#gauge",{{opacity:0,duration:.2}},{g0 + gd - 0.2:.3f});')

    # ---- captions
    gi = cap_groups(ws, keys)
    for i, (g, ki) in enumerate(gi):
        t0 = max(0, g[0][1] - 0.04)
        lead_w = g if ki is None else g[:ki]
        if ki is not None and skip and skip[0] <= g[ki][1] < skip[1]:
            lead_w, ki = g, None
        t1 = max(0, gi[i + 1][0][0][1] - 0.04) if i + 1 < len(gi) else dur
        if lead_w:
            sp = ' '.join(f'<span id="w{i}_{k}">{html.escape(w)}</span>' for k, (w, _) in enumerate(lead_w))
            c.body.append(f'<div class="lead" id="ld{i}">{sp}</div>')
            c.js.append(f'tl.set("#ld{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#ld{i}",{{visibility:"hidden"}},{t1:.3f});')
            for k, (_, t) in enumerate(lead_w):
                c.js.append(f'tl.set("#w{i}_{k}",{{opacity:1}},{max(t0, t - 0.03):.3f});')
        if ki is not None:
            kw, kt = g[ki]
            t1 = min([dur, kt + 1.0] + [x[0][x[1]][1] for x in gi[i + 1:] if x[1] is not None][:1])    # the serif word lingers 1 s
            c.body.append(f'<div class="key" id="ky{i}">{html.escape(kw)}</div>')
            c.js.append(f'tl.set("#ky{i}",{{visibility:"visible"}},{kt:.3f});tl.set("#ky{i}",{{visibility:"hidden"}},{t1:.3f});'
                        f'tl.fromTo("#ky{i}",{{scale:.88,y:16,opacity:0}},{{scale:1,y:0,opacity:1,duration:.22,ease:"power2.out"}},{kt:.3f});')

    # ---- steps card (low, above the Instagram bottom zone)
    if steps:
        labels = steps.get('labels', [])[:3]
        a0, a1 = skip
        xs = [130 + 310 * k for k in range(len(labels))]
        times = [j.t(x) for x in steps['times']] if steps.get('times') else [a0 + 0.1 + k * 0.7 for k in range(len(labels))]
        nodes = ''.join(f'<div class="n" id="sn{k}" style="left:{xs[k] - 25}px"><svg width="26" height="26" viewBox="0 0 24 24">{ICONS[k]}</svg></div>'
                        f'<div class="l" id="sl{k}" style="left:{xs[k]}px">{html.escape(t)}</div>' for k, t in enumerate(labels))
        c.body.append(f'<div id="steps" class="a"><div class="track"></div><div class="fill" id="sf"></div>{nodes}</div>')
        c.js.append(f'tl.set("#steps",{{visibility:"visible"}},{a0:.3f});tl.set("#steps",{{visibility:"hidden"}},{a1:.3f});'
                    f'tl.fromTo("#steps",{{y:50,opacity:0,scale:.95}},{{y:0,opacity:1,scale:1,duration:.34,ease:"back.out(1.5)"}},{a0:.3f});')
        for k, t in enumerate(times):
            c.js.append(f'tl.to("#sn{k}",{{opacity:1,background:"#fff",duration:.2}},{t:.3f});tl.to("#sn{k} svg",{{filter:"invert(1)",duration:.2}},{t:.3f});'
                        f'tl.to("#sl{k}",{{opacity:1,duration:.2}},{t:.3f});')
            if k:
                c.js.append(f'tl.to("#sf",{{scaleX:{k / max(1, len(labels) - 1):.3f},duration:.5,ease:"power2.inOut"}},{times[k] - 0.4:.3f});')
    c.body.append('</div>')

    # ---- plates: full-screen cut-aways, zoom-blur in and out
    for i, p in enumerate(plates):
        t0 = j.t(p.get('at'))
        t1 = min(dur - 0.1, t0 + float(p.get('dur', 1.7)))
        tt = j.t(p.get('text_at'), t0 + 0.3)
        big, btop, bh = metal(str(p['text']).upper(), 'pbig', f'pbg{i}', 600, 200, 900, plate=True)
        pills = ''
        for k, lab in enumerate(p.get('pills', [])[:2]):
            x, y, rot = [(110, 1160, -7), (470, 1330, 6)][k]
            pills += f'<div class="pill" id="pl{i}_{k}" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)"><i></i>{html.escape(str(lab))}</div>'
        c.body.append(f'''<div class="plate a" id="pt{i}"><div class="a ribs" id="rb{i}"></div><div class="a band"></div><div class="a edge"></div><div class="a vig"></div>
<div class="plead" id="pld{i}" style="opacity:0;top:{btop - 80:.0f}px">{html.escape(str(p.get("lead", "")).upper())}</div>{big}{pills}</div>''')
        e = t0 + 0.14
        c.js.append(
            f'tl.to("#stage",{{scale:1.16,filter:"blur(14px)",duration:.14,ease:"power2.in"}},{t0:.3f});'
            f'tl.set("#pt{i}",{{visibility:"visible"}},{e:.3f});tl.set("#stage",{{scale:1,filter:"blur(0px)"}},{e:.3f});'
            f'tl.fromTo("#pt{i}",{{scale:1.2,filter:"blur(16px)"}},{{scale:1,filter:"blur(0px)",duration:.26,ease:"power3.out"}},{e:.3f});'
            f'tl.fromTo("#pld{i}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:.25}},{e + 0.08:.3f});'
            f'tl.fromTo("#pbg{i}",{{opacity:0,scale:.9,y:20}},{{opacity:1,scale:1,y:0,duration:.3,ease:"back.out(1.6)"}},{max(tt, e + 0.1):.3f});'
            f'tl.fromTo("#rb{i}",{{x:0}},{{x:-28,duration:{t1 - t0:.3f},ease:"none"}},{e:.3f});'
            f'tl.to("#pt{i}",{{scale:1.12,filter:"blur(16px)",duration:.14,ease:"power2.in"}},{t1 - 0.14:.3f});'
            f'tl.set("#pt{i}",{{visibility:"hidden"}},{t1:.3f});'
            f'tl.fromTo("#stage",{{scale:1.14,filter:"blur(14px)"}},{{scale:1,filter:"blur(0px)",duration:.22,ease:"power3.out"}},{t1:.3f});')
        for k in range(len(p.get('pills', [])[:2])):
            rot = (-7, 6)[k]
            c.js.append(f'tl.fromTo("#pl{i}_{k}",{{x:{-50 + 100 * k},y:70,opacity:0,rotation:{rot * 2}}},{{x:0,y:0,opacity:1,rotation:{rot},duration:.5,ease:"power3.out"}},{e + 0.25 + 0.2 * k:.3f});'
                        f'tl.to("#pl{i}_{k}",{{y:-16,duration:{max(0.3, t1 - e - 0.8):.3f},ease:"sine.inOut"}},{e + 0.8 + 0.2 * k:.3f});')
    # a fromTo that starts later must not paint its from-state at t=0
    c.js = ['const FT=(s,a,b,t)=>tl.fromTo(s,a,Object.assign(b,{immediateRender:false}),t);'] + [x.replace('tl.fromTo(', 'FT(') for x in c.js]
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

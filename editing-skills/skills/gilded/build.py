#!/usr/bin/env python3
"""gilded: dark warm cinematic reel. A giant condensed gold word sits BEHIND the speaker (over a radar dial, with an
optional gauge), karaoke captions run on the chest, key phrases flip to a big serif italic line, full-screen gold
plates build a message line by line, and a burst of confetti can land on a word.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md for every field):
  video, start, end, out
  head_top: y of the top of the hair in the source frame (shrinks the footage so the word has room)
  words: ["network", {"text": "NUMBER ONE", "at": "number"}]   behind-head words (default: one per clause)
  keys: ["number one"]      phrases shown as a big serif italic line
  plates: [{lead, lines, chip, at, dur, lines_at}]            gauge: {at, to, from}      confetti_at: "word"
"""
import html
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import KIT, Job, Comp, bare, groups  # noqa: E402

GOLD1, GOLD2, CREAM = '#F6EBD6', '#C9A86A', '#F6EBD6'
GRADE = 'brightness(.8) contrast(1.08) saturate(.9) sepia(.16) hue-rotate(-6deg)'
STOP = set('about after again also because before being could does doing from have just like more most much really '
           'should some than that their them then there these they this those through very want were what when where '
           'which while with would your were into over only other even still'.split())
_FONT = {}


def metrics(size):
    """(width of a text at `size`, baseline offset inside a line box of height `size`*1.15) for TikTok Sans 900 wdth 75"""
    from PIL import ImageFont
    if not _FONT:
        f = ImageFont.truetype(str(KIT / 'fonts' / 'TikTokSans.ttf'), 200)
        f.set_variation_by_axes([36, 75, 900, 0])
        _FONT['f'] = f
    f = _FONT['f']
    asc, desc = f.getmetrics()
    return (lambda t: f.getlength(t) * size / 200), (asc * size / 200, desc * size / 200)


def line(text, size, maxw, sx_max=.72, sx_min=.55):
    """-> (font size, scaleX) so the text fits maxw: condensed first, then smaller"""
    wf, _ = metrics(size)
    w = wf(text)
    sx = min(sx_max, maxw / w)
    if sx < sx_min:
        size, sx = size * maxw / (w * sx_min), sx_min
    return size, sx


def gline(c, vid, text, size, maxw, base_y, box_h, extra_cls=''):
    """a masked gradient line: box (overflow hidden) + the text inside, baseline at base_y. returns the html"""
    size, sx = line(text, size, maxw)
    _, (asc, desc) = metrics(size)
    top = base_y - ((box_h - (asc + desc)) / 2 + asc)
    return (f'<div class="wm a" id="{vid}m" style="top:{top:.0f}px;height:{box_h}px"><div class="wd" id="{vid}" '
            f'style="line-height:{box_h}px"><span style="font-size:{size:.0f}px;transform:scaleX({sx:.3f})">{html.escape(text)}</span>'
            f'</div></div>')


def auto_words(j):
    """one heavy word per clause, at least 1.4 s apart"""
    out, last = [], -9
    clause = []
    ws = j.words + [('.', j.dur, j.dur)]
    for w, t, _ in ws:
        b = bare(w)
        if b:
            clause.append((b, t))
        if w.endswith(('.', ',', '?', '!')) and clause:
            cand = [x for x in clause if len(x[0]) >= 4 and x[0] not in STOP and x[0].isalnum()]
            if cand:
                b, t = max(cand, key=lambda x: (len(x[0]), -x[1]))
                if t - last >= 1.4:
                    out.append((b.upper(), t))
                    last = t
            clause = []
    return out


def main(spec):
    j = Job(spec, 'gilded')
    c = Comp(j)
    dur = c.dur
    head_top = j.get('head_top')
    head_target = j.get('head_target', 560)
    s = float(j.get('shrink') or (min(1.0, max(.78, (1920 - head_target) / (1920 - head_top))) if head_top else 1.0))
    base_y = (head_target if s < 1 else j.get('word_baseline', 640)) + 55
    base_y = j.get('word_baseline', base_y)
    cap_top = j.get('caption_top', 1370)
    cx, cy = 540, 540                                      # radar centre

    c.css.append(f'''
.vid{{position:absolute;filter:{GRADE}}}
.feather{{-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 120px,#000 calc(100% - 120px),transparent 100%)}}
#top{{left:0;top:0;width:1080px;height:1100px;background:linear-gradient(180deg,rgba(12,9,6,.97) 0,rgba(12,9,6,.94) 48%,rgba(12,9,6,.5) 70%,rgba(12,9,6,0) 100%)}}
.wm{{left:0;width:1080px;overflow:hidden}}
.wd{{position:absolute;left:0;top:0;width:1080px;display:flex;justify-content:center;visibility:hidden;white-space:nowrap;
  font-family:'TikTok Sans';font-weight:900;font-variation-settings:'wdth' 75,'wght' 900}}
.wd span{{display:inline-block;background:linear-gradient(180deg,{CREAM} 25%,{GOLD2} 100%);-webkit-background-clip:text;background-clip:text;
  color:transparent;filter:drop-shadow(0 6px 22px rgba(0,0,0,.45))}}
.sweep{{left:{cx - 640}px;top:{cy - 640}px;width:1280px;height:1280px;border-radius:50%;opacity:.55;
  background:conic-gradient(from 0deg,rgba(246,235,214,0) 0deg,rgba(246,235,214,0) 292deg,rgba(246,235,214,.22) 356deg,rgba(255,250,236,.55) 360deg);
  -webkit-mask-image:radial-gradient(circle,#000 0,#000 40%,transparent 72%)}}
.cap{{left:0;width:1080px;text-align:center;visibility:hidden;white-space:nowrap;font:700 40px/1 'Inter';letter-spacing:.05em;
  text-transform:uppercase;text-shadow:0 2px 14px rgba(0,0,0,.75),0 0 3px rgba(0,0,0,.6)}}
.cap span{{color:rgba(255,255,255,.42)}}
.key{{left:0;width:1080px;text-align:center;visibility:hidden;white-space:nowrap;font:italic 400 88px/1 'Instrument Serif';color:{CREAM};
  text-shadow:0 3px 22px rgba(0,0,0,.7)}}
.pl{{left:0;top:0;width:1080px;height:1920px;visibility:hidden;overflow:hidden;
  background:radial-gradient(ellipse 62% 34% at 50% 50%,#2a1d10 0,#1b130a 55%,#0d0b09 100%)}}
.pl .dots{{inset:0;background:radial-gradient(rgba(246,235,214,.13) 1.3px,transparent 1.8px) 0 0/15px 15px;
  -webkit-mask-image:radial-gradient(ellipse 80% 60% at 50% 50%,#000 20%,transparent 100%)}}
.lead{{left:0;width:1080px;text-align:center;font:700 30px/1 'Inter';letter-spacing:.1em;color:{CREAM};text-transform:uppercase;visibility:hidden}}
.chip{{left:0;width:1080px;display:flex;justify-content:center;visibility:hidden}}
.chip div{{display:flex;align-items:center;gap:14px;padding:14px 26px 14px 18px;border-radius:40px;background:rgba(14,11,8,.85);
  border:1.5px solid rgba(201,168,106,.5);box-shadow:0 0 30px rgba(201,168,106,.25);font:600 36px/1 'Inter';color:{CREAM}}}
.cf{{left:0;top:0;width:14px;height:8px;visibility:hidden}}
''')

    # ---- footage: warm, darker, shrunk if the word needs room, dark top gradient
    full = 'left:0;top:0;width:1080px;height:1920px'
    if s < 1:
        c.body.append(c.video(j.clip, f'{full};filter:{GRADE} blur(22px);transform:scale(1.18)', 'bgb', cls='a'))
        box = f'left:{540 * (1 - s):.1f}px;top:{1920 * (1 - s):.1f}px;width:{1080 * s:.1f}px;height:{1920 * s:.1f}px'
        cls = 'vid feather'
    else:
        box, cls = full, 'vid'
    c.body.append(c.video(j.clip, box, 'bg', cls=cls))
    c.body.append('<div id="top" class="a"></div>')

    # ---- radar: concentric circles, dots, rotating sweep wedge
    rings = ''.join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{CREAM}" stroke-opacity="{o}" stroke-width="1.6"/>'
                    for r, o in ((120, .34), (250, .3), (380, .26), (510, .22), (640, .18)))
    rng = random.Random(5)
    dots = ''.join(f'<circle cx="{cx + r * math.cos(a):.0f}" cy="{cy + r * math.sin(a):.0f}" r="{rr}" fill="{CREAM}" fill-opacity=".7"/>'
                   for r, a, rr in ((250, -2.3, 5), (380, -.6, 4), (510, 2.4, 6), (120, .9, 4)))
    c.body.append(f'<svg id="radar" class="a" style="left:0;top:0;opacity:.7" width="1080" height="1300" viewBox="0 0 1080 1300">{rings}'
                  f'<line x1="{cx - 640}" y1="{cy}" x2="{cx + 640}" y2="{cy}" stroke="{CREAM}" stroke-opacity=".14"/>'
                  f'<line x1="{cx}" y1="{cy - 640}" x2="{cx}" y2="{cy + 640}" stroke="{CREAM}" stroke-opacity=".14"/>{dots}</svg>'
                  f'<div id="sweep" class="a sweep"></div>')
    c.js.append(f'tl.fromTo("#sweep",{{rotation:-40}},{{rotation:{360 * dur / 3.2 - 40:.0f},duration:{dur:.3f},ease:"none"}},0);'
                f'tl.fromTo("#radar",{{autoAlpha:0}},{{autoAlpha:.7,duration:.5}},0);')

    # ---- gauge (optional): arc + ticks over the head, needle sweeps on a word
    g = j.get('gauge')
    if g:
        gx, gy, gr = 540, base_y + 40, 430
        a0, a1 = -62, 62
        pt = lambda r, d: (gx + r * math.sin(math.radians(d)), gy - r * math.cos(math.radians(d)))
        sx_, sy_ = pt(gr, a0)
        ex_, ey_ = pt(gr, a1)
        arc = f'M{sx_:.1f} {sy_:.1f} A{gr} {gr} 0 0 1 {ex_:.1f} {ey_:.1f}'
        ticks = ''
        for k in range(0, 21):
            d = a0 + k * (a1 - a0) / 20
            x1, y1 = pt(gr + 14, d)
            x2, y2 = pt(gr + (44 if k % 5 == 0 else 28), d)
            ticks += f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{CREAM}" stroke-width="{3 if k % 5 == 0 else 2}" stroke-opacity=".8"/>'
        c.body.append(f'<svg id="gauge" class="a" style="left:0;top:0;visibility:hidden" width="1080" height="1300" viewBox="0 0 1080 1300">'
                      f'<path d="{arc}" fill="none" stroke="{CREAM}" stroke-opacity=".22" stroke-width="10" stroke-linecap="round"/>'
                      f'<path id="garc" d="{arc}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" fill="none" stroke="#FFF6E2" stroke-width="10" stroke-linecap="round"/>'
                      f'{ticks}<g id="needle"><line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy - gr + 18}" stroke="#FFF6E2" stroke-width="3.5"/>'
                      f'<circle cx="{gx}" cy="{gy}" r="9" fill="#FFF6E2"/></g></svg>')
        ga = j.t(g.get('at'))
        gend = j.t(g.get('until'), ga + 2.4)
        f0, f1 = float(g.get('from', a0 + 6)), float(g.get('to', 40))
        frac = (f1 - a0) / (a1 - a0)
        c.js.append(f'tl.set("#gauge",{{visibility:"visible"}},{ga - .3:.3f});tl.fromTo("#gauge",{{autoAlpha:0}},{{autoAlpha:1,duration:.3}},{ga - .3:.3f});'
                    f'tl.fromTo("#needle",{{rotation:{f0},svgOrigin:"{gx} {gy}"}},{{rotation:{f1},svgOrigin:"{gx} {gy}",duration:1.0,ease:"back.out(1.4)"}},{ga:.3f});'
                    f'tl.to("#garc",{{strokeDashoffset:{100 - 100 * frac:.1f},duration:1.0,ease:"power3.out"}},{ga:.3f});'
                    f'tl.to("#gauge",{{autoAlpha:0,duration:.35}},{gend:.3f});')

    # ---- the giant word behind the head
    spec_words = j.get('words')
    if spec_words is None:
        items = auto_words(j)
    else:
        items = []
        for w in spec_words:
            w = {'at': w} if isinstance(w, str) else w
            items.append(((w.get('text') or w['at']).upper(), j.t(w['at'])))
        items.sort(key=lambda x: x[1])
    wsize = j.get('word_size', 290)
    for i, (text, t) in enumerate(items):
        c.body.append(gline(c, f'bw{i}', text, wsize, 940, base_y, 360))
        out_t = items[i + 1][1] if i + 1 < len(items) else None
        c.js.append(f'tl.set("#bw{i}",{{visibility:"visible"}},{t:.3f});tl.fromTo("#bw{i}",{{y:380}},{{y:0,duration:.5,ease:"expo.out"}},{t:.3f});')
        if out_t is not None:
            c.js.append(f'tl.to("#bw{i}",{{y:-380,duration:.2,ease:"power3.in"}},{out_t - .12:.3f});tl.set("#bw{i}",{{visibility:"hidden"}},{out_t + .09:.3f});')

    # ---- speaker on top (same grade)
    cut = j.cutout()
    if s < 1:
        c.body.append(c.video(cut, box, 'cut', cls=cls))
    else:
        c.body.append(c.video(cut, full, 'cut', cls=cls))

    # ---- captions: key phrases -> serif, everything else karaoke
    keys = j.get('keys') or []
    key_spans = []
    for k in keys:
        n = len(str(k).split())
        t0 = j.t(k)
        i0 = next(i for i, (w, t, _) in enumerate(j.words) if abs(t - t0) < 1e-3 and bare(w) == bare(str(k).split()[0]))
        key_spans.append((i0, i0 + n))
    skip = {i for a, b in key_spans for i in range(a, b)}
    rest = [w for i, w in enumerate(j.words) if i not in skip]
    gs = groups(rest, 4, 24)
    for i, gr_ in enumerate(gs):
        t0 = max(0, gr_[0][1] - .04)
        t1 = min(gs[i + 1][0][1] - .04 if i + 1 < len(gs) else dur, gr_[-1][1] + .75)
        spans = ' '.join(f'<span id="cw{i}_{k}">{html.escape(w)}</span>' for k, (w, _) in enumerate(gr_))
        c.body.append(f'<div class="cap a" id="cg{i}" style="top:{cap_top}px">{spans}</div>')
        c.js.append(f'tl.set("#cg{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#cg{i}",{{visibility:"hidden"}},{t1:.3f});')
        for k, (w, t) in enumerate(gr_):
            c.js.append(f'tl.set("#cw{i}_{k}",{{color:"#fff"}},{max(t0, t - .02):.3f});')
    for n, (a, b) in enumerate(key_spans):
        t0 = max(0, j.words[a][1] - .04)
        t1 = min(j.words[b - 1][2] + .5, j.words[b][1] if b < len(j.words) else dur)
        txt = ' '.join(bare(w) for w, _, _ in j.words[a:b])
        c.body.append(f'<div class="key a" id="ky{n}" style="top:{cap_top + 58}px">{html.escape(txt)}</div>')
        c.js.append(f'tl.set("#ky{n}",{{visibility:"visible"}},{t0:.3f});tl.set("#ky{n}",{{visibility:"hidden"}},{max(t1, t0 + .6):.3f});'
                    f'tl.fromTo("#ky{n}",{{y:26,autoAlpha:0}},{{y:0,autoAlpha:1,duration:.28,ease:"power3.out"}},{t0:.3f});')

    # ---- plates: dark warm full screen, lead + gold lines + chip
    for n, p in enumerate(j.get('plates') or []):
        pa = j.t(p['at'])
        pd = float(p.get('dur', 2.2))
        lines = p.get('lines') or []
        la = p.get('lines_at') or []
        step = (pd - .9) / max(1, len(lines) + (1 if p.get('chip') else 0))
        lh, ytop = 190, 860 - (len(lines) * 190) // 2
        inner = '<div class="a dots"></div>'
        if p.get('lead'):
            inner += f'<div class="lead a" id="pl{n}ld" style="top:{ytop - 90}px">{html.escape(p["lead"])}</div>'
        for k, ln in enumerate(lines):
            inner += gline(c, f'pl{n}l{k}', ln.upper(), 200, 920, ytop + k * lh + 150, lh + 20)
        if p.get('chip'):
            star = '<svg width="36" height="36" viewBox="0 0 24 24"><path d="M12 2l2.9 6.9 7.1.6-5.4 4.7 1.7 7.1L12 17.6 5.7 21.3l1.7-7.1L2 9.5l7.1-.6z" fill="#F2C766"/></svg>'
            inner += f'<div class="chip a" id="pl{n}ch" style="top:{ytop + len(lines) * lh + 40}px"><div>{star}{html.escape(p["chip"])}</div></div>'
        c.body.append(f'<div class="pl a" id="pl{n}">{inner}</div>')
        js = (f'tl.set("#pl{n}",{{visibility:"visible"}},{pa:.3f});tl.fromTo("#pl{n}",{{autoAlpha:0}},{{autoAlpha:1,duration:.2}},{pa:.3f});'
              f'tl.to("#pl{n}",{{autoAlpha:0,duration:.22}},{pa + pd:.3f});tl.set("#pl{n}",{{visibility:"hidden"}},{pa + pd + .23:.3f});')
        if p.get('lead'):
            js += f'tl.set("#pl{n}ld",{{visibility:"visible"}},{pa + .12:.3f});tl.fromTo("#pl{n}ld",{{y:14,autoAlpha:0}},{{y:0,autoAlpha:1,duration:.3}},{pa + .12:.3f});'
        for k in range(len(lines)):
            t = j.t(la[k]) if k < len(la) else pa + .4 + k * step
            js += (f'tl.set("#pl{n}l{k}",{{visibility:"visible"}},{t:.3f});tl.fromTo("#pl{n}l{k}",{{y:230}},{{y:0,duration:.5,ease:"expo.out"}},{t:.3f});')
        if p.get('chip'):
            t = j.t(p['chip_at']) if p.get('chip_at') else pa + .5 + len(lines) * step
            js += (f'tl.set("#pl{n}ch",{{visibility:"visible"}},{t:.3f});tl.fromTo("#pl{n}ch",{{x:-160,autoAlpha:0}},{{x:0,autoAlpha:1,duration:.4,ease:"power3.out"}},{t:.3f});')
        c.js.append(js)

    # ---- confetti burst on a word
    if j.get('confetti_at'):
        ca = j.t(j.get('confetti_at'))
        rg = random.Random(11)
        for k in range(70):
            col = rg.choice(['#F6D58E', '#E3B65C', '#C9A86A', '#FFF3D6', '#B8893A'])
            w_, h_ = rg.randint(7, 15), rg.randint(4, 8)
            x0, y0 = 540 + rg.randint(-120, 120), base_y - 120
            dx, dy = rg.randint(-480, 480), -rg.randint(100, 380)
            c.body.append(f'<div class="cf a" id="cf{k}" style="background:{col};width:{w_}px;height:{h_}px;left:{x0}px;top:{y0}px"></div>')
            c.js.append(f'tl.set("#cf{k}",{{visibility:"visible"}},{ca:.3f});'
                        f'tl.to("#cf{k}",{{x:{dx},y:{dy},rotation:{rg.randint(-200, 200)},duration:.5,ease:"power2.out"}},{ca:.3f});'
                        f'tl.to("#cf{k}",{{x:{dx + rg.randint(-80, 80)},y:{dy + rg.randint(700, 1100)},rotation:{rg.randint(-500, 500)},autoAlpha:0,duration:1.5,ease:"power1.in"}},{ca + .5:.3f});')
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

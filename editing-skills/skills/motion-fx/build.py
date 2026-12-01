#!/usr/bin/env python3
"""motion-fx: independent motion-graphics effects (buildarcAi design language) on top of a talking-head clip,
rendered with HyperFrames. Every effect is its own `type`, anchored to spoken words.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md): {"video", "start", "end", "out", "captions": true|false, "effects": [{"type": ..., "at": "word", ...}]}
"""
import html
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'kit'))
from reel import Job, Comp, bare, chunks, karaoke, parse_number, rich  # noqa: E402
import blocks  # noqa: E402

INK, RED, BLUE, GREY = '#1b1b1b', '#e75151', '#517bed', '#bdb6af'
NEWS_BLUE, NEWS_RED = '#1b6fe7', '#e03131'
TONE = {'red': RED, 'blue': BLUE}
SOFT = '0 22px 50px rgba(40,25,15,.18)'

CSS = f"""
@font-face{{font-family:'JB';font-weight:500;src:url(FONT_JB500) format('woff2')}}
@font-face{{font-family:'JB';font-weight:700;src:url(FONT_JB700) format('woff2')}}
.plate{{background:rgba(255,255,255,.92);border-radius:28px;box-shadow:{SOFT}}}
.hd{{left:0;width:1080px;text-align:center;visibility:hidden}}
.hd .in{{display:inline-block}} .hd .in.plate{{padding:16px 48px 24px}}
.hd .h1,.hd .h2{{font:400 var(--s)/1.0 'Instrument Serif';color:{INK};letter-spacing:-.01em;white-space:nowrap}}
.hd .h2{{font-style:italic}} .hd em{{font-style:italic}}
.kick{{left:0;width:1080px;text-align:center;visibility:hidden}}
.kick span{{display:inline-block;font:700 32px/1 'JB';letter-spacing:.08em;text-transform:uppercase;padding:16px 30px;border-radius:32px}}
.kick .red{{background:{RED};color:#fff}} .kick .blue{{background:#dce8fc;color:{NEWS_BLUE}}}
.pills{{left:0;width:1080px;display:flex;justify-content:center;gap:12px;visibility:hidden}}
.pl{{font:700 25px/1 'JB';letter-spacing:.06em;color:#8f8882;background:#fff;border:2px solid #d7d0ca;border-radius:25px;
  height:50px;min-width:50px;padding:0 10px;display:flex;align-items:center;justify-content:center}}
.pl.on{{background:{INK};border-color:{INK};color:#fff;padding:0 22px}}
.dark{{left:90px;width:900px;height:500px;border-radius:26px;background:#1b1b1b;box-shadow:0 34px 70px rgba(40,25,15,.3);visibility:hidden;overflow:hidden}}
.dark .tile{{position:absolute;left:44px;top:44px;width:76px;height:76px;border-radius:18px;background:#fff;display:grid;place-items:center}}
.dark .ct{{position:absolute;left:142px;top:44px;font:700 40px/1.1 'Inter';color:#fff}}
.dark .cs{{position:absolute;left:142px;top:96px;font:500 24px 'JB';color:#8e8a86}}
.dark .st{{position:absolute;right:40px;top:52px;font:700 22px 'JB';letter-spacing:.08em;color:#cfcac5;border:2px solid #5b5754;border-radius:22px;padding:8px 18px}}
.dark svg{{position:absolute;overflow:visible;filter:drop-shadow(0 0 10px rgba(231,81,81,.85))}}
.dark .cn{{position:absolute;right:48px;bottom:84px;font:400 170px/1 'Instrument Serif';color:{RED}}}
.dark .lbl{{position:absolute;right:48px;bottom:40px;font:500 24px 'JB';letter-spacing:.14em;color:#8e8a86;text-transform:uppercase}}
.code{{left:100px;width:880px;border-radius:22px;background:#fff;box-shadow:{SOFT};padding:70px 46px 40px;visibility:hidden}}
.code .tab{{position:absolute;left:36px;top:-22px;background:{BLUE};color:#fff;font:700 24px/1 'JB';padding:11px 20px;border-radius:12px}}
.code .row{{font:500 40px/1.75 'JB';color:{INK};white-space:nowrap;display:flex;align-items:center}}
.code .hl{{font-weight:700;color:{BLUE};background:rgba(81,123,237,.12);border:2px solid rgba(81,123,237,.5);border-radius:8px;padding:0 6px}}
.code .tick{{font-style:normal;color:{BLUE};font-weight:700;margin-right:18px}}
#cursor{{left:0;top:0;visibility:hidden;filter:drop-shadow(0 6px 10px rgba(30,60,160,.35))}}
.tag{{left:0;top:0;visibility:hidden}}
.tag span{{display:inline-block;background:{BLUE};color:#fff;font:700 28px/1 'JB';padding:12px 22px;border-radius:30px;box-shadow:0 10px 24px rgba(81,123,237,.35);white-space:nowrap}}
.big{{left:0;width:1080px;text-align:center;visibility:hidden}}
.big .in{{display:inline-block}} .big .in.plate{{padding:10px 56px 26px}}
.big .bn{{font:900 var(--s)/1 'Inter';color:{NEWS_BLUE};letter-spacing:-.03em;-webkit-text-stroke:3px {NEWS_BLUE}}}
.big .bl{{font:700 28px/1 'JB';letter-spacing:.16em;color:#7f8593;text-transform:uppercase;margin-top:10px}}
.kw{{left:0;width:1080px;text-align:center;visibility:hidden;white-space:nowrap;font:800 58px/1 'Inter';color:#fff;text-transform:uppercase;
  letter-spacing:-.01em;text-shadow:0 3px 0 rgba(0,0,0,.55),0 4px 22px rgba(0,0,0,.65)}}
.kw .kb{{display:inline-block;padding:4px 16px 8px;margin:0 2px;color:#fff;text-shadow:none;background:{NEWS_BLUE}}}
.kw .kb.bad{{background:{NEWS_RED}}}
.strk{{left:0;width:1080px;text-align:center;visibility:hidden}}
.strk .in{{display:inline-block;position:relative;padding:18px 48px 24px;font:900 96px/1 'Inter';color:{INK};letter-spacing:-.02em;text-transform:uppercase;
  -webkit-text-stroke:2px {INK};white-space:nowrap}}
.strk .ln{{position:absolute;left:18px;right:18px;top:50%;height:13px;margin-top:-6px;background:{NEWS_RED};border-radius:7px;transform-origin:0 50%}}
.stamp{{left:0;top:0;visibility:hidden}}
.stamp span{{display:inline-block;font:700 76px/1 'JB';letter-spacing:.06em;color:{NEWS_RED};border:10px solid {NEWS_RED};border-radius:18px;padding:16px 30px 20px;
  background:rgba(255,255,255,.82);white-space:nowrap;text-transform:uppercase}}
#bk{{left:0;top:0;width:1080px;height:1920px}}
#pan{{border-radius:56px;overflow:hidden;background:#222;box-shadow:0 30px 70px rgba(40,30,20,.3)}}
.blob{{border-radius:50%}}
"""

CURSOR = (f'<svg width="46" height="46" viewBox="0 0 24 24"><path d="M4 2l15 9-6.5 1.6L9.8 19z" fill="{BLUE}" '
          'stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>')
ENVELOPE = ('<svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#1b1b1b" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>')


# ---------------------------------------------------------------- shared helpers
class Fx:
    """what every effect needs: the job, the comp, whether a ground is used, unique ids and enter/leave motion"""

    def __init__(self, j, c, ground):
        self.j, self.c, self.ground, self.n = j, c, ground, 0

    def uid(self, p):
        self.n += 1
        return f'{p}{self.n}'

    def win(self, e, length=None, at_default=0.0):
        """(start, end) in seconds from "at" / "until"; without "until" the effect lasts `length` s (or to the end)"""
        t0 = self.j.t(e.get('at'), at_default)
        t1 = self.j.t(e['until']) if e.get('until') is not None else (min(self.c.dur, t0 + length) if length else self.c.dur)
        return t0, max(t1, t0 + 0.3)

    def enter(self, i, t, y=24, d=0.4, scale=None, blur=None):
        fr, to = {'autoAlpha': 0, 'y': y}, {'autoAlpha': 1, 'y': 0, 'duration': d, 'ease': 'power3.out'}
        if scale:
            fr['scale'], to['scale'] = scale, 1
        if blur:
            fr['filter'], to['filter'] = f'blur({blur}px)', 'blur(0px)'
        self.c.js.append(f'tl.fromTo("#{i}",{json.dumps(fr)},{json.dumps(to)},{t:.3f});')

    def leave(self, i, t1):
        if t1 < self.c.dur - 0.05:
            self.c.js.append(f'tl.to("#{i}",{{autoAlpha:0,duration:.2}},{max(0, t1 - 0.2):.3f});')

    def plate(self):
        return '' if self.ground else ' plate'


def first_word_time(j, text, default):
    try:
        return j.t(re.sub(r'[*]', '', text).split()[0])
    except (ValueError, IndexError):
        return default


# ---------------------------------------------------------------- effects: text
def headline(x, e):
    j, c = x.j, x.c
    t0, t1 = x.win(e)
    tone = TONE.get(e.get('tone', 'blue'), BLUE)
    size = e.get('size', 128 if x.ground else 100)
    i = x.uid('hd')
    c.body.append(f'<div id="{i}" class="a hd" style="top:{e.get("y", 300 if x.ground else 240)}px;--s:{size}px"><div class="in{x.plate()}">'
                  f'<div class="h1">{rich(e["l1"])}</div><div class="h2" style="color:{tone}">{rich(e.get("l2", ""))}</div></div></div>')
    c.js.append(f'tl.set("#{i}",{{autoAlpha:1}},{t0:.3f});')
    c.js.append(f'tl.fromTo("#{i} .h1",{{autoAlpha:0,y:24,filter:"blur(14px)"}},{{autoAlpha:1,y:0,filter:"blur(0px)",duration:.5,ease:"power3.out"}},{t0:.3f});')
    if e.get('l2'):
        t2 = max(t0 + 0.3, j.t(e['l2_at']) if e.get('l2_at') is not None else first_word_time(j, e['l2'], t0 + 0.6) - 0.1)
        c.js.append(f'tl.fromTo("#{i} .h2",{{autoAlpha:0,y:24,filter:"blur(16px)"}},{{autoAlpha:1,y:0,filter:"blur(0px)",duration:.55,ease:"power3.out"}},{t2:.3f});')
    x.leave(i, t1)


def kicker(x, e):
    t0, t1 = x.win(e)
    tone = 'red' if e.get('tone', 'red') == 'red' else 'blue'
    i = x.uid('kk')
    x.c.body.append(f'<div id="{i}" class="a kick" style="top:{e.get("y", 236)}px"><span class="{tone}">● {html.escape(e["text"])}</span></div>')
    x.enter(i, t0, y=-12, d=0.35, scale=0.85)
    x.leave(i, t1)


def chapters(x, e):
    c, names, steps = x.c, e['names'], e['steps']
    for k, s in enumerate(steps):
        t0 = x.j.t(s['at'])
        t1 = x.j.t(steps[k + 1]['at']) if k + 1 < len(steps) else x.win({'until': e.get('until')})[1]
        cur = s['chapter']
        row = ''.join(f'<div class="pl on">{n:02d} · {html.escape(names[n - 1])}</div>' if n == cur else f'<div class="pl">{n:02d}</div>'
                      for n in range(1, len(names) + 1))
        i = x.uid('ch')
        c.body.append(f'<div id="{i}" class="a pills" style="top:{e.get("y", 236)}px">{row}</div>')
        if k == 0:
            x.enter(i, t0, y=-12, d=0.35)
        else:
            c.js.append(f'tl.set("#{i}",{{autoAlpha:1}},{t0:.3f});')
        c.js.append(f'tl.set("#{i}",{{autoAlpha:0}},{t1:.3f});' if k + 1 < len(steps) else '')
        if k + 1 == len(steps):
            x.leave(i, t1)


def strike(x, e):
    c = x.c
    t_hit = x.j.t(e['at'])
    t_show = x.j.t(e['show_at']) if e.get('show_at') is not None else max(0, t_hit - 0.7)
    t1 = x.win({'until': e.get('until')})[1]
    i = x.uid('sk')
    c.body.append(f'<div id="{i}" class="a strk" style="top:{e.get("y", 330)}px"><div class="in plate">{html.escape(e["text"])}<div class="ln"></div></div></div>')
    x.enter(i, t_show, y=26, d=0.4)
    c.js.append(f'tl.set("#{i} .ln",{{rotation:-3,scaleX:0}},0);tl.to("#{i} .ln",{{scaleX:1,duration:.28,ease:"power3.inOut"}},{t_hit:.3f});'
                f'tl.to("#{i} .in",{{color:"#8a8f9c",webkitTextStrokeColor:"#8a8f9c",duration:.3}},{t_hit + 0.15:.3f});')
    x.leave(i, t1)


def stamp(x, e):
    t0, t1 = x.win(e)
    i = x.uid('st')
    x.c.body.append(f'<div id="{i}" class="a stamp"><span>{html.escape(e["text"])}</span></div>')
    cx, cy = e.get('x', 540), e.get('y', 900)
    x.c.js.append(f'tl.set("#{i}",{{xPercent:-50,yPercent:-50,x:{cx},y:{cy}}},0);'
                  f'tl.fromTo("#{i}",{{autoAlpha:0,scale:1.6,rotation:-2}},{{autoAlpha:1,scale:1,rotation:-9,duration:.16,ease:"power4.in"}},{t0:.3f});'
                  f'tl.fromTo("#{i}",{{y:{cy}}},{{y:{cy + 8},duration:.05,yoyo:true,repeat:1}},{t0 + 0.16:.3f});')
    x.leave(i, t1)


def big_number(x, e):
    t0, t1 = x.win(e)
    m = re.match(r'^(\D*?)([\d,]+(?::\d\d)?)(.*)$', str(e['value']).strip())
    pre, num, suf = (m.groups() if m else ('', None, ''))
    parsed = parse_number(num) if num else None
    i = x.uid('bg')
    size = e.get('size', 260)
    start_txt = html.escape(str(e['value'])) if not parsed else f'{html.escape(pre)}0{html.escape(suf)}'
    x.c.body.append(f'<div id="{i}" class="a big" style="top:{e.get("y", 560)}px;--s:{size}px"><div class="in{x.plate()}">'
                    f'<div class="bn" id="{i}n">{start_txt}</div><div class="bl">{html.escape(e.get("label", ""))}</div></div></div>')
    x.enter(i, t0, y=30, d=0.4, scale=0.9)
    if parsed:
        v, kind = parsed
        fmt = {'time': "Math.floor(s/60)+':'+String(s%60).padStart(2,'0')", 'comma': "s.toLocaleString('en-US')"}.get(kind, 'String(s)')
        x.c.js.append(f'const {i}c={{v:0}};tl.to({i}c,{{v:{v},duration:.7,ease:"power2.out",onUpdate:()=>{{const s=Math.round({i}c.v);'
                      f'document.getElementById("{i}n").textContent={json.dumps(pre)}+{fmt}+{json.dumps(suf)};}}}},{t0:.3f});')
    x.leave(i, t1)


def keyword_captions(x, e):
    c, j = x.c, x.j
    marks = [('key', [bare(w) for w in str(k).split()]) for k in e.get('keys', [])] + \
            [('bad', [bare(w) for w in str(k).split()]) for k in e.get('bad', [])]
    cs = chunks(j.words, maxc=20, maxw=4)
    for n, ch in enumerate(cs):
        ws = [w for w, _ in ch]
        kind = [None] * len(ws)
        for k, toks in marks:
            for s in range(len(ws) - len(toks) + 1):
                if ws[s:s + len(toks)] == toks:
                    kind[s:s + len(toks)] = [k] * len(toks)
        for s, w in enumerate(ws):                         # numbers are blue
            if kind[s] is None and w.replace(',', '').isdigit():
                kind[s] = 'key'
        out, s = [], 0
        while s < len(ws):
            e2 = s
            while e2 + 1 < len(ws) and kind[e2 + 1] == kind[s]:
                e2 += 1
            txt = html.escape(' '.join(ws[s:e2 + 1]))
            out.append(txt if kind[s] is None else f'<span class="kb{" bad" if kind[s] == "bad" else ""}">{txt}</span>')
            s = e2 + 1
        t0 = max(0, ch[0][1] - 0.04)
        t1 = max(cs[n + 1][0][1] - 0.04, t0 + 0.3) if n + 1 < len(cs) else c.dur
        i = f'kw{n}'
        c.body.append(f'<div id="{i}" class="a kw" style="top:{e.get("y", 1400)}px">{" ".join(out)}</div>')
        c.js.append(f'tl.set("#{i}",{{autoAlpha:1}},{t0:.3f});tl.set("#{i}",{{autoAlpha:0}},{t1:.3f});'
                    f'tl.fromTo("#{i}",{{scale:.9}},{{scale:1,duration:.16,ease:"back.out(2)"}},{t0:.3f});')


def block_captions(x, e):
    """a HyperFrames registry caption-style component (blocks.py), rewritten for this clip, mounted over the footage"""
    c, j = x.c, x.j
    name = e['name'] if e['name'].startswith('caption-') else 'caption-' + e['name']
    src = blocks.fetch(name).read_text()
    ws = blocks.spoken(j.words)
    y = e.get('y', 1400)
    kw = dict(y=y, size=e.get('size', 1.0), assets=c.asset)
    if name in blocks.PARALLAX:
        # the red word goes BEHIND the speaker (cut-out between the two mounts), the white words in front
        mounts = [('behind', 10), ('front', 50)]
    else:
        mounts = [(None, 50)]
    for layer, z in mounts:
        html_, t0 = blocks.adapt(name, src, ws, c.dur, layer=layer, **kw)
        tag = f'{name}-{layer}' if layer else name
        f = j.work / f'{tag}.adapted.html'
        f.write_text(html_)
        t0 = max(0.0, t0 - 0.05)
        if name in blocks.CAMERA:      # the camera frame is a strip under the chin, not the whole screen
            box, dim = f'left:100px;top:{int(y - 210)}px;width:880px;height:420px;overflow:hidden', ' data-width="880" data-height="420"'
        else:
            box, dim = 'left:0;top:0;width:1080px;height:1920px', ' data-width="1080" data-height="1920"'
        c.body.append(f'<div id="blk-{tag}" data-composition-id="{tag}" data-composition-src="{c.asset(f)}" data-start="{t0:.3f}" '
                      f'data-duration="{c.dur - t0:.3f}" data-track-index="{c.nt()}"{dim} style="position:absolute;{box};z-index:{z}"></div>')
        if layer == 'behind':
            c.body.append(c.video(j.cutout(), 'position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:30', 'blkcut'))


# ---------------------------------------------------------------- effects: cards
def status_card(x, e):
    c, j = x.c, x.j
    t0, t1 = x.win(e)
    top = e.get('y', 300)
    flat = j.t(e['flat_at']) if e.get('flat_at') is not None else t0 + 2.4
    ctr = e.get('counter')
    cw = 520 if ctr else 812
    region = cw * 0.72
    unit = [(0, 0), (.15, 0), (.2, -.12), (.25, 0), (.33, 0), (.37, .1), (.43, -1), (.5, .45), (.55, 0), (.7, 0), (.78, -.2), (.86, 0), (1, 0)]
    npulse = 4
    pts = [(p * region / npulse + u * region / npulse, a * 110) for p in range(npulse) for u, a in unit] + [(cw, 0)]
    cum = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(x1 - x0, y1 - y0))
    f = cum[min(range(len(pts)), key=lambda k: abs(pts[k][0] - region) + (0 if pts[k][1] == 0 else 999))] / cum[-1]
    d = 'M' + ' L'.join(f'{px:.1f} {py:.1f}' for px, py in pts)
    i = x.uid('sc')
    st = e.get('status', '')
    cn = (f'<div class="cn" id="{i}n">{ctr["from"]}</div><div class="lbl">{html.escape(ctr.get("label", ""))}</div>' if ctr else '')
    c.body.append(f'''<div id="{i}" class="a dark" style="top:{top}px"><div class="tile">{ENVELOPE}</div>
<div class="ct">{html.escape(e.get("title", ""))}</div><div class="cs">{html.escape(e.get("sub", ""))}</div>
{f'<div class="st" id="{i}s"><span>● {html.escape(st)}</span><span style="display:none">● {html.escape(e.get("status_end", st))}</span></div>' if st else ''}
<svg width="{cw}" height="240" viewBox="{-0} -120 {cw} 240" style="left:44px;top:290px"><path id="{i}p" d="{d}" pathLength="1" fill="none" stroke="{RED}" stroke-width="5"
 stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1" stroke-dashoffset="1"/></svg>{cn}</div>''')
    x.enter(i, t0, y=40, d=0.5, scale=0.96)
    ts = t0 + 0.4
    cs = j.t(ctr['at']) if ctr and ctr.get('at') is not None else ts
    c.js.append(f'tl.to("#{i}p",{{strokeDashoffset:{1 - f:.4f},duration:{min(2.2, max(0.3, flat - ts)):.3f},ease:"none"}},{ts:.3f});'
                f'tl.to("#{i}p",{{strokeDashoffset:0,duration:.5,ease:"none"}},{flat:.3f});')
    if st:
        c.js.append(f'tl.to("#{i}s",{{color:"{RED}",borderColor:"{RED}",duration:.25}},{flat:.3f});'
                    f'tl.set("#{i}s span:first-child",{{display:"none"}},{flat:.3f});tl.set("#{i}s span:last-child",{{display:"inline"}},{flat:.3f});')
    if ctr:
        c.js.append(f'const {i}c={{v:{ctr["from"]}}};tl.to({i}c,{{v:{ctr["to"]},duration:{max(0.3, flat - cs):.3f},ease:"power1.inOut",'
                    f'onUpdate:()=>{{document.getElementById("{i}n").textContent=Math.round({i}c.v);}}}},{cs:.3f});')
    x.leave(i, t1)


def code_card(x, e):
    c, j = x.c, x.j
    t0, t1 = x.win(e)
    lines, hl = e['lines'], e.get('hl')
    line_at = e.get('line_at') or []
    rows, i = [], x.uid('cc')
    for k, line in enumerate(lines):
        tick = line.startswith('✓')
        body = html.escape(line[1:].strip() if tick else line)
        if hl and html.escape(hl) in body:
            body = body.replace(html.escape(hl), f'<b class="hl">{html.escape(hl)}</b>', 1)
        rows.append(f'<div class="row"><span id="{i}r{k}" style="display:flex;align-items:center">{"<i class=tick>✓</i>" if tick else ""}<span>{body}</span></span></div>')
        ta = j.t(line_at[k]) if k < len(line_at) else t0 + 0.4 + 0.75 * k
        c.js.append(f'tl.fromTo("#{i}r{k}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{0.25 + 0.018 * len(line):.2f},ease:"none"}},{ta:.3f});')
    c.body.append(f'<div id="{i}" class="a code" style="top:{e.get("y", 330)}px"><div class="tab">{html.escape(e.get("tab", "notes"))}</div>{"".join(rows)}</div>')
    x.enter(i, t0, y=30, d=0.45, scale=0.96)
    x.leave(i, t1)


def cursor(x, e):
    c = x.c
    px, py = e['x'], e['y']
    hit = x.j.t(e['at'])
    t1 = x.win({'until': e.get('until')})[1] if e.get('until') is not None else min(c.dur, hit + 2.0)
    go = max(0, hit - 0.9)
    i, d = x.uid('cu'), x.uid('dp')
    c.body.append(f'<div id="{i}" class="a" style="left:0;top:0;visibility:hidden;filter:drop-shadow(0 6px 10px rgba(30,60,160,.35))">{CURSOR}</div>')
    c.js.append(f'tl.set("#{i}",{{autoAlpha:0,x:{px + 340},y:{py + 420}}},0);tl.set("#{i}",{{autoAlpha:1}},{go:.3f});'
                f'tl.to("#{i}",{{x:{px},y:{py},duration:{hit - go:.3f},ease:"power2.inOut"}},{go:.3f});'
                f'tl.to("#{i}",{{scale:.82,duration:.08,yoyo:true,repeat:1}},{hit:.3f});')
    if e.get('drop'):
        c.body.append(f'<div id="{d}" class="a tag" style="left:{px + 18}px;top:{py + 46}px"><span>{html.escape(e["drop"])}</span></div>')
        x.enter(d, hit + 0.06, y=-10, d=0.35, scale=0.8)
        x.leave(d, t1)
    x.leave(i, t1)


# ---------------------------------------------------------------- layout effects (grounds)
def panel_video(x, e, panel_top):
    """the speaker in a rounded panel in the lower part of the frame: width 900, head top `head_top` (source y) lands ~40 px under the panel top"""
    j, c = x.j, x.c
    pw, bottom = e.get('panel_w', 900), 1830
    left = (1080 - pw) // 2
    s = pw / 1080
    vtop = 40 - e.get('head_top', 480) * s
    c.body.append(f'<div id="pan" class="a" style="left:{left}px;top:{panel_top}px;width:{pw}px;height:{bottom - panel_top}px">'
                  + c.video(j.clip, f'position:absolute;left:0;top:{vtop:.0f}px;width:{pw}px;height:{1920 * s:.0f}px', 'vid') + '</div>')


def editorial_ground(x, e):
    x.c.body.append('<div id="bk" class="a" style="background:radial-gradient(ellipse 70% 55% at 50% 48%,#f7f3ef 0%,#f1ebe6 55%,#ebe4e2 100%)"></div>')
    panel_video(x, e, e.get('panel_top', 700))


def blob_ground(x, e):
    c = x.c
    blobs = [('#a9c8f5', 820, -200, 150, 260, 120), ('#b8e6c0', 760, 520, 500, -160, -90), ('#fbe8a6', 700, 120, 1050, 200, -120)]
    inner = ''.join(f'<div id="bb{k}" class="a blob" style="left:{l}px;top:{t}px;width:{s}px;height:{s}px;'
                    f'background:radial-gradient(circle,{col} 0%,{col}00 68%)"></div>' for k, (col, s, l, t, _, _) in enumerate(blobs))
    c.body.append(f'<div id="bk" class="a" style="background:#f3f3f9;overflow:hidden">{inner}</div>')
    for k, (_, _, _, _, dx, dy) in enumerate(blobs):
        c.js.append(f'tl.to("#bb{k}",{{x:{dx},y:{dy},duration:{c.dur:.2f},ease:"sine.inOut"}},0);')
    panel_video(x, e, e.get('panel_top', 700))


GROUNDS = {'editorial_ground': editorial_ground, 'blob_ground': blob_ground}
EFFECTS = {'headline': headline, 'kicker': kicker, 'chapters': chapters, 'status_card': status_card, 'code_card': code_card,
           'cursor': cursor, 'big_number': big_number, 'keyword_captions': keyword_captions, 'block_captions': block_captions, 'strike': strike, 'stamp': stamp}


def main(spec):
    j = Job(spec, 'motion-fx')
    c = Comp(j)
    effects = j.get('effects', [])
    bad = [e.get('type') for e in effects if e.get('type') not in EFFECTS and e.get('type') not in GROUNDS]
    if bad:
        sys.exit(f'unknown effect type(s): {bad}. Known: {sorted(EFFECTS) + sorted(GROUNDS)}')
    grounds = [e for e in effects if e['type'] in GROUNDS]
    x = Fx(j, c, bool(grounds))
    css = CSS.replace('FONT_JB500', c.asset(HERE / 'fonts' / 'jetbrains-mono-500.woff2')).replace('FONT_JB700', c.asset(HERE / 'fonts' / 'jetbrains-mono-700.woff2'))
    c.css.append(css)
    if grounds:
        GROUNDS[grounds[0]['type']](x, grounds[0])
    else:
        c.body.append(c.video(j.clip, 'position:absolute;left:0;top:0;width:1080px;height:1920px', 'vid'))
    kw = [e for e in effects if e['type'] in ('keyword_captions', 'block_captions')]
    if j.get('captions', True) and not kw:
        karaoke(c, j.words, j.get('caption_y', 1400), size=56)
    for e in effects:
        if e['type'] in EFFECTS:
            EFFECTS[e['type']](x, e)
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

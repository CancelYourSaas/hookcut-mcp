#!/usr/bin/env python3
"""marquee: one giant word set BEHIND the speaker's head on every phrase, with the phrase's lead-in words typed in small
above it; the other words show small and low on the body. Motion-blur entrances, a whip-blur between some phrases.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md):
  video, start, end, out
  color: lime | blue | gold | orange | red | sage | "#RRGGBB"
  phrases: [{"word": "store", "lead": "Starting an online", "at": "store", "end": "..."}]   optional, else auto-picked
  shrink                                  0.6-1: scale the speaker down (bottom-centre, edges feathered into a blurred copy of the clip) when the head leaves no room above it
  word_y, word_x, size, head_top   placement overrides (default: measured from the speaker cutout)
  whip: true | false | [phrase indexes]
"""
import html
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import Job, Comp, KIT, SAFE_TOP, bare  # noqa: E402

PRESETS = {'lime': '#D4FF3A', 'blue': '#4D9BFF', 'gold': '#FFC83A', 'orange': '#FF7A2B', 'red': '#FF3B3B', 'sage': '#B4CDA0'}
STOP = set('''a about above after again all also am an and any are as at be because been before being but by can could did do does
doing down for from had has have having he her here hers him his how i i'd i'll i'm i've if in into is it it's its just like me more
most my no nor not now of off on once only or other our out over own same she should so some such than that that's the their them
then there these they this those through to too under until up very was we were what what's when where which while who whom why
will with would you your yeah um uh right oh well okay really actually going got get gonna kind sort thing things'''.split())


def clean(w):
    return re.sub(r"^[^\w$]+|[^\w%&]+$", "", w)


def head_box(j):
    """(top y, centre x) of the speaker's head in the 1080x1920 frame, from a few frames of the cutout's alpha"""
    n = max(1, int(j.dur))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', str(j.cutout()), '-vf',
                          f'alphaextract,fps=1,scale=108:192,format=gray', '-f', 'rawvideo', '-'],
                         capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 192, 108)[:n + 1] > 128
    tops, cxs = [], []
    for f in fr:
        rows = np.where(f.sum(1) > 6)[0]
        if len(rows):
            tops.append(rows[0] * 10)
            cxs.append(np.where(f[rows[0]:rows[0] + 14].any(0))[0].mean() * 10)
    return (int(np.median(tops)), int(np.median(cxs))) if tops else (600, 540)


def text_w(text, size, font=KIT / 'fonts' / 'TikTokSans.ttf'):
    """width of text in the giant face (weight 900, tracking -.045em) at this size"""
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(str(font), 200)
        f.set_variation_by_axes([36, 100, 900, 0])    # optical size, width, weight, slant
        return (f.getlength(text) / 200 - .045 * len(text)) * size
    except Exception:
        return .52 * len(text) * size


def auto_phrases(j):
    """chunk the words by sentence (long ones cut into balanced parts), key = the longest non-stopword of each chunk"""
    ws = j.words
    sents, cur = [], []
    for i, (w, st, en) in enumerate(ws):
        cur.append(i)
        if w.endswith(('.', '?', '!')) and len(cur) >= 3:
            sents.append(cur)
            cur = []
    if cur:
        sents.append(cur)
    chunks = []
    for s in sents:                      # a sentence of of more than 6 words is cut into balanced parts of up to 7
        parts = -(-len(s) // 7)
        k, r = divmod(len(s), parts)
        n = 0
        for p in range(parts):
            m = k + (1 if p < r else 0)
            chunks.append(s[n:n + m])
            n += m
    out = []
    for ch in chunks:
        best = None
        for i in ch:
            b = clean(ws[i][0])
            if (bare(b) in STOP or len(b) < 3) and not b.isdigit():
                continue
            score = min(len(b), 9) + (3 if b.isdigit() else 0) + i * 1e-3
            if best is None or score >= best[0]:
                best = (score, i)
        if best:
            out.append({'idx': best[1], 'first': ch[0]})
    return out


def explicit_phrases(j, specs):
    out = []
    for p in specs:
        t = j.t(p.get('at') or p['word'])
        idx = min(range(len(j.words)), key=lambda i: abs(j.words[i][1] - t))
        n = len(p.get('lead', '').split())
        out.append({'idx': idx, 'first': max(0, idx - n), 'word': p['word'], 'end': p.get('end')})
    return out


def main(spec):
    j = Job(spec, 'marquee')
    c = Comp(j)
    ws = j.words
    col = j.get('color', 'lime')
    col = PRESETS.get(col, col)
    rgb = ','.join(str(int(col[k:k + 2], 16)) for k in (1, 3, 5))
    head_top, head_cx = head_box(j)
    sh = float(j.get('shrink', 1))      # <1: the speaker is scaled down, anchored bottom-centre, over a blurred copy of the clip
    head_top, head_cx = 1920 - (1920 - head_top) * sh, 540 + (head_cx - 540) * sh
    head_top = j.get('head_top', head_top)
    cx = min(max(j.get('word_x', head_cx), 380), 700)

    specs = j.get('phrases')
    ph = explicit_phrases(j, specs) if specs else auto_phrases(j)
    ph.sort(key=lambda p: p['idx'])
    if not specs:                       # calm: at most one giant word per 1.8 s, the others run as small words
        kept = []
        for p in ph:
            if not kept or ws[p['idx']][1] - ws[kept[-1]['idx']][1] >= 1.8:
                kept.append(p)
        ph = kept
    used = set()
    for p in ph:
        p['word'] = p.get('word') or clean(ws[p['idx']][0])
        p['t'] = ws[p['idx']][1]
        p['lead'] = list(range(max(p['first'], p['idx'] - 3), p['idx']))
        used.update(p['lead'] + [p['idx']])
        # a sentence's first word is capitalised in the transcript only because it starts the sentence
        starts = p['idx'] == 0 or ws[p['idx'] - 1][0].endswith(('.', '?', '!'))
        if not specs and starts and p['word'][1:].islower():
            p['word'] = p['word'].lower()
    for k, p in enumerate(ph):
        nxt = ph[k + 1] if k + 1 < len(ph) else None
        start = ws[p['lead'][0]][1] if p['lead'] else p['t']
        nstart = (ws[nxt['lead'][0]][1] if nxt['lead'] else nxt['t']) if nxt else c.dur
        p['start'] = start
        p['end'] = min(j.t(p['end']) if p.get('end') else nstart, p['t'] + 3.0, c.dur)
        p['end'] = max(p['end'], min(p['t'] + 0.7, nstart, c.dur))

    size_max = j.get('size', 250)
    wy_set = j.get('word_y')
    c.css.append(f'''.gw{{position:absolute;left:0;width:1080px;text-align:center;font-family:'TikTok Sans';font-weight:900;letter-spacing:-.045em;
white-space:nowrap;color:{col};visibility:hidden;text-shadow:0 0 .16em rgba({rgb},.55),0 0 .5em rgba({rgb},.25)}}
.ld{{position:absolute;left:0;width:1080px;text-align:center;font:400 40px/1 'Inter';color:#fff;white-space:nowrap;letter-spacing:-.01em;
text-shadow:0 2px 14px rgba(0,0,0,.45)}}
.ld span{{display:inline-block;margin:0 .13em;opacity:0}}
.lo{{position:absolute;left:0;width:1080px;top:1380px;text-align:center;font:500 46px/1 'Inter';color:#fff;white-space:nowrap;
text-shadow:0 2px 16px rgba(0,0,0,.6);visibility:hidden}}
.lo span{{display:inline-block;margin:0 .15em;opacity:0}}
#stage{{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:50% 50%}}''')
    full = 'position:absolute;left:0;top:0;width:1080px;height:1920px'
    words_html, lead_html, lo_html, js = [], [], [], []

    for k, p in enumerate(ph):
        size = int(max(120, min(size_max, 940 / (text_w(p['word'], 1) or 1))))
        cy = wy_set if wy_set is not None else head_top - 0.1 * size
        cy = max(cy, SAFE_TOP + 40 + 0.62 * size)          # word and its lead-in stay below Instagram's top bar
        top = cy - size / 2
        a, b = p['t'], p['end']
        words_html.append(f'<div class="gw" id="gw{k}" style="top:{top:.0f}px;font-size:{size}px;line-height:{size}px;left:{cx - 540:.0f}px">'
                          f'{html.escape(p["word"])}</div>')
        dx = -70 if k % 2 == 0 else 70
        js.append(f'tl.set("#gw{k}",{{visibility:"visible"}},{a:.3f});'
                  f'tl.fromTo("#gw{k}",{{x:{dx},scale:1.16,opacity:0,filter:"blur(26px)"}},'
                  f'{{x:0,scale:1,opacity:1,filter:"blur(0px)",duration:.3,ease:"power3.out",immediateRender:false}},{a:.3f});'
                  f'tl.to("#gw{k}",{{x:{-dx * .35:.0f},scale:1.05,opacity:0,filter:"blur(20px)",duration:.22,ease:"power2.in"}},{max(a + .3, b - .22):.3f});'
                  f'tl.set("#gw{k}",{{visibility:"hidden"}},{max(a + .3, b - .22) + .22:.3f});')
        if p['lead']:
            spans = ''.join(f'<span id="ld{k}_{n}">{html.escape(clean(ws[i][0]))}</span>' for n, i in enumerate(p['lead']))
            lead_html.append(f'<div class="ld" id="ld{k}" style="top:{top - 0.1 * size - 20:.0f}px;left:{cx - 540:.0f}px">{spans}</div>')
            for n, i in enumerate(p['lead']):
                js.append(f'tl.fromTo("#ld{k}_{n}",{{opacity:0,y:8}},{{opacity:1,y:0,duration:.14,immediateRender:false}},{ws[i][1]:.3f});')
            js.append(f'tl.to("#ld{k}",{{opacity:0,duration:.2}},{max(a, b - .2):.3f});')

    # everything that is not a lead-in or a giant word: small, low on the body, one or two words at a time
    rest = [i for i in range(len(ws)) if i not in used and clean(ws[i][0])]
    groups, cur = [], []
    for i in rest:
        if cur and (len(cur) >= 2 or i != cur[-1] + 1 or ws[i][1] - ws[cur[-1]][2] > 0.5):
            groups.append(cur)
            cur = []
        cur.append(i)
        if ws[i][0].endswith(('.', '?', '!', ',')):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for g, gi in enumerate(groups):
        t0 = ws[gi[0]][1]
        nxt = ws[groups[g + 1][0]][1] if g + 1 < len(groups) else c.dur
        t1 = min(nxt, ws[gi[-1]][2] + 0.45)
        spans = ''.join(f'<span id="lo{g}_{n}">{html.escape(clean(ws[i][0]))}</span>' for n, i in enumerate(gi))
        lo_html.append(f'<div class="lo" id="lo{g}">{spans}</div>')
        t1 = min(nxt, max(t1, t0 + .3))
        js.append(f'tl.set("#lo{g}",{{visibility:"visible"}},{t0:.3f});tl.set("#lo{g}",{{visibility:"hidden"}},{t1:.3f});')
        for n, i in enumerate(gi):
            js.append(f'tl.fromTo("#lo{g}_{n}",{{opacity:0,y:10}},{{opacity:1,y:0,duration:.14,immediateRender:false}},{ws[i][1]:.3f});')

    c.body.append('<div id="stage">')
    # shrunk speaker: the same clip, enlarged and blurred, fills the frame; the sharp copy's edges are feathered into it
    box = f'position:absolute;left:{540 * (1 - sh):.0f}px;top:{1920 * (1 - sh):.0f}px;width:{1080 * sh:.0f}px;height:{1920 * sh:.0f}px'
    feather = ('-webkit-mask-image:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent),linear-gradient(180deg,transparent,#000 7%);'
               '-webkit-mask-composite:source-in;mask-composite:intersect') if sh < 1 else ''
    inner = 'position:absolute;left:0;top:0;width:100%;height:100%'
    if sh < 1:
        c.body.append(c.video(j.clip, full + ';filter:blur(30px) brightness(.75);transform:scale(1.25)', 'fill'))
    c.body.append(f'<div style="{box};{feather}">{c.video(j.clip, inner, "bg")}</div>')
    c.body.extend(words_html)
    c.body.append(f'<div style="{box};{feather}">{c.video(j.cutout(), inner, "cut")}</div>')
    c.body.extend(lead_html + lo_html)
    c.body.append('</div>')

    # whip-blur on the whole frame at the boundary before phrase k
    wh = j.get('whip', True)
    marks = list(range(1, len(ph), 2)) if wh is True else ([] if wh is False else list(wh))
    for k in marks:
        tb = ph[k]['start']
        if tb < .3:
            continue
        sgn = 1 if k % 2 else -1
        js.append(f'tl.to("#stage",{{x:{-110 * sgn},scaleX:1.14,filter:"blur(16px)",duration:.1,ease:"power2.in"}},{tb - .1:.3f});'
                  f'tl.fromTo("#stage",{{x:{110 * sgn},scaleX:1.14,filter:"blur(16px)"}},'
                  f'{{x:0,scaleX:1,filter:"blur(0px)",duration:.18,ease:"power3.out",immediateRender:false}},{tb:.3f});')
    c.js.extend(js)
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

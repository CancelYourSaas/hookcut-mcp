#!/usr/bin/env python3
"""ribbon: dark, moody product-UI look. Graded footage + vignette, a glowing glass ribbon that sweeps behind the speaker,
bokeh and a dot grid, frosted UI cards (note, stack, button, toggle) around the head, a white chip caption plus big
two-tone key lines, and short full-screen accent plates.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md): video, start, end, out, color, keys, cards, plates, chip_top, big_top
"""
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import Job, Comp, bare, rich, word_caps  # noqa: E402

PRESETS = {'violet': '#A57BFF', 'lime': '#C6F36B', 'blue': '#6BB8FF', 'pink': '#FF7BC8'}
SLOTS = {'tl': dict(left=30, top=250, rot=-4), 'tr': dict(right=70, top=250, rot=3),
         'ml': dict(left=30, top=640, rot=-3), 'mr': dict(right=40, top=640, rot=3)}
DEFAULT_SLOT = {'note': 'tl', 'toggle': 'tr', 'stack': 'ml', 'button': 'mr'}
STOP = set('about around because before being could every going really should something there these thing think those through '
           'where which while would their other maybe actually'.split())
ICONS = ['<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>', '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0 0 12 3z"/>',
         '<path d="M5 12h14M13 6l6 6-6 6"/>']
RIBBON = 'M -150 1450 C 250 1680 900 1530 1010 1150 C 1110 780 300 930 120 620 C -50 330 620 330 1250 140'
ORBS = [(90, 420, 36), (960, 330, 54), (830, 640, 22), (130, 1190, 62), (990, 1110, 40), (300, 300, 18), (900, 900, 28), (60, 840, 24)]


def mix(h, o, t):
    a = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(x + (o - x) * t) for x in a)


def orb(x, y, s, oid=''):
    return (f'<div class="orb a" id="{oid}" style="left:{x - s / 2:.0f}px;top:{y - s / 2:.0f}px;width:{s}px;height:{s}px"></div>')


def spoken(j, txt, a, fb):
    """time of txt if it is said after a, else the fallback"""
    try:
        t = j.t(txt)
    except ValueError:
        return fb
    return t if t >= a - 0.05 else fb


def parse_key(j, k):
    """"credit card" | "a weak *ritual*" | "day#2" | {"text":..,"at":..} -> {pre, key, t0 (first word), tk (key word), te}"""
    at = None
    if isinstance(k, dict):
        at, k = k.get('at'), k['text']
    m = re.match(r'^(.*?)(?:#(\d+))?$', k.strip())
    text, nth = m.group(1), int(m.group(2) or 1)
    em = re.search(r'\*(.+?)\*', text)
    seq = [bare(x) for x in text.replace('*', ' ').split()]
    nk = len(em.group(1).split()) if em else 1
    npre = len(seq) - nk
    bw = [bare(w) for w, _, _ in j.words]
    hits = [i for i in range(len(bw) - len(seq) + 1) if bw[i:i + len(seq)] == seq]
    if not hits:
        sys.exit(f'key "{k}" is not said in this clip: {" ".join(bw)}')
    if at is not None:
        tk = j.t(at)
        i = min(hits, key=lambda h: abs(j.words[h + npre][1] - tk))
    else:
        i = hits[min(nth, len(hits)) - 1]
    pre = ' '.join(seq[:npre])
    if not pre and i > 0:   # a lone key word borrows the word before it, unless a sentence or comma ends there
        pw = j.words[i - 1]
        if not pw[0].endswith(('.', '?', '!', ',')) and j.words[i][1] - pw[1] < 1.0 and bare(pw[0]):
            pre, i, npre = bare(pw[0]), i - 1, 1
    return dict(pre=pre, key=' '.join(seq[npre:npre + nk]), t0=j.words[i][1], tk=j.words[i + npre][1], te=j.words[i + npre + nk - 1][2])


def auto_keys(j, n=4):
    """content words (6+ letters), spread over the clip"""
    cand, seen = [], set()
    for w, _, _ in j.words:
        b = bare(w)
        if len(b) >= 6 and b.isalpha() and b not in STOP and b not in seen:
            cand.append(b)
            seen.add(b)
    return cand if len(cand) <= n else [cand[round(i * (len(cand) - 1) / (n - 1))] for i in range(n)]


# ---------------------------------------------------------------- cards: each returns (html, width, height) and adds its own tweens
def card_note(j, c, cid, k, a):
    rows = []
    for n, it in enumerate(k.get('items', [])[:4]):
        txt, at = (it['text'], it.get('at')) if isinstance(it, dict) else (it, None)
        t = j.t(at) if at is not None else spoken(j, txt, a, a + 0.55 * (n + 1))
        rows.append(f'<div class="row" id="{cid}r{n}"><i class="ck" id="{cid}k{n}"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                    f'stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 12.5l4 4 8-9"/></svg></i>'
                    f'<span>{rich(txt)}</span></div>')
        c.js.append(f'tl.fromTo("#{cid}r{n}",{{autoAlpha:0,y:10}},{{autoAlpha:1,y:0,duration:.25}},{t:.3f});'
                    f'tl.to("#{cid}k{n}",{{backgroundColor:"@accd",borderColor:"@accd",duration:.15}},{t + .35:.3f});'
                    f'tl.fromTo("#{cid}k{n} svg",{{autoAlpha:0,scale:.4}},{{autoAlpha:1,scale:1,duration:.2,ease:"back.out(3)"}},{t + .35:.3f});')
    return (f'<div class="gl" style="width:400px;padding:26px 26px 22px"><div class="nt">{rich(k.get("title", ""))}</div>'
            f'<div class="dots">&middot;&middot;&middot;</div>{"".join(rows)}</div>', 400, 130 + 64 * len(rows))


def card_stack(j, c, cid, k, a):
    items = k.get('items', [])[:3]
    n = len(items)
    cards = []
    for i, it in enumerate(items):
        t = a + i * 0.45
        top, rot = (n - 1 - i) * 172, (-4, 3, -2)[i % 3]
        cards.append(f'<div class="gl a" id="{cid}s{i}" style="left:{(i % 2) * 26}px;top:{top}px;width:430px;height:150px;padding:22px 26px;rotate:{rot}deg">'
                     f'<div class="num">0{i + 1}</div><div class="ic"><svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="#2a2342" '
                     f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[i % 3]}</svg></div><div class="sub">{rich(it)}</div></div>')
        c.js.append(f'tl.fromTo("#{cid}s{i}",{{autoAlpha:0,y:70,scale:.9}},{{autoAlpha:1,y:0,scale:1,duration:.4,ease:"back.out(1.7)"}},{t:.3f});')
    return f'<div style="position:relative;width:460px;height:{max(n, 1) * 172}px">{"".join(cards)}</div>', 460, n * 172


def card_button(j, c, cid, k, a):
    c.js.append(f'tl.fromTo("#{cid}cur",{{x:150,y:190,autoAlpha:0}},{{x:0,y:0,autoAlpha:1,duration:.55,ease:"power2.inOut"}},{a + .4:.3f});'
                f'tl.to("#{cid}cur",{{scale:.82,duration:.1,yoyo:true,repeat:1}},{a + 1.05:.3f});'
                f'tl.to("#{cid}b",{{scale:.95,duration:.1,yoyo:true,repeat:1}},{a + 1.05:.3f});')
    return (f'<div style="position:relative;width:560px;height:132px"><div class="gl pill" id="{cid}b">{html.escape(k.get("text", "Continue"))}'
            f'<svg viewBox="0 0 24 24" width="38" height="38" fill="none" stroke="#2a2342" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M5 12h14M13 6l6 6-6 6"/></svg></div>'
            f'<svg class="a" id="{cid}cur" viewBox="0 0 24 24" width="66" height="66" style="left:420px;top:76px;filter:drop-shadow(0 4px 8px rgba(0,0,0,.5))">'
            f'<path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#111" stroke-width="1.3" stroke-linejoin="round"/></svg></div>', 560, 132)


def card_toggle(j, c, cid, k, a):
    fa = j.t(k.get('flip_at'), a + 0.9)
    c.js.append(f'tl.to("#{cid}t",{{backgroundColor:"#ef4b55",duration:.2}},{fa:.3f});tl.to("#{cid}k",{{x:144,duration:.22,ease:"back.out(1.7)"}},{fa:.3f});'
                f'tl.fromTo("#{cid}x",{{autoAlpha:0,scale:.3}},{{autoAlpha:1,scale:1,duration:.2,ease:"back.out(3)"}},{fa + .08:.3f});')
    lab = f'<div class="lab">{html.escape(k["label"])}</div>' if k.get('label') else ''
    return (f'<div style="width:240px;text-align:center"><div class="tg" id="{cid}t"><div class="kn" id="{cid}k"><svg id="{cid}x" viewBox="0 0 24 24" width="40" height="40" '
            f'style="opacity:0" fill="none" stroke="#ef4b55" stroke-width="3.4" stroke-linecap="round"><path d="M7 7l10 10M17 7L7 17"/></svg></div></div>{lab}</div>', 240, 150)


CARDS = {'note': card_note, 'stack': card_stack, 'button': card_button, 'toggle': card_toggle}


def build(spec):
    j = Job(spec, 'ribbon')
    ws = []   # Whisper splits "11,000" into "11" ",000": glue the pieces back together
    for w, t, e in j.words:
        if ws and re.match(r'^[,.]\d', w) and re.search(r'\d$', ws[-1][0]):
            ws[-1] = (ws[-1][0] + w, ws[-1][1], e)
        else:
            ws.append((w, t, e))
    j.words = ws
    c = Comp(j)
    acc = PRESETS.get(j.get('color', 'violet'), j.get('color', 'violet'))
    col = {'accrgb': ','.join(str(int(acc[i:i + 2], 16)) for i in (1, 3, 5)), 'accl': mix(acc, 255, .5), 'accd': mix(acc, 0, .5),
           'bg': mix(acc, 0, .9), 'acc': acc}
    c.css.append(CSS.replace('CHIPTOP', str(j.get('chip_top', 1215))).replace('BIGTOP', str(j.get('big_top', 1330))))

    # --- layers, back to front
    grade = 'position:absolute;left:0;top:0;width:1080px;height:1920px;filter:brightness(.6) saturate(.7) contrast(1.06)'
    c.body.append(c.video(j.clip, grade, 'bg'))
    c.body.append('<div class="a dg" style="left:620px;top:280px;width:440px;height:420px"></div><div class="a dg" style="left:20px;top:1040px;width:360px;height:380px"></div>')
    c.body.append(''.join(orb(*o, f'ob{i}') for i, o in enumerate(ORBS)))
    for i, o in enumerate(ORBS):
        c.js.append(f'tl.to("#ob{i}",{{y:{-50 if i % 2 else 45},x:{18 if i % 3 else -22},duration:{c.dur:.2f},ease:"sine.inOut"}},0);')
    c.body.append(f'''<svg id="rib" class="a" style="left:0;top:0" width="1080" height="1920" viewBox="0 0 1080 1920"><defs>
<linearGradient id="rgr" gradientUnits="userSpaceOnUse" x1="0" y1="1500" x2="1080" y2="200"><stop offset="0" stop-color="{col['accl']}"/><stop offset=".5" stop-color="{acc}"/><stop offset="1" stop-color="{col['accd']}"/></linearGradient>
<filter id="rgl" filterUnits="userSpaceOnUse" x="-300" y="0" width="1700" height="1920"><feGaussianBlur stdDeviation="24"/></filter>
<linearGradient id="rfd" gradientUnits="userSpaceOnUse" x1="0" y1="1020" x2="0" y2="1480"><stop offset="0" stop-color="#000"/><stop offset=".25" stop-color="#fff"/><stop offset=".7" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<mask id="rmk"><rect x="0" y="1000" width="1080" height="500" fill="url(#rfd)"/></mask></defs>
<g id="rg1"><path class="rp" d="{RIBBON}" pathLength="1" stroke="{acc}" stroke-width="120" opacity=".6" filter="url(#rgl)"/>
<path class="rp" d="{RIBBON}" pathLength="1" stroke="url(#rgr)" stroke-width="74" opacity=".6"/>
<path class="rp" d="{RIBBON}" pathLength="1" stroke="{col['accl']}" stroke-width="30" opacity=".3" transform="translate(12 -6)"/>
<path class="rp" d="{RIBBON}" pathLength="1" stroke="#fff" stroke-width="3" opacity=".85" transform="translate(-9 -17)"/>
<path class="rr" d="{RIBBON}" pathLength="1" stroke="#fff" stroke-width="7" opacity=".9" transform="translate(-9 -17)"/></g></svg>''')
    dur = c.dur
    c.js.append(f'tl.fromTo(".rp",{{strokeDashoffset:1}},{{strokeDashoffset:0,duration:1.6,ease:"power2.out"}},0);'
                f'tl.fromTo(".rr",{{strokeDashoffset:.12}},{{strokeDashoffset:-1,duration:3.2,ease:"none",repeat:{int(dur / 3.2)}}},.8);'
                f'tl.to("#rg1",{{x:-40,y:34,rotation:-1.6,svgOrigin:"540 960",duration:{dur:.2f},ease:"sine.inOut"}},0);')

    cards = j.get('cards')
    lines = [parse_key(j, k) for k in (j.get('keys') or auto_keys(j))]
    if cards is None and lines:
        l0 = lines[0]
        cards = [{'type': 'note', 'title': (f'{l0["pre"]} ' if l0['pre'] else '') + f'*{l0["key"]}*', 'at': l0['t0'],
                  'items': [{'text': x['key'], 'at': x['tk']} for x in lines[1:4]], 'until': c.dur}]
    front, rear = [], []
    for i, k in enumerate(cards or []):
        a = j.t(k.get('at'), 0.5)
        b = min(c.dur, j.t(k['until']) if k.get('until') is not None else a + (3.6 if k['type'] == 'note' else 2.6))
        body, _, _ = CARDS[k['type']](j, c, f'c{i}', k, a)
        s = dict(SLOTS[k.get('slot') or DEFAULT_SLOT[k['type']]])
        s.update({q: k[q] for q in ('left', 'right', 'top', 'rot') if q in k})
        pos = ';'.join(f'{q}:{s[q]}px' for q in ('left', 'right', 'top') if q in s)
        (front if k.get('front') else rear).append(f'<div class="a cw" id="cw{i}" style="{pos}"><div id="fl{i}">{body}</div></div>')
        c.js.append(f'tl.fromTo("#cw{i}",{{autoAlpha:0,y:44,scale:.86,rotation:{s["rot"] * 2}}},{{autoAlpha:1,y:0,scale:1,rotation:{s["rot"]},duration:.45,ease:"back.out(1.6)"}},{a:.3f});'
                    f'tl.to("#fl{i}",{{y:-14,duration:{max(b - a, .5):.2f},ease:"sine.inOut"}},{a:.3f});'
                    f'tl.to("#cw{i}",{{autoAlpha:0,y:-24,duration:.25}},{max(b - .25, a + .5):.3f});')
    c.body.append(''.join(rear))
    c.body.append(c.video(j.cutout(), grade, 'cut'))
    c.body.append('<div class="a" style="left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse 78% 62% at 50% 46%,rgba(0,0,0,0) 42%,rgba(0,0,0,.72) 100%),'
                  'linear-gradient(180deg,rgba(0,0,0,0) 62%,rgba(0,0,0,.4) 100%)"></div>')
    c.body.append(f'<svg class="a" style="left:0;top:0;opacity:.8" width="1080" height="1920"><use href="#rg1" mask="url(#rmk)"/></svg>')
    c.body.append(''.join(front))

    # --- plates: a full-screen accent card for a beat
    for i, p in enumerate(j.get('plates') or []):
        a = j.t(p.get('at'), 0.5)
        b = min(c.dur, a + p.get('dur', 1.7))
        body, _, _ = CARDS[p.get('type', 'stack')](j, c, f'p{i}', p, a)
        rings = ''.join(f'<div class="ring" style="width:{r}px;height:{r}px;margin:{-r // 2}px 0 0 {-r // 2}px"></div>' for r in (360, 500, 640, 780, 920))
        c.body.append(f'<div class="pl a" id="pl{i}"><div class="stripes a"></div>{"".join(orb(x, y, s) for x, y, s in ((140, 500, 40), (930, 380, 60), (880, 1250, 44), (210, 1380, 70), (520, 260, 22)))}'
                      f'<div class="rings a">{rings}</div><div class="pc" id="pc{i}">{body}</div></div>')
        c.js.append(f'tl.fromTo("#pl{i}",{{autoAlpha:0}},{{autoAlpha:1,duration:.16}},{a:.3f});tl.to("#pl{i}",{{autoAlpha:0,duration:.18}},{b - .18:.3f});'
                    f'tl.fromTo("#pc{i}",{{scale:.9,y:30}},{{scale:1,y:0,duration:.4,ease:"power3.out"}},{a:.3f});'
                    f'tl.fromTo("#pl{i} .ring",{{scale:.7,autoAlpha:0}},{{scale:1,autoAlpha:1,duration:.7,ease:"power2.out",stagger:.07}},{a:.3f});'
                    f'tl.to("#pl{i} .orb",{{y:-40,duration:{b - a:.2f},ease:"sine.inOut"}},{a:.3f});')

    # --- captions: white chip for the running phrase, big two-tone lines on the key words
    word_caps(c, j.words, 'chip', '', maxw=4, maxc=24, pop=(0.88, 0.18))
    for i, l in enumerate(lines):
        nxt = lines[i + 1]['t0'] - 0.03 if i + 1 < len(lines) else c.dur
        t0 = l['t0'] if l['pre'] else l['tk']
        end = min(max(l['tk'] + 0.9, l['te'] + 0.4), nxt, c.dur)
        pre = f'<span class="pre">{html.escape(l["pre"])}</span> ' if l['pre'] else ''
        c.body.append(f'<div class="big" id="big{i}">{pre}<em>{html.escape(l["key"])}</em></div>')
        c.js.append(f'tl.set("#big{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#big{i}",{{visibility:"hidden"}},{end:.3f});'
                    f'tl.fromTo("#big{i}",{{scale:.9,y:14}},{{scale:1,y:0,duration:.22,ease:"back.out(2)"}},{t0:.3f});'
                    f'tl.fromTo("#big{i} em",{{autoAlpha:0,y:10}},{{autoAlpha:1,y:0,duration:.2}},{l["tk"]:.3f});')
    c.body[:] = [re.sub(r'@(accrgb|accl|accd|acc|bg)\b', lambda m: col[m.group(1)], x) for x in c.body]
    c.css[:] = [re.sub(r'@(accrgb|accl|accd|acc|bg)\b', lambda m: col[m.group(1)], x) for x in c.css]
    c.js[:] = [re.sub(r'@(accrgb|accl|accd|acc|bg)\b', lambda m: col[m.group(1)], x) for x in c.js]
    j.finish(c)


CSS = """
.a{position:absolute}
.orb{border-radius:50%;background:radial-gradient(circle at 34% 30%,rgba(255,255,255,.6),rgba(@accrgb,.32) 38%,rgba(@accrgb,.1) 70%,rgba(@accrgb,0) 100%);
  box-shadow:0 0 30px rgba(@accrgb,.35),inset 0 0 8px rgba(255,255,255,.25)}
.dg{background:radial-gradient(rgba(255,255,255,.7) 1.6px,transparent 2px) 0 0/26px 26px;opacity:.28;
  -webkit-mask-image:radial-gradient(ellipse at center,#000 30%,transparent 72%)}
.rp,.rr{fill:none;stroke-linecap:round;stroke-dasharray:1 1.02}
.rr{stroke-dasharray:.1 1.2}
.gl{position:relative;border-radius:22px;background:linear-gradient(150deg,rgba(252,250,255,.92),rgba(226,220,246,.76));
  border:1.5px solid rgba(255,255,255,.75);box-shadow:0 28px 60px rgba(0,0,0,.5),0 0 44px rgba(@accrgb,.28),inset 0 1px 0 #fff;backdrop-filter:blur(16px);color:#241d3a}
.gl.a{position:absolute}
.nt{font:400 52px/.95 'Instrument Serif';color:#241d3a;margin-bottom:18px;max-width:300px}
.nt em{font-style:italic}
.dots{position:absolute;right:26px;top:22px;font:700 26px 'Inter';color:#8b84a8;letter-spacing:2px}
.row{display:flex;align-items:center;gap:14px;height:52px;margin-top:12px;padding:0 14px;border-radius:13px;background:rgba(255,255,255,.62);font:500 25px 'Inter';visibility:hidden}
.row em{font-style:italic;font-family:'Instrument Serif'}
.ck{width:26px;height:26px;border-radius:50%;border:2px solid #9a93b6;flex:none;display:flex;align-items:center;justify-content:center}
.ck svg{visibility:hidden}
.num{font:500 46px/1 'Inter';letter-spacing:-.02em}
.ic{position:absolute;right:24px;top:20px;width:48px;height:48px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,.18)}
.sub{margin-top:22px;font:500 28px/1 'Inter';color:#4a4268}
.pill{width:560px;height:132px;border-radius:66px;display:flex;align-items:center;justify-content:center;gap:22px;font:500 50px 'Inter';letter-spacing:-.02em;
  box-shadow:0 28px 60px rgba(0,0,0,.5),0 0 90px rgba(@accrgb,.55),inset 0 1px 0 #fff}
.tg{position:relative;width:240px;height:96px;border-radius:48px;background:#34d17a;box-shadow:0 18px 40px rgba(0,0,0,.45),inset 0 2px 6px rgba(0,0,0,.25),0 0 0 3px rgba(255,255,255,.35)}
.kn{position:absolute;left:10px;top:10px;width:76px;height:76px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,.3)}
.lab{display:inline-block;margin-top:18px;padding:10px 24px;border-radius:30px;background:#fff;color:#1a1530;font:600 28px 'Inter';white-space:nowrap}
.pl{left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse 85% 55% at 50% 47%,rgba(@accrgb,.55),@bg 78%),@bg;visibility:hidden;overflow:hidden}
.stripes{left:0;top:0;width:1080px;height:1920px;background:repeating-linear-gradient(90deg,rgba(0,0,0,.55) 0 5px,rgba(@accrgb,.38) 5px 26px);
  -webkit-mask-image:linear-gradient(180deg,transparent 4%,#000 32%,#000 68%,transparent 96%)}
.rings{left:540px;top:860px;width:0;height:0}
.ring{position:absolute;left:0;top:0;border-radius:50%;border:1.5px solid rgba(255,255,255,.3);box-shadow:0 0 22px rgba(@accrgb,.35)}
.pc>div{zoom:1.3}
.pc{position:absolute;left:0;width:1080px;top:380px;height:960px;display:flex;align-items:center;justify-content:center}
.chip{position:absolute;left:0;right:0;margin:0 auto;width:max-content;top:CHIPTOPpx;visibility:hidden;padding:13px 30px 15px;border-radius:40px;background:#fff;
  color:#1a1530;font:600 34px/1 'Inter';box-shadow:0 10px 30px rgba(0,0,0,.4)}
.big{position:absolute;left:0;right:0;top:BIGTOPpx;text-align:center;visibility:hidden;color:#fff;font:600 70px/1 'Inter';letter-spacing:-.025em;
  text-shadow:0 4px 26px rgba(0,0,0,.7),0 0 40px rgba(@accrgb,.45)}
.big em{font:italic 400 100px/1 'Instrument Serif';letter-spacing:0;opacity:0;display:inline-block}
"""

if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(sys.argv[1])

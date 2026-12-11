#!/usr/bin/env python3
"""wine: the speaker is cut out onto a wine-red (or deep blue) studio backdrop. A tall glass phone frame with a big word
scales in around the head, small glass cards and gold orb chips pop in, a neon line chart takes over on a "down" word,
and an optional beige plate shows a round photo with glass labels orbiting it.

    <kit>/.venv/bin/python build.py spec.json

Spec (see SKILL.md): video, start, end, out, color (wine | blue), eye_y, face_x, keys,
  phone {lead, word, at, until} | false, chips [{label, at}], cards [{icon, label, at}], chart {dir, at, dur, label},
  plate {image, title, at, until, labels}
"""
import html
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'kit'))
from reel import Job, Comp, bare, rich  # noqa: E402

LOOKS = {
    'wine': dict(spot='#B0144A', mid='#62092C', edge='#2A0612', flare='255,175,205', glass='255,190,215', dark='#14040b', line='#FF2D55'),
    'blue': dict(spot='#2F66EA', mid='#12358F', edge='#050C28', flare='170,200,255', glass='190,215,255', dark='#030816', line='#FF2D55'),
}
GOLD = '#E8B04A'
STOP = set('about after again also because been before being could doing during every going gonna have into just like '
           'little might more most much only other over really same should since some still such than that their them '
           'then there these they thing think this those through very want were what when where which while with would your'.split())
ICON = {'up': 'M7 17 L17 7 M9 7 H17 V15', 'down': 'M7 7 L17 17 M17 9 V17 H9'}
PTS = [(40, 520), (190, 590), (290, 470), (420, 690), (540, 640), (680, 860), (790, 790), (930, 1050), (1040, 1230)]


def spoken(ws):
    """[(display text, start, end, ends_phrase)]: keeps case, glues "11" ",000" and "$1" ".2" back together"""
    out = []
    for w, t, e in ws:
        brk = w.endswith(('.', '?', '!', ','))
        if out and re.match(r'^[,.]\d', w):
            p = out[-1]
            out[-1] = (p[0] + w.rstrip('.,?!'), p[1], e, brk)
            continue
        txt = re.sub(r"[^\w$%'’.,-]", '', w).strip('.,-')
        if txt:
            out.append((txt, t, e, brk))
    return out


def captions(c, sp, keys, plates):
    c.css.append(f'''.cap{{position:absolute;left:0;width:1080px;top:1372px;text-align:center;visibility:hidden;white-space:nowrap}}
.cap span.s{{display:inline-block;padding:6px 22px 10px;border-radius:16px;font:700 50px/1.15 'Inter';color:#fff;letter-spacing:-.015em;
text-shadow:0 2px 14px rgba(20,0,8,.75),0 1px 3px rgba(20,0,8,.6)}}
.cap.pl span.s{{background:rgba(60,42,26,.78);text-shadow:none}}
.cap em{{font:italic 400 62px/1 'Instrument Serif';color:{GOLD};letter-spacing:0;padding:0 .04em}}''')
    gs, cur = [], []
    for w in sp:
        if cur and (len(cur) >= 4 or len(' '.join(x[0] for x in cur + [w])) > 22):
            gs.append(cur)
            cur = []
        cur.append(w)
        if w[3] and len(cur) >= 2:
            gs.append(cur)
            cur = []
    if cur:
        gs.append(cur)
    for i, g in enumerate(gs):
        t0 = max(0, g[0][1] - 0.04)
        t1 = min(gs[i + 1][0][1] - 0.04 if i + 1 < len(gs) else c.dur, g[-1][2] + 0.4)
        mid = (t0 + t1) / 2
        pl = ' pl' if any(a <= mid <= b for a, b in plates) else ''
        txt = ' '.join(f'<em>{html.escape(x[0])}</em>' if x[0].lower() in keys or bare(x[0]) in keys else html.escape(x[0]) for x in g)
        c.body.append(f'<div class="cap{pl}" id="cap{i}"><span class="s">{txt}</span></div>')
        c.js.append(f'tl.set("#cap{i}",{{visibility:"visible"}},{t0:.3f});tl.set("#cap{i}",{{visibility:"hidden"}},{t1:.3f});'
                    f'tl.fromTo("#cap{i}",{{scale:.93}},{{scale:1,duration:.15,ease:"back.out(2)"}},{t0:.3f});')


def phone(j, c, L, sp, p, top):
    word = p.get('word')
    if not word:                     # the strongest word: the longest one that is not filler
        cand = [w for w in sp if len(bare(w[0])) >= 6 and bare(w[0]) not in STOP and w[1] > 0.5]
        if not cand:
            return None
        word = max(cand, key=lambda w: len(w[0]))[0]
        p = dict(p, word=word, at=word)
    wt = j.t(p.get('at') or word)
    i = next((k for k, w in enumerate(sp) if abs(w[1] - wt) < 0.011), 0)
    lead = p.get('lead', sp[i - 1][0] if i else '')
    try:
        t0 = j.t(lead) if p.get('lead') else (sp[i - 1][1] if i else max(0, wt - 0.3))
    except ValueError:
        t0 = max(0, wt - 0.35)
    t1 = j.t(p['until']) if p.get('until') else wt + 1.7
    fs = min(112, int(560 / (0.62 * max(4, len(word)))))
    g = L['glass']
    c.css.append(f'''#ph{{left:230px;top:{top}px;width:620px;height:1090px;border-radius:40px;transform-origin:50% 55%;
background:linear-gradient(180deg,rgba({g},.17),rgba({g},.07) 60%,rgba({g},.1));border:2px solid rgba(255,255,255,.55);
box-shadow:0 30px 80px rgba(0,0,0,.35),inset 0 0 60px rgba({g},.1)}}
#ph .nt{{position:absolute;left:245px;top:22px;width:130px;height:24px;border-radius:12px;background:rgba(255,255,255,.88)}}
#ph .arc{{position:absolute;left:10px;top:10px;width:300px;height:240px;border-radius:32px 0 0 0;border-top:3px solid rgba(255,255,255,.85);
border-left:3px solid rgba(255,255,255,.85);-webkit-mask-image:linear-gradient(135deg,#000 15%,transparent 65%);mask-image:linear-gradient(135deg,#000 15%,transparent 65%)}}
#ph .ld{{position:absolute;left:0;width:620px;top:118px;text-align:center;font:500 38px 'Inter';color:rgba(255,255,255,.92)}}
#ph .wd{{position:absolute;left:0;width:620px;top:166px;text-align:center;font:800 {fs}px/1.05 'Inter';color:#fff;letter-spacing:-.035em;white-space:nowrap}}
#ph .ck{{position:absolute;left:588px;top:150px;width:62px;height:62px;border-radius:20px;background:rgba(70,6,30,.82);border:1.5px solid rgba(255,255,255,.5);
display:grid;place-items:center;box-shadow:0 10px 30px rgba(0,0,0,.35)}}''')
    c.body.append(f'''<div id="ph" class="a"><div class="arc"></div><div class="nt"></div>
<svg class="a" style="left:288px;top:62px" width="44" height="30" viewBox="0 0 44 30"><path d="M3 22 C8 4 12 4 14 18 C16 4 21 4 23 16 C25 8 30 6 34 12 C37 16 40 10 41 8" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" opacity=".85"/></svg>
<div class="ld" id="phl">{html.escape(lead)}</div><div class="wd" id="phw">{html.escape(word)}</div>
<div class="ck" id="phc"><svg width="30" height="30" viewBox="0 0 24 24"><path d="M5 12.5 L10 17.5 L19 7" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div></div>''')
    c.js.append(f'''tl.fromTo("#ph",{{scale:.82,y:36,autoAlpha:0}},{{scale:1,y:0,autoAlpha:1,duration:.45,ease:"back.out(1.5)"}},{t0:.3f});
tl.fromTo("#phl",{{y:14,autoAlpha:0}},{{y:0,autoAlpha:1,duration:.25}},{t0 + 0.12:.3f});
tl.fromTo("#phw",{{y:34,scale:.8,autoAlpha:0}},{{y:0,scale:1,autoAlpha:1,duration:.3,ease:"back.out(2)"}},{wt:.3f});
tl.fromTo("#phc",{{scale:0,autoAlpha:0}},{{scale:1,autoAlpha:1,duration:.3,ease:"back.out(3)"}},{wt + 0.2:.3f});
tl.to("#ph",{{scale:.94,autoAlpha:0,duration:.22,ease:"power2.in"}},{t1:.3f});''')
    return word


def chips(j, c, items, L):
    c.css.append('''.chip{position:absolute;display:flex;align-items:center;gap:12px;height:62px;padding:0 24px 0 12px;border-radius:31px;
background:rgba(18,6,10,.9);border:1.5px solid rgba(255,255,255,.18);box-shadow:0 12px 32px rgba(0,0,0,.4);font:800 25px 'Inter';color:#fff;letter-spacing:.06em}
.coin{width:38px;height:38px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#FFE9A8 0%,#F1BE55 45%,#B9801F 100%);
box-shadow:0 0 14px rgba(240,180,70,.55),inset 0 -3px 5px rgba(120,70,0,.4);display:grid;place-items:center;color:#7a4a08;font:800 22px 'Inter'}''')
    for k, it in enumerate(items):
        t = j.t(it['at'])
        x, y = (690, 1090 + 20 * (k % 2)) if k % 2 == 0 else (110, 1030)
        c.body.append(f'<div class="chip" id="chip{k}" style="left:{x}px;top:{y}px"><div class="coin">+</div>{html.escape(str(it["label"]).upper())}</div>')
        c.js.append(f'tl.fromTo("#chip{k}",{{scale:.3,y:24,autoAlpha:0}},{{scale:1,y:0,autoAlpha:1,duration:.32,ease:"back.out(2.6)"}},{t:.3f});'
                    f'tl.to("#chip{k}",{{scale:.8,autoAlpha:0,duration:.2}},{t + float(it.get("dur", 1.3)):.3f});')


def cards(j, c, items):
    c.css.append('''.card{position:absolute;width:170px;height:170px;border-radius:40px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;
background:linear-gradient(145deg,rgba(255,255,255,.3),rgba(255,255,255,.07));border:1.5px solid rgba(255,255,255,.5);
box-shadow:0 22px 50px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.55)}
.card span{font:600 22px 'Inter';color:rgba(255,255,255,.92);max-width:150px;text-align:center;white-space:nowrap}''')
    slots = [(110, 880, -1), (800, 700, 1), (110, 640, -1), (800, 900, 1)]
    for k, it in enumerate(items):
        x, y, side = slots[k % 4]
        t = j.t(it['at'])
        c.body.append(card_html(f'cd{k}', x, y, it.get('icon', 'up'), it.get('label', ''), 62))
        c.js.append(f'tl.fromTo("#cd{k}",{{x:{side * 220},rotation:{side * 14},autoAlpha:0}},{{x:0,rotation:0,autoAlpha:1,duration:.42,ease:"back.out(1.4)"}},{t:.3f});'
                    f'tl.to("#cd{k}",{{y:-30,autoAlpha:0,duration:.25}},{t + float(it.get("dur", 1.4)):.3f});')


def card_html(cid, x, y, icon, label, size, style=''):
    return (f'<div class="card" id="{cid}" style="left:{x}px;top:{y}px;{style}"><svg width="{size}" height="{size}" viewBox="0 0 24 24"><path d="{ICON.get(icon, ICON["up"])}" '
            f'fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            f'{f"<span>{html.escape(label)}</span>" if label else ""}</div>')


def chart(j, c, ch, L):
    t0, dur = j.t(ch['at']), float(ch.get('dur', 1.4))
    down = ch.get('dir', 'down') != 'up'
    col = L['line'] if down else '#35F2A0'
    pts = ' '.join(f'{x},{y if down else 1750 - y}' for x, y in PTS)
    c.body.append(f'''<div id="cpl" class="a" style="left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse at 50% 45%,#1d0510 0%,{L['dark']} 70%,#050103 100%)"></div>
<svg id="chs" class="a" style="left:0;top:0;width:1080px;height:1920px" viewBox="0 0 1080 1920"><defs><filter id="bl" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="14"/></filter></defs>
<polyline class="cl" points="{pts}" pathLength="1" fill="none" stroke="{col}" stroke-width="30" stroke-linejoin="round" stroke-linecap="round" opacity=".55" filter="url(#bl)"/>
<polyline class="cl" points="{pts}" pathLength="1" fill="none" stroke="{col}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/>
<polyline class="cl" points="{pts}" pathLength="1" fill="none" stroke="#fff" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" opacity=".7"/></svg>''')
    c.body.append(card_html('chc', 130, 980 if down else 560, 'down' if down else 'up', ch.get('label', ''), 78, 'width:190px;height:190px'))
    c.js.append(f'''tl.fromTo(["#cpl","#chs"],{{autoAlpha:0}},{{autoAlpha:1,duration:.14}},{t0:.3f});
tl.fromTo(".cl",{{strokeDasharray:1,strokeDashoffset:1}},{{strokeDashoffset:0,duration:{min(0.9, dur * 0.7):.2f},ease:"power2.inOut"}},{t0 + 0.08:.3f});
tl.fromTo("#chc",{{scale:.4,autoAlpha:0}},{{scale:1,autoAlpha:1,duration:.34,ease:"back.out(2)"}},{t0 + 0.45:.3f});
tl.to(["#cpl","#chs","#chc"],{{autoAlpha:0,duration:.14}},{t0 + dur:.3f});''')
    return t0, t0 + dur


def plate(j, c, p):
    img = j.images(p.get('image'))
    if not img:
        sys.exit('plate.image is missing')
    t0 = j.t(p['at'])
    t1 = j.t(p['until']) if p.get('until') else t0 + 2.2
    d = t1 - t0
    labels = [{'text': x} if isinstance(x, str) else x for x in p.get('labels', [])]
    ang = [-150, -25, 168, 38, -100, 120]
    R = 335
    pills = ''
    for k, lb in enumerate(labels[:6]):
        a = math.radians(ang[k])
        pills += (f'<div class="pw" style="left:{R * math.cos(a):.0f}px;top:{R * math.sin(a):.0f}px"><div class="pill" id="pil{k}">{html.escape(lb["text"])}</div></div>')
    c.css.append(f'''#bp{{left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse at 50% 40%,#E3CB9C 0%,#D1B07C 60%,#B8955F 100%)}}
.ring{{position:absolute;border-radius:50%;left:50%;top:50%}}
#orb{{left:540px;top:1000px;width:0;height:0}}
.pw{{position:absolute;display:grid;place-items:center;width:420px;height:100px;margin:-50px 0 0 -210px}}
.pill{{padding:12px 30px 14px;border-radius:22px;font:600 28px 'Inter';color:#3a2a14;background:rgba(255,246,224,.82);border:1.5px solid rgba(255,255,255,.7);
box-shadow:0 14px 30px rgba(90,60,20,.28);white-space:nowrap}}
#bpt{{left:0;width:1080px;top:420px;text-align:center;font:500 48px/1.25 'Inter';color:#fff;text-shadow:0 2px 12px rgba(90,55,10,.35)}}
#bpt em{{font:italic 400 84px/1 'Instrument Serif';color:#E8862A;text-shadow:none;display:inline-block}}''')
    c.body.append(f'''<div id="bp" class="a"><div id="bpt" class="a">{rich(p.get('title', ''))}</div>
<div class="a" id="bpc" style="left:540px;top:1000px;width:0;height:0"><div class="ring" style="width:590px;height:590px;margin:-295px 0 0 -295px;border:1.5px solid rgba(255,255,255,.45)"></div>
<div class="ring" style="width:520px;height:520px;margin:-260px 0 0 -260px;background:linear-gradient(145deg,rgba(255,255,255,.5),rgba(255,255,255,.12));border:1.5px solid rgba(255,255,255,.6);box-shadow:0 30px 60px rgba(90,55,10,.3)"></div>
<div class="ring" style="width:430px;height:430px;margin:-215px 0 0 -215px;background:#f1e4c4 url({c.asset(img[0])}) center/cover;box-shadow:0 10px 30px rgba(60,35,5,.35),inset 0 0 0 6px rgba(255,255,255,.7)"></div></div>
<div id="orb" class="a">{pills}</div></div>''')
    c.js.append(f'''tl.fromTo("#bp",{{autoAlpha:0}},{{autoAlpha:1,duration:.18}},{t0:.3f});
tl.fromTo("#bpc",{{scale:.7}},{{scale:1,duration:.5,ease:"back.out(1.6)"}},{t0:.3f});
tl.fromTo("#bpt",{{y:24,autoAlpha:0}},{{y:0,autoAlpha:1,duration:.3}},{t0 + 0.12:.3f});
tl.to("#orb",{{rotation:26,duration:{d:.2f},ease:"none"}},{t0:.3f});
tl.to(".pill",{{rotation:-26,duration:{d:.2f},ease:"none"}},{t0:.3f});
tl.to("#bp",{{autoAlpha:0,duration:.16}},{t1:.3f});''')
    for k, lb in enumerate(labels[:6]):
        at = j.t(lb['at']) if lb.get('at') else t0 + 0.35 + k * d / (len(labels) + 1)
        c.js.append(f'tl.fromTo("#pil{k}",{{scale:.3,autoAlpha:0}},{{scale:1,autoAlpha:1,duration:.3,ease:"back.out(2.2)"}},{at:.3f});')
    return t0, t1


def main(spec):
    j = Job(spec, 'wine')
    c = Comp(j)
    L = LOOKS['blue' if str(j.get('color', 'wine')) in ('blue', 'navy') else 'wine']
    S, eye_y, eye_to = float(j.get('scale', 0.66)), float(j.get('eye_y', 700)), float(j.get('eye_to', 900))
    dx = (540 - float(j.get('face_x', 540))) * S
    sp = spoken(j.words)
    keys = {k.lower() for k in j.get('keys', [])} | {bare(k) for k in j.get('keys', [])}
    c.css.append(f'''#bg{{left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse 70% 42% at 50% 36%,{L['spot']} 0%,{L['mid']} 55%,{L['edge']} 100%)}}
#vg{{left:0;top:0;width:1080px;height:1920px;background:linear-gradient(180deg,rgba(0,0,0,.28) 0%,transparent 18%,transparent 56%,rgba({','.join(str(int(L['dark'][i:i+2], 16)) for i in (1, 3, 5))},.55) 72%,rgba(12,1,5,.93) 90%)}}
#sp{{left:0;top:0;width:1080px;height:1920px;transform-origin:540px {eye_y:.0f}px;transform:translate({dx:.0f}px,{eye_to - eye_y:.0f}px) scale({S})}}
.m1{{width:1080px;height:1920px;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 9%,#000 91%,transparent 100%);mask-image:linear-gradient(90deg,transparent 0,#000 9%,#000 91%,transparent 100%)}}
.m2{{width:1080px;height:1920px;-webkit-mask-image:linear-gradient(180deg,#000 76%,transparent 97%);mask-image:linear-gradient(180deg,#000 76%,transparent 97%)}}
.fl{{position:absolute;border-radius:50%}}''')
    f = L['flare']
    c.body.append(f'''<div id="bg" class="a"></div>
<div id="fl" class="a" style="left:60px;top:230px;width:300px;height:300px">
<div class="fl" style="inset:90px;background:radial-gradient(circle,rgba(255,255,255,.95) 0%,rgba({f},.45) 30%,transparent 70%)"></div>
<div class="a" style="left:0;top:148px;width:300px;height:4px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.9),transparent)"></div>
<div class="a" style="left:148px;top:0;width:4px;height:300px;background:linear-gradient(180deg,transparent,rgba(255,255,255,.9),transparent)"></div></div>
<div class="a" style="left:-260px;top:1230px;width:1600px;height:130px;transform:rotate(-24deg);background:linear-gradient(90deg,transparent,rgba({f},.14),transparent);filter:blur(26px)"></div>''')
    c.js.append(f'tl.fromTo("#fl",{{scale:.8,rotation:-8,opacity:.55}},{{scale:1.2,rotation:12,opacity:1,duration:{c.dur:.2f},ease:"sine.inOut"}},0);')
    ph = j.get('phone', {})
    word = phone(j, c, L, sp, ph if isinstance(ph, dict) else {}, eye_to - 650) if ph is not False else None
    c.body.append('<div id="sp" class="a"><div class="m1"><div class="m2">' + c.video(j.cutout(), 'position:absolute;left:0;top:0;width:1080px;height:1920px', 'cut') + '</div></div></div>')
    c.body.append('<div id="vg" class="a"></div>')
    plates = []
    ch = j.get('chart')
    if ch:
        plates.append(chart(j, c, ch, L))
    pl = j.get('plate')
    if pl:
        plates.append(plate(j, c, pl))
    cds = j.get('cards') or []
    if cds:
        cards(j, c, cds)
    cp = j.get('chips')
    if cp is None:                   # one gold chip on the first number said, if there is one
        num = next((w for w in sp if any(ch_.isdigit() for ch_ in w[0])), None)
        cp = [{'label': num[0], 'at': num[1]}] if num else []
    chips(j, c, cp, L)
    captions(c, sp, keys | ({word.lower()} if word else set()), plates)
    j.finish(c)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

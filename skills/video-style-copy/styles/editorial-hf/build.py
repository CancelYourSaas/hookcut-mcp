#!/usr/bin/env python3
"""Editorial motion-graphics explainer (AI voice, no footage) rendered with HyperFrames.

    PY=~/claude-editing-skills/kit/.venv/bin/python
    $PY build.py video.json              # -> out/<name>.mp4 + out/<name>.sheet.jpg next to video.json
    $PY build.py video.json --prepare    # composition only (out/<name>.composition/)

Design language from styles/REFERENCE-buildarc.md (look 1). Voice: HyperFrames' local Kokoro
(`hyperframes tts`); word times: faster-whisper. See guide.md for the video.json format.
"""
import argparse
import difflib
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = Path(os.environ.get('EDITING_KIT', Path.home() / 'claude-editing-skills' / 'kit'))
SFX = HERE.parents[3] / 'hookcut' / 'sfx'          # hookcut's earshot sounds (MIT); optional
sys.path.insert(0, str(KIT))
import reel  # noqa: E402  (fps, sheet, render conventions shared with the editing skills)

HF = 'hyperframes@0.8.34'
W, H, FPS = 1080, 1920, 30
INK, RED, BLUE, GREY = '#1b1b1b', '#e75151', '#517bed', '#bdb6af'
LEAD, GAP, TAIL = 0.35, 0.18, 0.9            # silence before the first line, between scenes, after the last
PILLS_Y, HEAD_Y, VIS_Y, CAP_Y = 250, 318, 660, 1400

os.environ.setdefault('ONNXRUNTIME_NODE_INSTALL_CUDA', 'skip')
os.environ.setdefault('HYPERFRAMES_PYTHON', str(KIT / '.venv' / 'bin' / 'python'))


def esc(s):
    return html.escape(str(s))


def rich(s, tone):
    """'*word*' -> italic serif in the tone colour"""
    return re.sub(r'\*(.+?)\*', lambda m: f'<em style="color:{tone}">{m.group(1)}</em>', esc(s))


def norm(w):
    return re.sub(r'[^a-z0-9]', '', w.lower())


def duration(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'default=nw=1:nk=1', str(p)]))


# ---------------------------------------------------------------- voice + word times
def speak(text, voice, speed, work):
    key = hashlib.sha1(f'{voice}|{speed}|{text}'.encode()).hexdigest()[:12]
    out = work / f'voice_{key}.wav'
    if not out.exists():
        txt = work / f'voice_{key}.txt'
        txt.write_text(text)
        r = subprocess.run(['npx', '--yes', HF, 'tts', str(txt), '-v', voice, '-s', str(speed), '-o', str(out)],
                           capture_output=True, text=True)
        if not out.exists():
            sys.exit(f'tts failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}')
    return out


_model = None


def word_times(wav, script_words):
    """script words with (start, end): whisper timings matched onto the script, the rest interpolated"""
    global _model
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel(os.environ.get('WHISPER_MODEL', 'small.en'), device='cpu', compute_type='int8')
    import numpy as np
    # ponytail: decode with ffmpeg; faster-whisper's PyAV path breaks on newer av versions
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(wav), '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    segs, _ = _model.transcribe(np.frombuffer(raw, np.int16).astype(np.float32) / 32768, word_timestamps=True, language='en')
    heard = [w for s in segs for w in (s.words or []) if norm(w.word)]
    dur = duration(wav)
    t = [None] * len(script_words)
    sm = difflib.SequenceMatcher(None, [norm(w) for w in script_words], [norm(w.word) for w in heard], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            t[a + k] = (heard[b + k].start, heard[b + k].end)
    lo = heard[0].start if heard else 0.05
    hi = heard[-1].end if heard else dur - 0.1
    # ponytail: unmatched words (numbers read out, merged tokens) get char-proportional times between neighbours
    i = 0
    while i < len(t):
        if t[i] is not None:
            i += 1
            continue
        j = i
        while j < len(t) and t[j] is None:
            j += 1
        a = t[i - 1][1] if i else lo
        b = t[j][0] if j < len(t) else hi
        span = script_words[i:j]
        total = sum(len(w) + 1 for w in span)
        x = a
        for k, w in enumerate(span):
            d = (b - a) * (len(w) + 1) / total
            t[i + k] = (x, x + d)
            x += d
        i = j
    return t, dur


def chunks(words, maxw=4, maxc=22):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        text = ' '.join(words[k] for k in cur)
        if w[-1] in '.,?!:;' or len(cur) >= maxw or len(text) >= maxc:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------- visuals
CURSOR = (f'<svg width="46" height="46" viewBox="0 0 24 24"><path d="M4 2l15 9-6.5 1.6L9.8 19z" fill="{BLUE}" '
          f'stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>')


class Comp:
    def __init__(self):
        self.css, self.body, self.js, self.audio = [], [], [], []
        self.n = 0

    def id(self, p):
        self.n += 1
        return f'{p}{self.n}'

    def pop(self, el, t, y=40, d=0.55, scale=0.96):
        self.js.append(f'tl.fromTo("#{el}",{{autoAlpha:0,y:{y},scale:{scale}}},'
                       f'{{autoAlpha:1,y:0,scale:1,duration:{d},ease:"back.out(1.5)"}},{t:.3f});')

    def out(self, el, t, d=0.25):
        self.js.append(f'tl.to("#{el}",{{autoAlpha:0,y:-16,duration:{d},ease:"power2.in"}},{t:.3f});')

    def sfx(self, name, t, vol=0.3):
        p = SFX / f'{name}.flac'
        if p.exists():
            self.audio.append((p, t, vol))


def at(scene, word, default):
    """time of the first script word in this scene that matches `word` (or a number of seconds into the scene)"""
    if isinstance(word, (int, float)):
        return scene['t0'] + word
    if word:
        key = norm(str(word).split()[0])
        for w, (s, _) in zip(scene['words'], scene['times']):
            if norm(w) == key:
                return scene['t0'] + s
    return default


def visual(c, sc, v, t0, t1):
    kind = v.get('type')
    vid = c.id('v')
    show = at(sc, v.get('at'), t0 + 0.25)
    if kind == 'dark_card':
        bars = ''
        tracks = v.get('tracks', [[(0, 30, BLUE), (34, 22, '#8fa8f0'), (60, 30, BLUE)],
                                  [(8, 40, '#e9a23b'), (52, 38, '#e9a23b')],
                                  [(0, 55, '#57b77a'), (58, 32, '#57b77a')]])
        for r, track in enumerate(tracks):
            for k, (x, w, col) in enumerate(track):
                bid = c.id('b')
                bars += (f'<div id="{bid}" class="bar" style="left:{60 + x * 7.4:.0f}px;top:{232 + r * 74}px;'
                         f'width:{w * 7.4 - 10:.0f}px;background:{col}"></div>')
                c.js.append(f'tl.fromTo("#{bid}",{{scaleX:0}},{{scaleX:1,duration:.4,ease:"power3.out"}},'
                            f'{show + 0.25 + 0.12 * (r * 3 + k):.3f});')
        ph = c.id('ph')
        status = v.get('status', '')
        c.body.append(f'''<div id="{vid}" class="a dark" style="left:{(W - 900) // 2}px;top:{VIS_Y + 40}px">
<div class="tile">{esc(v.get('icon', '▶'))}</div><div class="ct">{esc(v.get('title', ''))}</div>
<div class="cs">{esc(v.get('sub', ''))}</div>
{f'<div class="st">● {esc(status)}</div>' if status else ''}
{bars}<div id="{ph}" class="playhead"></div>
<div class="lbl">{esc(v.get('label', ''))}</div></div>''')
        c.pop(vid, show)
        c.js.append(f'tl.fromTo("#{ph}",{{x:0}},{{x:690,duration:{max(1.0, t1 - show - 0.6):.2f},ease:"none"}},{show + 0.4:.3f});')
        if v.get('fail_at'):
            ft = at(sc, v['fail_at'], show + 1.5)
            c.js.append(f'tl.to("#{vid} .bar",{{background:"#4a4a4a",duration:.35}},{ft:.3f});')
            c.js.append(f'tl.to("#{vid} .st",{{color:"{RED}",borderColor:"{RED}",duration:.2}},{ft:.3f});')
        c.sfx('swoosh_in', show, 0.22)
    elif kind == 'diagram':
        nodes = v['nodes']
        n = len(nodes)
        nw, gap = (250, 85) if n == 3 else (300, 180)
        x0 = (W - (n * nw + (n - 1) * gap)) // 2
        y = VIS_Y + 150
        parts = []
        for k, label in enumerate(nodes):
            nid = c.id('n')
            parts.append(f'<div id="{nid}" class="a node" style="left:{x0 + k * (nw + gap)}px;top:{y}px;width:{nw}px">'
                         f'<span class="dot"></span>{esc(label)}</div>')
            nt = at(sc, (v.get('node_at') or [None] * n)[k], show + 0.45 * k)
            c.pop(nid, nt, y=24)
            c.sfx('pop', nt, 0.18)
            if k:
                lid = c.id('l')
                parts.append(f'<div id="{lid}" class="a line" style="left:{x0 + k * (nw + gap) - gap}px;'
                             f'top:{y + 57}px;width:{gap}px"></div>')
                c.js.append(f'tl.fromTo("#{lid}",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power2.out"}},{nt - 0.15:.3f});')
        for k, (txt, w) in enumerate(v.get('tags', [])):
            tid = c.id('t')
            parts.append(f'<div id="{tid}" class="a tag" style="left:0;width:{W}px;top:{y + 170 + k * 64}px;'
                         f'text-align:center"><span>{esc(txt)}</span></div>')
            c.pop(tid, at(sc, w, show + 1.2 + 0.3 * k), y=18)
        c.body.append(f'<div id="{vid}" class="a" style="inset:0">{"".join(parts)}</div>')
    elif kind == 'code':
        lines = v['lines']
        rows = []
        tw = at(sc, v.get('type_at'), show + 0.5)
        for k, line in enumerate(lines):
            rid = c.id('r')
            body = esc(line)
            if v.get('hl') and v['hl'] in line:
                body = body.replace(esc(v['hl']), f'<b class="hl">{esc(v["hl"])}</b>', 1)
            tick = '<i class="tick">✓</i>' if line.startswith('✓') else ''
            body = body.replace('✓', '', 1) if tick else body
            rows.append(f'<div class="row">{tick}<span id="{rid}" class="ty">{body}</span></div>')
            c.js.append(f'tl.fromTo("#{rid}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",'
                        f'duration:{0.25 + 0.018 * len(line):.2f},ease:"none"}},{tw + 0.75 * k:.3f});')
            c.sfx('click', tw + 0.75 * k, 0.15)
        c.body.append(f'<div id="{vid}" class="a code" style="left:{(W - 900) // 2}px;top:{VIS_Y + 80}px">'
                      f'<div class="tab">{esc(v.get("tab", "terminal"))}</div>{"".join(rows)}</div>')
        c.pop(vid, show)
    elif kind == 'tiles':
        items = v['items']
        cols = v.get('cols', 4)
        tw_, th_, g = 200, 150, 26
        x0 = (W - (cols * tw_ + (cols - 1) * g)) // 2
        parts = []
        for k, label in enumerate(items):
            r, q = divmod(k, cols)
            tid = c.id('t')
            parts.append(f'<div id="{tid}" class="a tl" style="left:{x0 + q * (tw_ + g)}px;top:{VIS_Y + 40 + r * (th_ + g)}px;'
                         f'width:{tw_}px;height:{th_}px"><div class="gl">{esc(label[0])}</div><div class="tn">{esc(label[1])}</div></div>')
            c.pop(tid, show + 0.08 * k, y=30, d=0.45, scale=0.85)
        c.body.append(f'<div id="{vid}" class="a" style="inset:0">{"".join(parts)}</div>')
        c.sfx('pop2', show, 0.2)
        if v.get('pick') is not None:
            pk = v['pick']
            r, q = divmod(pk, cols)
            pt = at(sc, v.get('pick_at'), show + 1.6)
            c.js.append(f'tl.to("#{vid} .tl:nth-child({pk + 1})",{{boxShadow:"0 0 0 5px {BLUE}, 0 18px 40px rgba(40,30,20,.18)",'
                        f'scale:1.06,duration:.3,ease:"back.out(2)"}},{pt:.3f});')
            v.setdefault('cursor', [x0 + q * (tw_ + g) + tw_ * 0.6, VIS_Y + 40 + r * (th_ + g) + th_ * 0.6, v.get('pick_at')])
    elif kind == 'steps':
        rows = []
        for k, (label, w) in enumerate(v['steps']):
            rid = c.id('s')
            rows.append(f'<div id="{rid}" class="srow"><i class="tick">✓</i>{esc(label)}</div>')
            st = at(sc, w, show + 0.6 + 0.7 * k)
            c.js.append(f'tl.fromTo("#{rid}",{{autoAlpha:.25,x:-10}},{{autoAlpha:1,x:0,duration:.3}},{st:.3f});')
            c.js.append(f'tl.fromTo("#{rid} .tick",{{scale:0}},{{scale:1,duration:.3,ease:"back.out(3)"}},{st:.3f});')
            c.sfx('click', st, 0.15)
        fid = c.id('f')
        end = at(sc, v['steps'][-1][1], show + 2.4)
        c.body.append(f'<div id="{vid}" class="a code" style="left:{(W - 900) // 2}px;top:{VIS_Y + 40}px">'
                      f'<div class="tab">{esc(v.get("tab", "pipeline"))}</div>{"".join(rows)}'
                      f'<div class="prog"><div id="{fid}" class="fill"></div></div></div>')
        c.pop(vid, show)
        c.js.append(f'tl.fromTo("#{fid}",{{scaleX:0}},{{scaleX:1,duration:{max(0.6, end - show):.2f},ease:"power1.inOut"}},{show + 0.4:.3f});')
    elif kind == 'number':
        c.body.append(f'<div id="{vid}" class="a big" style="left:0;width:{W}px;top:{VIS_Y + 60}px">'
                      f'<div class="bn">{rich(v["value"], BLUE)}</div><div class="bl">{esc(v.get("label", ""))}</div></div>')
        c.pop(vid, show, y=30)
    if kind:
        c.out(vid, t1 - 0.05)
    cur = v.get('cursor')
    if cur:
        x, y, w = cur
        ct = at(sc, w, show + 1.2)
        c.js.append(f'tl.fromTo("#cursor",{{autoAlpha:1,x:{W + 40},y:{y + 260}}},{{x:{x},y:{y},duration:.9,ease:"power2.inOut"}},{ct - 0.9:.3f});')
        c.js.append(f'tl.to("#cursor",{{scale:.82,duration:.08,yoyo:true,repeat:1}},{ct:.3f});')
        c.js.append(f'tl.to("#cursor",{{autoAlpha:0,duration:.2}},{t1 - 0.1:.3f});')
        c.sfx('click', ct, 0.3)
        if v.get('drop'):
            did = c.id('d')
            c.body.append(f'<div id="{did}" class="a tag" style="left:{x + 10}px;top:{y + 40}px"><span>{esc(v["drop"])}</span></div>')
            c.pop(did, ct + 0.05, y=-10, d=0.35)
            c.out(did, t1 - 0.05)


# ---------------------------------------------------------------- the page
CSS = f"""
@font-face{{font-family:'JB';font-weight:500;src:url(fonts/jetbrains-mono-500.woff2) format('woff2')}}
@font-face{{font-family:'JB';font-weight:700;src:url(fonts/jetbrains-mono-700.woff2) format('woff2')}}
#bg{{left:0;top:0;width:{W}px;height:{H}px;background:radial-gradient(ellipse 70% 55% at 50% 48%,#f7f3ef 0%,#f1ebe6 55%,#ebe4e2 100%)}}
#stage{{left:0;top:0;width:{W}px;height:{H}px;transform-origin:50% 45%}}
.pills{{left:0;width:{W}px;top:{PILLS_Y}px;display:flex;justify-content:center;gap:12px;visibility:hidden}}
.pl{{font:700 25px/1 'JB';letter-spacing:.06em;color:#9c958f;border:2px solid #d7d0ca;border-radius:25px;
  height:50px;min-width:50px;padding:0 10px;display:flex;align-items:center;justify-content:center}}
.pl.on{{background:{INK};border-color:{INK};color:#fff;padding:0 20px}}
.pl.red{{background:{RED};border-color:{RED};color:#fff;padding:0 20px}}
.hd{{left:40px;width:{W - 80}px;top:{HEAD_Y}px;text-align:center;font:400 136px/1.0 'Instrument Serif';color:{INK};letter-spacing:-.01em;visibility:hidden}}
.hd div{{white-space:nowrap}}
.hd em{{font-style:italic}}
.dark{{width:900px;height:560px;border-radius:26px;background:{INK};box-shadow:0 34px 70px rgba(40,25,15,.28);visibility:hidden;overflow:hidden}}
.dark .tile{{position:absolute;left:44px;top:44px;width:76px;height:76px;border-radius:18px;background:#fff;color:{INK};font:700 34px/76px Inter;text-align:center}}
.dark .ct{{position:absolute;left:142px;top:46px;font:700 40px Inter;color:#fff}}
.dark .cs{{position:absolute;left:142px;top:96px;font:500 24px 'JB';color:#8e8a86}}
.dark .st{{position:absolute;right:40px;top:52px;font:700 22px 'JB';letter-spacing:.08em;color:#cfcac5;border:2px solid #5b5754;border-radius:22px;padding:8px 18px}}
.dark .bar{{position:absolute;height:52px;border-radius:10px;transform-origin:0 50%}}
.dark .playhead{{position:absolute;left:96px;top:210px;width:4px;height:236px;background:#fff;border-radius:2px;box-shadow:0 0 12px rgba(255,255,255,.6)}}
.dark .lbl{{position:absolute;left:44px;bottom:36px;font:500 24px 'JB';letter-spacing:.14em;color:#8e8a86;text-transform:uppercase}}
.node{{height:116px;border-radius:22px;background:#fff;box-shadow:0 16px 36px rgba(40,25,15,.14);display:flex;align-items:center;
  justify-content:center;gap:14px;font:700 34px Inter;color:{INK};visibility:hidden}}
.node .dot{{width:16px;height:16px;border-radius:50%;background:{BLUE}}}
.line{{height:4px;background:{BLUE};transform-origin:0 50%;border-radius:2px}}
.tag{{visibility:hidden}}
.tag span{{display:inline-block;background:{BLUE};color:#fff;font:700 28px/1 'JB';padding:12px 22px;border-radius:30px;box-shadow:0 10px 24px rgba(81,123,237,.35)}}
.code{{width:900px;border-radius:22px;background:#fff;box-shadow:0 22px 50px rgba(40,25,15,.16);padding:70px 46px 46px;visibility:hidden}}
.code .tab{{position:absolute;left:36px;top:-22px;background:{BLUE};color:#fff;font:700 24px/1 'JB';padding:11px 20px;border-radius:12px}}
.code .row,.code .srow{{font:500 34px/1.75 'JB';color:{INK};white-space:nowrap;display:flex;align-items:center}}
.code .ty{{display:inline-block}}
.code .hl{{font-weight:700;color:{BLUE};background:rgba(81,123,237,.12);border:2px solid rgba(81,123,237,.5);border-radius:8px;padding:0 6px}}
.code .tick{{font-style:normal;color:{BLUE};font-weight:700;margin-right:18px;display:inline-block}}
.code .prog{{margin-top:30px;height:18px;border-radius:9px;background:#ece7e2;overflow:hidden}}
.code .fill{{height:100%;background:linear-gradient(90deg,#7d9cf2,{BLUE});transform-origin:0 50%}}
.tl{{border-radius:22px;background:#fff;box-shadow:0 14px 32px rgba(40,25,15,.13);visibility:hidden;text-align:center}}
.tl .gl{{font:400 66px/1 'Instrument Serif';color:{BLUE};margin-top:22px}}
.tl .tn{{font:700 21px 'JB';letter-spacing:.08em;color:#7f7873;text-transform:uppercase;margin-top:14px}}
.big{{text-align:center;visibility:hidden}}
.big .bn{{font:400 230px/1 'Instrument Serif';color:{INK}}}
.big .bn em{{font-style:italic}}
.big .bl{{font:700 26px 'JB';letter-spacing:.16em;color:#8a837d;text-transform:uppercase;margin-top:18px}}
.cap{{left:60px;width:{W - 120}px;top:{CAP_Y}px;text-align:center;font:700 60px/1.2 Inter;letter-spacing:-.015em;visibility:hidden}}
.cap span{{color:{GREY}}}
#cursor{{left:0;top:0;visibility:hidden;filter:drop-shadow(0 6px 10px rgba(30,60,160,.35))}}
"""


def build(spec_path, prepare=False):
    spec_path = Path(spec_path).resolve()
    spec = json.loads(spec_path.read_text())
    name = spec.get('name', spec_path.parent.name)
    outdir = spec_path.parent / 'out'
    work = outdir / '.work'
    work.mkdir(parents=True, exist_ok=True)
    voice, speed = spec.get('voice', 'am_michael'), spec.get('speed', 1.0)
    chapters = spec.get('chapters', [])

    # 1. voice + timings
    t = LEAD
    scenes = spec['scenes']
    for sc in scenes:
        sc['words'] = sc['say'].split()
        sc['wav'] = speak(sc['say'], voice, speed, work)
        sc['times'], sc['dur'] = word_times(sc['wav'], sc['words'])
        sc['t0'], sc['t1'] = t, t + sc['dur']
        t = sc['t1'] + GAP
    total = scenes[-1]['t1'] + TAIL
    for a, b in zip(scenes, scenes[1:]):
        a['t1'] = b['t0']                           # a scene's graphics stay until the next one starts
    scenes[-1]['t1'] = total

    # 2. composition
    c = Comp()
    c.css.append(CSS)
    for i, sc in enumerate(scenes):
        t0, t1 = sc['t0'], sc['t1']
        tone = RED if sc.get('tone') == 'red' else BLUE
        # pills: a red kicker before the chapters start, then the chapter row
        pid = c.id('p')
        if sc.get('chapter'):
            cur = sc['chapter']
            row = ''.join(f'<div class="pl on">{k + 1:02d} · {esc(ch)}</div>' if k + 1 == cur else
                          f'<div class="pl">{k + 1:02d}</div>' for k, ch in enumerate(chapters))
        elif sc.get('pill'):
            row = f'<div class="pl red">● {esc(sc["pill"])}</div>'
        else:
            row = ''
        if row:
            c.body.append(f'<div id="{pid}" class="a pills">{row}</div>')
            prev = scenes[i - 1] if i else {}
            same = prev and prev.get('chapter') == sc.get('chapter') and prev.get('pill') == sc.get('pill')
            c.js.append(f'tl.fromTo("#{pid}",{{autoAlpha:0,y:{0 if same else -10}}},{{autoAlpha:1,y:0,duration:{0.01 if same else 0.35}}},{t0:.3f});')
            c.js.append(f'tl.set("#{pid}",{{autoAlpha:0}},{t1:.3f});')
        # headline: line 1 lands at the scene start, line 2 blurs in on its first spoken word
        if sc.get('head'):
            hid = c.id('h')
            l1, l2 = (sc['head'] + [''])[:2]
            c.body.append(f'<div id="{hid}" class="a hd"><div class="h1">{rich(l1, tone)}</div>'
                          f'<div class="h2">{rich(l2, tone)}</div></div>')
            c.js.append(f'tl.set("#{hid}",{{autoAlpha:1}},{t0:.3f});')
            c.js.append(f'tl.fromTo("#{hid} .h1",{{autoAlpha:0,y:24,filter:"blur(14px)"}},{{autoAlpha:1,y:0,filter:"blur(0px)",duration:.5,ease:"power3.out"}},{t0:.3f});')
            if l2:
                first = re.sub(r'[*.,!?]', '', l2).split()[0]
                t2 = max(t0 + 0.3, at(sc, first, t0 + 0.6) - 0.1)
                c.js.append(f'tl.fromTo("#{hid} .h2",{{autoAlpha:0,y:24,filter:"blur(16px)"}},{{autoAlpha:1,y:0,filter:"blur(0px)",duration:.55,ease:"power3.out"}},{t2:.3f});')
            c.out(hid, t1 - 0.12, d=0.2)
        if sc.get('visual'):
            visual(c, sc, sc['visual'], t0, t1)
        # captions: 2-4 word chunks, words go grey -> ink as spoken, keys in blue
        keys = {norm(k) for k in sc.get('keys', [])}
        groups = chunks(sc['words'])
        for g, idx in enumerate(groups):
            cid = c.id('c')
            spans = ''
            for k in idx:
                wid = f'{cid}w{k}'
                spans += f'<span id="{wid}">{esc(sc["words"][k])}</span> '
                col = BLUE if norm(sc['words'][k]) in keys else INK
                c.js.append(f'tl.set("#{wid}",{{color:"{col}"}},{t0 + sc["times"][k][0]:.3f});')
            c.body.append(f'<div id="{cid}" class="a cap">{spans.strip()}</div>')
            gs = t0 + sc['times'][idx[0]][0] - 0.06
            ge = t0 + sc['times'][groups[g + 1][0]][0] - 0.06 if g + 1 < len(groups) else t1 - 0.12
            c.js.append(f'tl.set("#{cid}",{{autoAlpha:1}},{max(0, gs):.3f});')
            c.js.append(f'tl.set("#{cid}",{{autoAlpha:0}},{ge:.3f});')
        if i:
            c.sfx('whoosh', t0 - 0.05, 0.12)
        c.js.append(f'tl.fromTo("#stage",{{scale:1}},{{scale:1.025,duration:{t1 - t0:.2f},ease:"none"}},{t0:.3f});')
        c.audio.append((sc['wav'], t0, 1.0))

    # 3. write + render
    comp = outdir / f'{name}.composition'
    if comp.exists():
        shutil.rmtree(comp)
    (comp / 'assets').mkdir(parents=True)
    shutil.copytree(KIT / 'fonts', comp / 'fonts')
    for f in (HERE / 'fonts').glob('*.woff2'):
        shutil.copy(f, comp / 'fonts' / f.name)
    (comp / 'vendor').mkdir()
    shutil.copy(KIT / 'vendor' / 'gsap.min.js', comp / 'vendor' / 'gsap.min.js')
    audio_tags = []
    for k, (src, st, vol) in enumerate(c.audio):
        rel = f'assets/a{k:02d}{Path(src).suffix}'
        shutil.copy(src, comp / rel)
        audio_tags.append(f'<audio id="a{k}" src="{rel}" data-start="{st:.3f}" data-media-start="0" '
                          f'data-duration="{duration(src):.3f}" data-track-index="{k + 1}" data-volume="{vol}"></audio>')
    (comp / 'index.html').write_text(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>{reel.BASE_CSS}{''.join(c.css)}</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-fps="{FPS}" data-width="{W}" data-height="{H}">
<div id="bg" class="a"></div>
<div id="stage" class="a">
{chr(10).join(c.body)}
</div>
<div id="cursor" class="a">{CURSOR}</div>
{chr(10).join(audio_tags)}
<script src="vendor/gsap.min.js"></script>
<script>
(function () {{
const gsap = window.gsap;
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(c.js)}
tl.set({{}}, {{}}, {total:.3f});
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
}})();
</script>
</div>
</body>
</html>''')
    print(f'composition: {comp}  ({total:.1f} s, {len(scenes)} scenes)')
    if prepare:
        return comp
    raw = work / f'{name}.raw.mp4'
    if raw.exists():
        raw.unlink()
    r = subprocess.run(['npx', '--yes', HF, 'render', str(comp), '-o', str(raw), '--fps', str(FPS), '-q', 'high'],
                       capture_output=True, text=True)
    if not raw.exists():
        sys.exit(f'render failed:\n{r.stdout[-4000:]}\n{r.stderr[-4000:]}')
    out = outdir / f'{name}.mp4'
    # loudness like the reference (-14.7 LUFS integrated)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw), '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=7',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', str(out)], check=True)
    sheet = outdir / f'{name}.sheet.jpg'
    reel.sheet(out, sheet)
    print(f'DONE  {out}\ncheck {sheet}')
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('spec')
    ap.add_argument('--prepare', action='store_true')
    a = ap.parse_args()
    build(a.spec, a.prepare)

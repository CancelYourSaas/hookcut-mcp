"""block_captions: HyperFrames registry caption-style components (`hyperframes add caption-*`) rewritten for a
1080x1920 talking-head clip: the clip's own words and times, a transparent 1080-wide layout, placed under the chin.

The registry files are fetched once into ~/.cache/hyperframes-blocks/ and never committed. Every component is a
standalone 1920x1080 page with a hard-coded word list and grouping in its script, so the adapter works on the text:
  1. replace the word array (WORDS / TRANSCRIPT / W) with the clip's spoken words, in that component's field names
  2. regenerate the group / block / keyword tables that index into it (RAW_GROUPS, GROUPS, KEYWORDS, BLOCKS)
  3. swap 1920x1080 for 1080x1920, every 1400-1800 px text width for 880, scale fonts, set the vertical position
  4. set the duration to the clip's
and the result is mounted as a nested composition (data-composition-src) above the footage.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CACHE = Path(os.path.expanduser('~/.cache/hyperframes-blocks'))
HYPERFRAMES = 'hyperframes@0.8.34'
FILLERS = {'um', 'uh', 'er', 'erm', 'ah', 'hmm', 'mm', 'mhm', 'uhm'}
TEXT_W = 880            # 1080 minus 100 px each side
STOP = {'the', 'a', 'an', 'and', 'or', 'but', 'is', 'are', 'was', 'were', 'to', 'of', 'in', 'on', 'at', 'for', 'with',
        'that', 'this', 'it', 'if', 'i', 'we', 'you', 'what', 'out', 'as', 'so', 'be', 'have', 'had', 'my', 'me', 'our',
        "that's", "didn't", 'could', 'really', 'any'}

# arrays that hold the word list, in the order the adapter looks for them
ARRAYS = ('TRANSCRIPT', 'W', 'WORDS')
# how a component decides its first caption position: kind of anchor, and which CSS it uses
CENTRED = {'caption-kinetic-slam', 'caption-texture'}                  # one word at a time, centred on top:50%
EDITORIAL = {'caption-editorial-emphasis'}                             # BLOCKS of two left-aligned lines, top anchored
PARALLAX = {'caption-parallax-layers'}                                 # red word behind, white words in front
CAMERA = {'caption-camera-follow'}                                     # <template>, camera moves through a word pile


def fetch(name):
    """cached registry html of a caption component (plus any files it ships, e.g. textures)"""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f'{name}.html'
    if f.exists():
        return f
    env = dict(os.environ, ONNXRUNTIME_NODE_INSTALL_CUDA='skip')
    with tempfile.TemporaryDirectory() as td:
        Path(td, 'hyperframes.json').write_text('{}')
        r = subprocess.run(['npx', '--yes', HYPERFRAMES, 'add', name, '--dir', td, '--json', '--no-clipboard'],
                           capture_output=True, text=True, env=env)
        src = Path(td, 'compositions', 'components')
        if not (src / f'{name}.html').exists():
            sys.exit(f'hyperframes add {name} failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}')
        for p in src.iterdir():
            shutil.copy(p, CACHE / p.name)
    return f


def spoken(words):
    """[(text, start, end)] without fillers; every end after its start and no overlap with the next word"""
    out = [(w, s, e) for w, s, e in words if re.sub(r'\W', '', w.lower()) not in FILLERS and re.sub(r'\W', '', w)]
    res = []
    for i, (w, s, e) in enumerate(out):
        nxt = out[i + 1][1] if i + 1 < len(out) else None
        e = max(e, s + 0.08)
        if nxt is not None:
            e = min(e, max(nxt - 0.01, s + 0.05))
        res.append((w, round(s, 3), round(e, 3)))
    return res


def clean(w):
    return re.sub(r'[^\w\']', '', w.lower())


def make_groups(ws, maxw=3, maxc=16, gap=0.28):
    """[[first, last]] word index pairs: at most maxw words and maxc characters, broken at punctuation and pauses"""
    out, start, chars = [], 0, 0
    for i, (w, s, e) in enumerate(ws):
        chars += len(w) + 1
        nxt = ws[i + 1] if i + 1 < len(ws) else None
        full = i - start + 1 >= maxw or (nxt is not None and chars + len(nxt[0]) + 1 > maxc)
        if (w.endswith(('.', '?', '!', ',')) and i - start >= 1) or w.endswith(('.', '?', '!')) \
                or (nxt and nxt[1] - e > gap) or full or nxt is None:
            out.append([start, i])
            start, chars = i + 1, 0
    return out


def key_indices(ws, groups):
    """one emphasis word per group: the longest content word, only when it has 5+ letters"""
    keys = []
    for a, b in groups:
        best = max(range(a, b + 1), key=lambda i: len(clean(ws[i][0])) if clean(ws[i][0]) not in STOP else 0)
        if len(clean(ws[best][0])) >= 5 and clean(ws[best][0]) not in STOP:
            keys.append(best)
    return keys


def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def replace_array(src, name, literal):
    """replace `var NAME = [ ... ];` (bracket-balanced) with a new literal; None when the var is not a literal array"""
    m = re.search(rf'\bvar {name}\s*=\s*\[', src)
    if not m:
        return None
    i, depth, instr = m.end() - 1, 0, None
    while i < len(src):
        ch = src[i]
        if instr:
            if ch == '\\':
                i += 1
            elif ch == instr:
                instr = None
        elif ch in '"\'':
            instr = ch
        elif ch == '[':
            depth += 1
        elif ch == ']':
            depth -= 1
            if depth == 0:
                return src[:m.start()] + f'var {name} = {literal}' + src[i + 1:]
        i += 1
    return None


def word_array(src, name, ws, field):
    m = re.search(rf'\bvar {name}\s*=\s*\[\s*\{{([^}}]*)\}}', src)
    if not m:
        return None
    key = 'word' if re.search(r'\bword\s*:', m.group(1)) and not re.search(r'\btext\s*:', m.group(1)) else 'text'
    rows = ',\n'.join(f'  {{ {key}: {js_str(w)}, start: {s}, end: {e} }}' for w, s, e in ws)
    return replace_array(src, name, f'[\n{rows}\n]')


def adapt(name, src, ws, dur, y=1400, size=1.0, assets=None, layer=None):
    """the component html rewritten for this clip. ws = [(word, start, end)] filler-free; y = caption centre (px);
    size = font scale; assets(path) -> url of a file shipped with the component (textures)"""
    if not ws:
        sys.exit('block_captions: the clip has no spoken words')
    d = f'{dur:.3f}'
    groups = make_groups(ws, 1 if name in CENTRED else 3, 16)
    keys = key_indices(ws, groups)

    # ---- 1. words
    done = False
    for arr in ARRAYS:
        new = word_array(src, arr, ws, arr) if not (name in CAMERA) else None
        if new is not None:
            src, done = new, True
            break
    if not done and name not in CAMERA:
        sys.exit(f'block_captions: no word array found in {name}')

    # ---- 2. tables indexing the words
    def obj_groups():
        rows = []
        for k, (a, b) in enumerate(groups):
            nxt = ws[groups[k + 1][0]][1] if k + 1 < len(groups) else dur
            end = min(ws[b][2] + 0.35, nxt - 0.04, dur)
            rows.append(f'  {{ wordStart: {a}, wordEnd: {b}, start: {ws[a][1]}, end: {max(end, ws[a][1] + 0.2):.3f} }}')
        return '[\n' + ',\n'.join(rows) + '\n]'
    if re.search(r'\bvar RAW_GROUPS\s*=\s*\[', src):
        src = replace_array(src, 'RAW_GROUPS', json.dumps(groups))
    elif re.search(r'\bvar GROUPS\s*=\s*\[\s*\{', src):
        src = replace_array(src, 'GROUPS', obj_groups())
    kw_m = re.search(r'\bvar KEYWORDS\s*=\s*new Set\(\[\s*([^\]]*?)\s*\]\)', src)
    if kw_m:
        if re.match(r'\s*\d', kw_m.group(1)):
            lit = ', '.join(str(k) for k in keys)
        else:
            lit = ', '.join(js_str(clean(ws[k][0])) for k in keys)
        src = src[:kw_m.start(1)] + lit + src[kw_m.end(1):]
    src = re.sub(r'\s*//\s*HyperFrames, HTML, professional, code, cinema\.', '', src)

    if name in EDITORIAL:
        blocks = []
        for a, b in groups:
            idx = list(range(a, b + 1))
            em = [i for i in idx if i in keys]
            if em and em[-1] == idx[-1] and len(idx) > 1:
                blocks.append({'line1': [[i, 'n'] for i in idx[:-1]], 'line2': [[idx[-1], 'e']]})
            elif em:
                blocks.append({'line1': [[i, 'e' if i in em else 'n'] for i in idx], 'line2': None})
            else:
                blocks.append({'line1': [[i, 'n'] for i in idx], 'line2': None})
        src = replace_array(src, 'BLOCKS', json.dumps(blocks))
    if name in PARALLAX:
        blocks = []
        for a, b in groups:
            idx = list(range(a, b + 1))
            k = next((i for i in idx if i in keys), None)
            blocks.append({'behind': [[k]] if k is not None else None,
                           'front': [[i] for i in idx if i != k] or None})
        src = replace_array(src, 'BLOCKS', json.dumps(blocks))
        src = re.sub(r'wi_arr\[0\] === 7 \|\| wi_arr\[0\] === 18;[^\n]*', 'false;', src)

    # ---- 3. geometry 1920x1080 -> 1080x1920
    src = re.sub(r'(width|height)\s*:\s*(1920|1080)px', lambda m: f'{m.group(1)}: {1080 if m.group(2) == "1920" else 1920}px', src)
    src = re.sub(r'data-width="1920"', 'data-width="1080"', src)
    src = re.sub(r'data-height="1080"', 'data-height="1920"', src)
    src = src.replace('width=1920, height=1080', 'width=1080, height=1920')
    src = src.replace('x: -1920', 'x: -1080')
    src = re.sub(r'\b(1400|1600|1620|1720|1750|1800)\b', str(TEXT_W), src)
    src = re.sub(r'padding: 0 80px', 'padding: 0 100px', src)
    src = re.sub(r'left: 960px', 'left: 540px', src)
    # the sentence-wide dark gradients some components lay over the footage
    src = re.sub(r'(\.[a-z]+-overlay\s*\{[^}]*?)background:[^;]*?;', r'\1background: transparent;', src, flags=re.S)
    src = re.sub(r'(\.gl-overlay\s*\{[^}]*?)background:\s*linear-gradient\([^;]*?\);', r'\1background: transparent;', src, flags=re.S)

    # fonts
    def scale_css(m):
        return f'font-size: {round(int(m.group(1)) * size)}px'
    if size != 1.0:
        src = re.sub(r'font-size:\s*(\d+)px', scale_css, src)
        src = re.sub(r'\b((?:BASE|ACCENT|MIN|CAPTION)_FONT_SIZE\s*=\s*)(\d+)', lambda m: f'{m.group(1)}{round(int(m.group(2)) * size)}', src)
        src = re.sub(r'(fitFontSize\([^,()]+(?:\([^()]*\))?[^,()]*,\s*)(\d+)(,)', lambda m: f'{m.group(1)}{round(int(m.group(2)) * size)}{m.group(3)}', src)

    # vertical position
    bottom_edge = int(y + 70)
    if name in CENTRED:
        src = re.sub(r'top:\s*50%', f'top: {int(y)}px', src)
    elif name in EDITORIAL:
        src = re.sub(r'top:\s*580px', f'top: {int(y - 150)}px', src)
        src = re.sub(r'(\.safe-zone\s*\{[^}]*?)left:\s*60px', r'\1left: 100px', src, flags=re.S)
    elif name in PARALLAX:
        src = re.sub(r'top:\s*700px', f'top: {int(y - 100)}px', src)
        src = re.sub(r'top:\s*40px', f'top: {int(y - 1100)}px', src)
        src = re.sub(r'(\.(?:behind|front)-safe-zone\s*\{[^}]*?)left:\s*0;', r'\1left: 0;', src, flags=re.S)
    elif name not in CAMERA:
        m = re.search(r'bottom:\s*(\d+)px', src)
        if m:
            old = int(m.group(1))
            new = 1920 - bottom_edge
            src = src[:m.start()] + f'bottom: {new}px' + src[m.end():]
            # particle burst: the emitter sits 60 px above the caption baseline
            src = re.sub(r'(left: 540px;\s*bottom:\s*)\d+px', lambda mm: f'{mm.group(1)}{new + 60}px', src)

    # contrast on bright clothes: components that ship white type with a weak or no shadow
    extra = {'caption-particle-burst': '.bs-word{text-shadow:0 3px 14px rgba(0,0,0,.65),0 0 3px rgba(0,0,0,.5)}',
             'caption-weight-shift': '.caption-line{text-shadow:0 2px 14px rgba(0,0,0,.7),0 0 3px rgba(0,0,0,.55)}'}.get(name)
    if extra:
        src = src.replace('</style>', extra + '</style>', 1)
    if name in PARALLAX and layer:
        k = layer[0]
        for old in ('behind-stage', 'front-stage', 'parallax-layers'):
            src = src.replace(f'"{old}"', f'"{old}-{k}"').replace(f'id="{old}"', f'id="{old}-{k}"')
        src = src.replace('"bb"', f'"bb{k}"').replace('"fb"', f'"fb{k}"').replace('"caption-parallax-layers"', f'"caption-parallax-layers-{layer}"')
        src = src.replace('data-composition-id="caption-parallax-layers"', f'data-composition-id="caption-parallax-layers-{layer}"')
        src = src.replace('[data-composition-id="caption-parallax-layers"]', f'[data-composition-id="caption-parallax-layers-{layer}"]')
        # two copies of this component share one page: keep each one's `var`s out of the global scope
        i = src.rindex('<script>')
        j = src.index('</script>', i)
        src = src[:i] + '<script>(function () {' + src[i + 8:j] + '})();' + src[j:]
        hide = '.front-caption-layer' if layer == 'behind' else '.behind-caption-layer'
        src = src.replace('</style>', hide + '{display:none}</style>', 1)

    # ---- 4. duration
    src = re.sub(r'data-duration="\d+(?:\.\d+)?"', f'data-duration="{d}"', src)
    src = re.sub(r'\bvar (DURATION|DUR)\s*=\s*\d+(?:\.\d+)?', rf'var \1 = {d}', src)

    # ---- per-component tweaks
    if name == 'caption-texture':
        src = re.sub(r'compositions/components/"\s*\+\s*TEXTURE\s*\+\s*"\.png', '"+TEXTURE+".png', src)
        tex = assets(CACHE / 'lava.png') if assets else 'lava.png'
        src = re.sub(r'var TEXTURE_URL\s*=[^;]*;', f'var TEXTURE_URL = {js_str(tex)};', src)
    if name in CAMERA:
        return adapt_camera(src, ws, dur, y, d)
    return src, 0.0


def adapt_camera(src, ws, dur, y, d):
    """camera-follow has no word times (one word every STEP s) and fills the whole frame: give it the content words
    with their real start times, shrink its frame to an 880x420 strip under the chin, and show it only while words run"""
    pick = [(w, s, e) for w, s, e in ws if clean(w) not in STOP and len(clean(w)) > 2][:14]
    if len(pick) < 3:
        pick = ws[:14]
    rows = ',\n'.join(f'  {{ text: {js_str(clean(w))}, t: {s}{", accent: true" if len(clean(w)) >= 7 else ""} }}' for w, s, e in pick)
    src = replace_array(src, 'WORDS', f'[\n{rows}\n]')
    src = src.replace('var t = i * STEP;', 'var t = WORDS[i].t - WORDS[0].t;')
    src = src.replace('var wideAt = (WORDS.length - 1) * STEP + 0.62;', f'var wideAt = {round(pick[-1][1]-pick[0][1]+0.62,3)};')
    t0 = pick[0][1]
    src = src.replace('var DUR = 9;', f'var DUR = {max(dur - t0, 1):.3f};')
    src = re.sub(r'(#cf-vignette\s*\{)', r'\1 display: none;', src)
    src = src.replace('data-duration="9"', f'data-duration="{max(dur - t0, 1):.3f}"')
    return src, t0

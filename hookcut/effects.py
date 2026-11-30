"""Video effects as ffmpeg filter fragments: [base] (OW x OH, time from 0) -> [fx], same size, fps and duration."""

import math
import re
from typing import NamedTuple


class C(NamedTuple):
    W: int
    H: int
    fps: float
    dur: float
    hits: list
    accent: str | None = None  # brand accent, RRGGBB
    title: str = ""  # text_behind text
    pops: tuple = ()  # word_pop: (text, time) pairs
    matte: str = "mt"  # label of the grayscale speaker matte stream
    bg: int | None = None  # input index of a looped background image (bg_swap)
    cuts: tuple = ()  # output times of jump cuts inside the clip (jump_zoom)


def _env(c: C, length: float) -> str:
    """Expression that is 1 at each hit and falls linearly to 0 over `length` seconds."""
    return "+".join(f"between(t,{h:.3f},{h + length:.3f})*(1-(t-{h:.3f})/{length})" for h in c.hits) or "0"


def _on(c: C, length: float) -> str:
    return "+".join(f"between(t,{h:.3f},{h + length:.3f})" for h in c.hits) or "0"


def _zoom(c: C, a: str, b: str, z: str) -> str:
    """Zoom by z(t) around the center: scale up per frame, crop back to size (n/fps is t on the output grid)."""
    z = z.replace("T", f"(n/{c.fps})")
    return (f"[{a}]scale=w='trunc({c.W}*({z})/2)*2':h='trunc({c.H}*({z})/2)*2':eval=frame:flags=bicubic,"
            f"crop={c.W}:{c.H},setsar=1[{b}]")


def _seeded(i: int, salt: int) -> float:
    """Deterministic pseudo-random phase in [0, 2*PI) per (index, channel)."""
    x = math.sin(i * 12.9898 + salt * 78.233) * 43758.5453
    return (x - math.floor(x)) * 2 * math.pi


def _chain(f: str):
    return lambda c, a, b: f"[{a}]{f}[{b}]"


def _punch(c: C, a: str, b: str) -> str:
    # spring (zeta .6, w0 32) to 1.15x on every other hit, spring back out on the next; max() clamps the release undershoot
    # ponytail: max(T-h,0) keeps exp() finite before the hit (inf*0 would be NaN)
    st = "".join(f"{'-+'[i % 2 == 0]}gte(T,{h:.3f})*(1-exp(-19.2*max(T-{h:.3f},0))*(cos(25.6*(T-{h:.3f}))+0.75*sin(25.6*(T-{h:.3f}))))"
                 for i, h in enumerate(c.hits))
    return _zoom(c, a, b, f"max(1+0.15*(0{st}),1)")


def _shake(c: C, a: str, b: str) -> str:
    # impact shake: decaying 7-9 Hz offsets and a little roll, landing 60 ms after the zoom; per-hit seeded phases
    k, dx, dy, rl = min(c.W, c.H) / 1080, [], [], []  # short side: 16:9 keeps its corners covered
    for i, h in enumerate(c.hits):
        s0 = h + 0.06
        env = f"between(t,{s0:.3f},{s0 + 0.4:.3f})*exp(-max(t-{s0:.3f},0)/0.09)"
        for L, f, j in ((dx, 7.3, 1), (dy, 8.9, 2), (rl, 6.1, 3)):
            L.append(f"{env}*sin(2*PI*{f}*(t-{s0:.3f})+{_seeded(i, j):.3f})")
    w, h = int(c.W * 1.07) // 2 * 2, int(c.H * 1.07) // 2 * 2
    return (f"[{a}]scale={w}:{h},rotate=a='0.012*({'+'.join(rl) or '0'})':fillcolor=black,"
            f"crop={c.W}:{c.H}:x='(in_w-out_w)/2+{18 * k:.3f}*({'+'.join(dx) or '0'})':"
            f"y='(in_h-out_h)/2+{14 * k:.3f}*({'+'.join(dy) or '0'})',setsar=1[{b}]")


def _handheld(c: C, a: str, b: str) -> str:
    # never-still camera: incommensurate slow sines (periods 4.5/1.8/3.0/2.25 s) so it does not visibly loop
    k, p = c.W / 1080, [_seeded(0, 20 + j) for j in range(5)]
    w, h = int(c.W * 1.04) // 2 * 2, int(c.H * 1.04) // 2 * 2
    return (f"[{a}]scale={w}:{h},rotate=a='0.0045*sin(2*PI*t/4.5+{p[4]:.3f})':fillcolor=black,"
            f"crop={c.W}:{c.H}:x='(in_w-out_w)/2+{k:.4f}*(5*sin(2*PI*t/4.5+{p[0]:.3f})+2.5*sin(2*PI*t/1.8+{p[1]:.3f}))':"
            f"y='(in_h-out_h)/2+{k:.4f}*(4*sin(2*PI*t/3.0+{p[2]:.3f})+2*sin(2*PI*t/2.25+{p[3]:.3f}))',setsar=1[{b}]")


def _pulse(c: C, a: str, b: str) -> str:
    st = "+".join(f"gte(T,{h:.3f})*lt(T,{h + 0.6:.3f})*exp(-max(T-{h:.3f},0)/0.12)" for h in c.hits) or "0"
    return _zoom(c, a, b, f"1+0.03*({st})")


def _jump_zoom(c: C, a: str, b: str) -> str:
    # a hard cut hides the framing change: toggle 1.0x / 1.1x at every cut (at the key words when there are no cuts)
    return _zoom(c, a, b, "1+0.1*mod(" + ("+".join(f"gte(T,{t:.3f})" for t in (c.cuts or c.hits)) or "0") + ",2)")


def _bloom(c: C, a: str, b: str) -> str:
    return (f"[{a}]split[{b}x][{b}y];[{b}y]scale={c.W // 4}:{c.H // 4},gblur=sigma={max(6 * c.W / 1080, 1):.2f},eq=brightness=0.05,"
            f"scale={c.W}:{c.H}:flags=bicubic,format=gbrp[{b}g];[{b}x]format=gbrp[{b}a];"
            f"[{b}a][{b}g]blend=all_mode=screen:all_opacity=0.28:shortest=1,format=yuv420p,setsar=1[{b}]")


def _glitch(c: C, a: str, b: str) -> str:
    on, e = _on(c, 0.3), _env(c, 0.3)
    y1, y2 = int(c.H * 0.35) // 2 * 2, int(c.H * 0.65) // 2 * 2
    sh = int(c.H * 0.08) // 2 * 2
    return (f"[{a}]rgbashift=rh=-14:bh=14:gv=3:enable='{on}',noise=alls=35:allf=t:enable='{on}',split=3[{b}x][{b}s1][{b}s2];"
            f"[{b}s1]crop={c.W}:{sh}:0:{y1}[{b}c1];[{b}s2]crop={c.W}:{sh}:0:{y2}[{b}c2];"
            f"[{b}x][{b}c1]overlay=x='({e})*60*sin(t*97)':y={y1}:enable='{on}'[{b}o];"
            f"[{b}o][{b}c2]overlay=x='-({e})*45*cos(t*61)':y={y2}:enable='{on}',setsar=1[{b}]")


def _blur_in(c: C, a: str, b: str) -> str:
    # gblur sigma is not time-varying: overlay a blurred copy whose alpha fades out
    return (f"[{a}]split[{b}x][{b}y];[{b}y]trim=end=0.8,setpts=PTS-STARTPTS,gblur=sigma=24,format=yuva420p,"
            f"fade=t=out:st=0:d=0.8:alpha=1[{b}z];[{b}x][{b}z]overlay=eof_action=pass,setsar=1[{b}]")


def _light_leak(c: C, a: str, b: str) -> str:
    return (f"gradients=s={c.W // 8}x{c.H // 8}:r={c.fps}:d={c.dur + 1:.2f}:c0=0xffa040:c1=0x000000:x0=0:y0=0:x1={c.W // 8}:y1={c.H // 8}:speed=0.03,"
            # screen-blend in RGB: in YUV it also brightens the chroma planes, which reads as a magenta cast
            f"scale={c.W}:{c.H},format=gbrp[{b}g];[{a}]format=gbrp[{b}a];[{b}a][{b}g]blend=all_mode=screen:all_opacity=0.55:shortest=1,format=yuv420p[{b}]")


def _letterbox(c: C, a: str, b: str) -> str:
    return f"[{a}]drawbox=0:0:iw:ih*0.11:black:fill,drawbox=0:ih*0.89:iw:ih*0.11:black:fill[{b}]"


def _hex(h: str) -> tuple[int, int, int]:
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _mix(h: str, k: float, white: float = 0.0) -> str:
    return "0x%02X%02X%02X" % tuple(int(min(v * k + (255 - v * k) * white, 255)) for v in _hex(h))


def _ass_doc(W: int, H: int, events: list[str]) -> str:
    return (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Big,Montserrat Black,100,&H00FFFFFF&,&H000000FF&,&H00000000&,&H00000000&,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n" + "\n".join(events) + "\n")


def _bgr(h: str) -> str:
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}&"


def _lines(text: str, per: int) -> list[str]:
    """Greedy word wrap into lines of about `per` characters."""
    out = []
    for w in text.upper().replace("{", "(").replace("}", ")").split():
        if out and len(out[-1]) + 1 + len(w) <= per:
            out[-1] += " " + w
        else:
            out.append(w)
    return out


def ass_text_behind(c: C) -> str:
    """Huge title that scales in over 0.5 s, stays 3.5 s, then fades; drawn under the speaker."""
    # short lines, set wider than the frame, so letters peek out around the speaker's head and shoulders
    ls = _lines(c.title, 9)
    size = min(1.25 * c.W / (max(len(x) for x in ls) * 0.74), 0.34 * c.W)
    end = min(3.5, c.dur)
    t = f"{{\\an5\\pos({c.W // 2},{int(c.H * 0.40)})\\fs{size:.0f}\\fscx135\\fscy135\\fad(250,400)\\t(0,500,0.6,\\fscx100\\fscy100)\\t(500,{end * 1000:.0f},\\fscx106\\fscy106)}}" + "\\N".join(ls)
    return _ass_doc(c.W, c.H, [f"Dialogue: 0,0:00:00.00,{_ts(end)},Big,,0,0,0,,{t}"])


def _ts(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ass_word_pop(c: C) -> str:
    """Emphasis words as colored stickers: sprung scale-in (overshoots to ~112 %), a slight tilt, gone after 0.8 s; 0.05 s after the hit."""
    k, acc, ev = c.W / 1080, (c.accent or "7C3AED").lstrip("#"), []
    ink = "111111" if (0.299 * _hex(acc)[0] + 0.587 * _hex(acc)[1] + 0.114 * _hex(acc)[2]) > 150 else "FFFFFF"
    for i, (text, t) in enumerate(c.pops):
        ls = _lines(text, 12)
        size = min(104 * k, 0.62 * c.W / (max(len(x) for x in ls) * 0.8))
        x = c.W // 2 + (-1) ** i * int(0.2 * c.W)  # over the shoulders, clear of the face
        y = int(c.H * 0.47)
        rot = (-1) ** i * (2 + 3 * _seeded(i, 7) / (2 * math.pi))
        ms = 800
        tags = (f"\\an5\\pos({x},{y})\\fs{size:.0f}\\1c{_bgr(ink)}\\3c{_bgr(acc)}\\bord{26 * k:.0f}"
                f"\\4c&H00000000&\\shad{7 * k:.0f}\\frz{rot:.1f}\\fscx40\\fscy40"
                "\\t(0,30,\\fscx56\\fscy56)\\t(30,60,\\fscx84\\fscy84)\\t(60,90,\\fscx105\\fscy105)\\t(90,126,\\fscx112\\fscy112)"  # sampled spring, zeta .45, w0 28
                "\\t(126,180,\\fscx104\\fscy104)\\t(180,240,\\fscx98\\fscy98)\\t(240,300,\\fscx100\\fscy100)"
                f"\\t({ms - 150},{ms},\\fscx90\\fscy90\\alpha&HFF&)")
        t += 0.05  # stagger after the hit
        ev.append(f"Dialogue: 0,{_ts(t)},{_ts(t + ms / 1000)},Big,,0,0,0,,{{{tags}}}" + "\\N".join(ls))
    return _ass_doc(c.W, c.H, ev)


def pops(cap_words: list, emphasis: list[str], hit_times: list[float]) -> list[tuple[str, float]]:
    """(text, time) for each hit that lands on an emphasis word; the whole phrase when one starts there."""
    norm = lambda s: re.sub(r"[^\w']", "", s.lower())  # noqa: E731
    words, out = [norm(w) for w, _, _ in cap_words], []
    for h in hit_times:
        i = next((j for j, (_, s, _e) in enumerate(cap_words) if abs(s - h) < 1e-3), None)
        if i is None:
            continue
        n = 1
        for phrase in emphasis:
            toks = [norm(t) for t in phrase.split() if norm(t)]
            if toks and words[i:i + len(toks)] == toks:
                n = max(n, len(toks))
        if any(words[i] == norm(t) for p in emphasis for t in p.split()):
            out.append((" ".join(re.sub(r"[.,;:!?]+$", "", w) for w, _, _ in cap_words[i:i + n]), h))
    return out


def ass_files(names: list[str], c: C) -> dict[str, str]:
    """Extra .ass files the effects reference by name (written next to the captions)."""
    out = {}
    if "text_behind" in names:
        out["tb.ass"] = ass_text_behind(c)
    if "word_pop" in names:
        out["wp.ass"] = ass_word_pop(c)
    return out


def _compose(c: C, names: list[str], a: str, b: str) -> str:
    """Speaker cut-out stage: [a] (frame) + [c.matte] (gray) -> [b].
    bottom to top: background look / swap, frozen background on hits, text behind, glow, shadow, outline, speaker, echo."""
    W, H, fps, k = c.W, c.H, c.fps, c.W / 1080
    s, P = set(names), []
    neon = "neon_outline" in s
    ol = "sticker_outline" in s or "freeze_pop" in s or neon
    acc = (c.accent or "7C3AED").lstrip("#")
    swap = "bg_swap" in s
    pop = _on(c, 0.5) if "freeze_pop" in s else "0"
    push = f"+0.12*T/{c.dur:.3f}" if "subject_push" in s else ""
    freeze = "+0.12*(" + ("+".join(f"between(T,{h:.3f},{h + 0.5:.3f})*min((T-{h:.3f})/0.08,1)" for h in c.hits) or "0") + ")"
    z = ("1" + (freeze if "freeze_pop" in s else "") + push).replace("T", f"(n/{fps})")
    scaled = "freeze_pop" in s or push
    ay = "1" if push else "0.5"  # push grows from the bottom edge so the bigger speaker covers the original in the background
    P.append(f"[{a}]split={1 if swap else 2}" + "".join(f"[{b}a{i}]" for i in range(1 if swap else 2)))
    fg = f"{b}a0"
    m = [f"{b}m{i}" for i in range(2 if ol else 1)]
    # tmix averages the last 3 frames (1 2 1) against edge flicker; trim+tpad re-center its one-frame lag, frame count unchanged
    P.append(f"[{c.matte}]format=gray,tmix=frames=3:weights='1 2 1',trim=start_frame=1,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=1,split={len(m)}" + "".join(f"[{x}]" for x in m))
    # background
    if swap and c.bg is not None:
        P.append(f"[{c.bg}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},format=yuv420p,setsar=1[{b}bg]")
    elif swap:
        P.append(f"gradients=s={W // 4}x{H // 4}:r={fps}:d={c.dur + 1:.2f}:c0={_mix(acc, 0.3)}:c1=0x{acc}:c2={_mix(acc, 0.7, 0.35)}:nb_colors=3:"
                 f"x0=0:y0=0:x1={W // 4}:y1={H // 4}:speed=0.02,scale={W}:{H}:flags=bicubic,format=yuv420p,setsar=1[{b}bg]")
    else:
        f = []
        if "color_pop" in s:
            f.append("hue=s=0,eq=contrast=1.1:brightness=-0.05")
        if "portrait" in s:
            f.append(f"scale={W // 4}:{H // 4},gblur=sigma=5,scale={W}:{H}:flags=bicubic,eq=brightness=-0.08")
        if "spotlight" in s:
            f.append("eq=brightness=-0.14:saturation=0.6,vignette=angle=PI/2.2")
        P.append(f"[{b}a1]{','.join(f) or 'null'}[{b}bg]")
    bg = f"{b}bg"
    if "freeze_pop" in s:
        n = len(c.hits)
        P.append(f"[{bg}]split={n + 1}" + "".join(f"[{b}b{i}]" for i in range(n + 1)))
        bg = f"{b}b{n}"
        for i, h in enumerate(c.hits):
            P.append(f"[{b}b{i}]trim=start={h:.3f}:end={h + 1.5 / fps:.3f},setpts=PTS-STARTPTS,loop=loop={int(0.5 * fps) + 2}:size=1:start=0,"
                     f"setpts=PTS+{h:.3f}/TB,eq=brightness=-0.22:saturation=0.8[{b}z{i}]")
            P.append(f"[{bg}][{b}z{i}]overlay=eof_action=pass:enable='between(t,{h:.3f},{h + 0.5:.3f})'[{b}f{i}]")
            bg = f"{b}f{i}"
    if "text_behind" in s:
        P.append(f"[{bg}]ass=tb.ass:fontsdir=fonts[{b}t]")
        bg = f"{b}t"
    # speaker layers: shadow, outline (matte grown by blur + steep curve), speaker; all scaled together on freeze hits
    def layer(src: str, name: str, enable: str | None = None, dy: int = 0) -> None:
        nonlocal bg
        if scaled:
            P.append(f"[{src}]scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2':eval=frame:flags=bicubic[{name}s]")
            src, pos = f"{name}s", f"x='(W-w)/2':y='(H-h)*{ay}+{dy}'"
        else:
            pos = f"x=0:y={dy}"
        P.append(f"[{bg}][{src}]overlay={pos}:eof_action=pass" + (f":enable='{enable}'" if enable else "") + f"[{name}o]")
        bg = f"{name}o"

    P.append(f"[{fg}][{m[0]}]alphamerge" + (f",split=3[{b}sp][{b}e0][{b}e1]" if "echo" in s else f"[{b}sp]"))
    if ol:
        r = 17 * k
        d = [f"{b}d0"] + [f"{b}d1"] * ("sticker_outline" in s) + [f"{b}d2"] * neon
        P.append(f"[{m[1]}]scale={W // 2}:{H // 2},gblur=sigma={r / 2 / 1.75:.2f},lut=y='clip((val-10)*12,0,255)',"
                 f"scale={W}:{H}:flags=bicubic,gblur=sigma=1.2,format=gray,split={len(d)}" + "".join(f"[{x}]" for x in d))
        if neon:  # accent glow: the grown matte blurred wide, then the outline itself in the accent
            P.append(f"[{b}d2]gblur=sigma={24 * k:.1f},lut=y='min(val*1.6,255)'[{b}ga];color=c=0x{acc}:s={W}x{H}:r={fps}:d={c.dur + 1:.2f}[{b}gc];"
                     f"[{b}gc][{b}ga]alphamerge[{b}gl]")
            layer(f"{b}gl", f"{b}lg")
        if "sticker_outline" in s:
            P.append(f"[{b}d1]gblur=sigma={13 * k:.1f},lut=y='val*0.45'[{b}sa];color=c=black:s={W}x{H}:r={fps}:d={c.dur + 1:.2f}[{b}bk];"
                     f"[{b}bk][{b}sa]alphamerge[{b}sh]")
            layer(f"{b}sh", f"{b}ls", dy=int(12 * k))
        P.append(f"color=c={'0x' + acc if neon else 'white'}:s={W}x{H}:r={fps}:d={c.dur + 1:.2f}[{b}wh];[{b}wh][{b}d0]alphamerge[{b}ow]")
        layer(f"{b}ow", f"{b}lo", None if "sticker_outline" in s or neon else pop)
    layer(f"{b}sp", f"{b}lf")
    if "echo" in s:  # two fading copies of the speaker from 0.25 s and 0.5 s ago, over the live one (they match it wherever nothing moves)
        for i, (lag, op) in enumerate(((0.5, 0.3), (0.25, 0.45))):
            P.append(f"[{b}e{1 - i}]format=yuva420p,colorchannelmixer=aa={op},tpad=start_duration={lag}:color=black@0,"
                     f"trim=duration={c.dur:.3f}[{b}eg{i}]")
            layer(f"{b}eg{i}", f"{b}le{i}")
    P.append(f"[{bg}]format=yuv420p,setsar=1[{b}]")
    return ";".join(P)


CUTOUT = ("text_behind", "portrait", "color_pop", "bg_swap", "sticker_outline", "freeze_pop",
          "neon_outline", "echo", "spotlight", "subject_push")
_CUT_DOC = {
    "text_behind": "Title in huge letters BEHIND the speaker (animates in, stays ~3.5 s; replaces the top title bar). Needs the speaker cut-out",
    "portrait": "Portrait mode: blurred, slightly darker background, sharp speaker. Needs the speaker cut-out",
    "color_pop": "Black-and-white background, speaker in full color. Needs the speaker cut-out",
    "bg_swap": "Background replaced by an animated gradient in the brand accent, or by clip.background (image path). Needs the speaker cut-out",
    "sticker_outline": "Thick white sticker outline and soft shadow around the speaker. Needs the speaker cut-out",
    "freeze_pop": "On each key word the background freezes and darkens, the outlined speaker punches up to 1.12x for 0.5 s. Needs the speaker cut-out",
    "neon_outline": "Glowing neon outline in the brand accent around the speaker. Needs the speaker cut-out",
    "echo": "Two fading ghost copies trail the speaker's movement (0.25 s and 0.5 s behind). Needs the speaker cut-out",
    "spotlight": "Dark, desaturated background with heavy vignette; the speaker stays bright. Needs the speaker cut-out",
    "subject_push": "Speaker slowly grows to 1.12x over the clip while the background stays still (3D push-in). Needs the speaker cut-out",
}


EFFECTS = {
    "cinematic": ("Teal-orange grade with a little extra contrast", _chain(
        "curves=r='0/0 0.25/0.20 0.75/0.82 1/1':g='0/0 0.5/0.5 1/1':b='0/0.06 0.5/0.52 1/0.92',eq=contrast=1.08:saturation=1.15")),
    "bw": ("High-contrast black and white", _chain("hue=s=0,eq=contrast=1.35:brightness=-0.02")),
    "vintage": ("Faded warm film look with light grain", _chain(
        "curves=r='0/0.06 1/0.97':g='0/0.04 1/0.92':b='0/0.10 1/0.80',eq=saturation=0.8,noise=alls=8:allf=t")),
    "warm": ("Warm, golden color shift", _chain("colorbalance=rs=0.08:rm=0.06:bs=-0.08:bm=-0.06,eq=saturation=1.08")),
    "cool": ("Cool, blue color shift", _chain("colorbalance=rs=-0.08:rm=-0.06:bs=0.08:bm=0.06,eq=saturation=1.05")),
    "vhs": ("Old VHS tape: chroma bleed, noise, soft picture", _chain(
        "chromashift=crh=6:cbh=-6,noise=alls=18:allf=t+u,gblur=sigma=1.2,eq=saturation=1.3:contrast=0.95")),
    "vignette": ("Dark edges that pull the eye to the center", _chain("vignette=PI/4")),
    "grain": ("Film grain", _chain("noise=alls=14:allf=t")),
    "letterbox": ("Cinematic black bars at top and bottom inside the frame", _letterbox),
    "light_leak": ("Soft warm light that drifts across the picture", _light_leak),
    "slow_zoom": ("Gentle push-in from 1.0x to 1.08x over the clip (sine ease)", lambda c, a, b: _zoom(
        c, a, b, f"pow(1.08,(1-cos(PI*T/{c.dur:.3f}))/2)")),
    "slow_pull": ("Gentle pull-back from 1.08x to 1.0x over the clip (sine ease)", lambda c, a, b: _zoom(
        c, a, b, f"pow(1.08,1-(1-cos(PI*T/{c.dur:.3f}))/2)")),
    "zoom_intro": ("Starts at 1.35x and eases to 1.0x in the first 0.8 s", lambda c, a, b: _zoom(
        c, a, b, "pow(1.35,1-(1-pow(1-min(T/0.8,1),4)))")),
    "punch_in": ("Springy zoom to 1.15x on key words, springs back out on the next (jump-cut feel)", _punch),
    "pulse": ("Subtle 3% zoom pulse on key words that decays in ~0.3 s (the pro alternative to punch_in)", _pulse),
    "jump_zoom": ("Talking-head jump-cut trick: framing toggles between 1.0x and 1.1x at every cut (at key words when there are no cuts)", _jump_zoom),
    "shake": ("Impact shake (0.4 s decay, with a little roll) on key words", _shake),
    "handheld": ("Never-still handheld camera drift for the whole clip", _handheld),
    "flash": ("Quick white flash (0.22 s, quadratic decay) on key words", lambda c, a, b: (
        f"[{a}]eq=brightness='min(0.8,"
        + ("+".join(f"between(t,{h:.3f},{h + 0.22:.3f})*0.8*pow(1-(t-{h:.3f})/0.22,2)" for h in c.hits) or "0")
        + f")':eval=frame[{b}]")),
    "rgb_split": ("Chromatic aberration burst (0.25 s) on key words", lambda c, a, b: (
        f"[{a}]rgbashift=rh=-10:bh=10:gh=3:enable='{_on(c, 0.25)}'[{b}]")),
    "glitch": ("Glitch burst (0.3 s) on key words: RGB shift, noise, sliding bands", _glitch),
    "fade_in": ("Fade in from black over 0.5 s", _chain("fade=t=in:st=0:d=0.5")),
    "fade_out": ("Fade out to black over the last 0.6 s", lambda c, a, b: f"[{a}]fade=t=out:st={max(c.dur - 0.6, 0):.3f}:d=0.6[{b}]"),
    "bloom": ("Soft glow: blurred, brightened copy screen-blended over the picture", _bloom),
    "sharpen": ("Contrast-adaptive sharpen (restores crispness lost to upscaling a 1080p crop)", _chain("cas=0.5")),
    "blur_in": ("Starts blurred and sharpens over the first 0.8 s", _blur_in),
    # layout: render() builds the split frame from the source before the other effects run
    "dual_view": ("Split view: whole wide frame on top, close-up on the bottom", _chain("null")),
    # drawn by the cut-out stage in build(), which runs before the other effects
    **{n: (d, _chain("null")) for n, d in _CUT_DOC.items()},
    "word_pop": ("Key words pop up as big colored stickers (scale overshoot, slight tilt, 0.8 s) in the upper middle",
                 lambda c, a, b: f"[{a}]ass=wp.ass:fontsdir=fonts[{b}]"),
}

TRANSITIONS = {
    "fade": "Cross-fade", "fadeblack": "Dip to black", "fadewhite": "Dip to white", "wipeleft": "Wipe to the left",
    "slideup": "Slide up", "circleopen": "Circle opens", "radial": "Radial sweep", "pixelize": "Pixelate",
    "zoomin": "Zoom into the next shot", "dissolve": "Grainy dissolve", "hblur": "Horizontal blur", "smoothleft": "Smooth slide left",
    "whip": "Fast whip pan with horizontal motion blur (0.3 s)",
    "zoom_through": "Punch into the end of the shot, come out of the next one zooming out, no flash (0.35 s)",
    "glitch_cut": "RGB shift, noise and offset slices over a sliced cut (0.25 s)",
    "white_flash": "Cross-fade through a bright white flash (0.4 s)",
    "leak": "Warm film light-leak flash between shots (0.5 s)",
    "smash": "Reaction cut: near-hard cut into a springy zoom with a white pop (0.1 s)",
    "blur_push": "Soft push: outgoing shot pushes in and blurs, next one settles from a blurred zoom (0.35 s)",
}
TRANSITION_SECONDS = 0.4
TRANSITION_LEN = {"whip": 0.3, "zoom_through": 0.35, "glitch_cut": 0.25, "white_flash": 0.4, "leak": 0.5, "smash": 0.1, "blur_push": 0.35}  # xfade drops part A below ~1.5 frames


def seconds(tr: str) -> float:
    return TRANSITION_LEN.get(tr, TRANSITION_SECONDS)


def xfade(tr: str, a: str, b: str, out: str, off: float, T: float, W: int, H: int, fps: float) -> str:
    """Filter that joins stream [a] and [b] into [out]; the overlap starts at `off` on a's timeline."""
    if tr == "whip":
        return (f"[{a}][{b}]xfade=transition=slideleft:duration={T}:offset={off:.3f},"
                f"gblur=sigma=14:sigmaV=0.01:enable='between(t,{off:.3f},{off + T:.3f})',"
                f"gblur=sigma=40:sigmaV=0.01:enable='between(t,{off + T * 0.25:.3f},{off + T * 0.75:.3f})'[{out}]")
    if tr == "zoom_through":
        def zoom(z: str) -> str:
            return f"scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2':eval=frame:flags=bicubic,crop={W}:{H},setsar=1"
        t = f"(n/{fps})"
        return (f"[{a}]{zoom(f'1+0.6*pow(min(max(({t}-{off:.3f})/{T},0),1),2)')},"
                f"gblur=sigma=22:sigmaV=22:enable='gte(t,{off + T * 0.4:.3f})'[{out}a];"
                f"[{b}]{zoom(f'1+0.6*pow(1-min({t}/{T},1),2)')},gblur=sigma=22:sigmaV=22:enable='lte(t,{T * 0.6:.3f})'[{out}b];"
                f"[{out}a][{out}b]xfade=transition=fade:duration={T}:offset={off:.3f}[{out}]")
    if tr in ("white_flash", "leak"):
        col, peak = ("white", 0.9) if tr == "white_flash" else ("0xFFC98A", 0.75)
        return (f"[{a}][{b}]xfade=transition=fade:duration={T}:offset={off:.3f}[{out}x];"
                f"color=c={col}:s={W}x{H}:r={fps}:d={T},format=yuva420p,fade=t=in:st=0:d={T / 2}:alpha=1,fade=t=out:st={T / 2}:d={T / 2}:alpha=1,"
                f"colorchannelmixer=aa={peak},setpts=PTS+{off:.3f}/TB[{out}w];"
                f"[{out}x][{out}w]overlay=eof_action=pass:enable='between(t,{off:.3f},{off + T:.3f})',setsar=1[{out}]")
    if tr == "smash":
        zb = _zoom(C(W, H, fps, 0, []), b, f"{out}b", "max(1,1+0.22*lt(T,0.6)*(1-(1-exp(-11*T)*cos(2*PI*3*T))))")
        return (f"{zb};[{a}][{out}b]xfade=transition=fade:duration={T}:offset={off:.3f}[{out}x];"
                f"color=c=white:s={W}x{H}:r={fps}:d={2 / fps:.4f},format=yuva420p,colorchannelmixer=aa=0.55,setpts=PTS+{off:.3f}/TB[{out}w];"
                f"[{out}x][{out}w]overlay=eof_action=pass:enable='between(t,{off:.3f},{off + 2 / fps:.4f})',setsar=1[{out}]")
    if tr == "blur_push":
        def zoom(z: str) -> str:
            return f"scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2':eval=frame:flags=bicubic,crop={W}:{H},setsar=1"
        t = f"(n/{fps})"
        return (f"[{a}]{zoom(f'1+0.05*pow(clip(({t}-{off:.3f})/{T},0,1),2)')},"
                f"gblur=sigma=10:sigmaV=10:enable='gte(t,{off + T / 2:.3f})'[{out}a];"
                f"[{b}]{zoom(f'pow(1.07,1-(1-pow(2,-10*min({t}/{T},1))))')},gblur=sigma=10:sigmaV=10:enable='lte(t,{T / 2:.3f})'[{out}b];"
                f"[{out}a][{out}b]xfade=transition=fade:duration={T}:offset={off:.3f}[{out}]")
    if tr == "glitch_cut":
        return (f"[{a}][{b}]xfade=transition=hlslice:duration={T}:offset={off:.3f}[{out}g];"
                + _glitch(C(W, H, fps, 0, [off]), f"{out}g", out))
    return f"[{a}][{b}]xfade=transition={tr}:duration={T}:offset={off:.3f}[{out}]"


def check(names: list[str], transition: str | None = None) -> None:
    bad = [n for n in names if n not in EFFECTS]
    if bad:
        raise ValueError(f"Unknown effect {bad}; valid effects: {', '.join(EFFECTS)}")
    if transition and transition not in TRANSITIONS:
        raise ValueError(f"Unknown transition {transition!r}; valid transitions: {', '.join(TRANSITIONS)}")


def hits(cap_words: list, emphasis: list[str], dur: float) -> list[float]:
    """Output times of emphasis words/phrases; one every ~4 s when there are none. Hits under 1.2 s apart merge."""
    norm = lambda s: re.sub(r"[^\w']", "", s.lower())  # noqa: E731
    words = [norm(w) for w, _, _ in cap_words]
    found = []
    for phrase in emphasis:
        toks = [norm(t) for t in phrase.split() if norm(t)]
        for i in range(len(words) - len(toks) + 1 if toks else 0):
            if words[i:i + len(toks)] == toks:
                found.append(cap_words[i][1])
    out = []
    for t in sorted(found):
        if 0.3 <= t <= dur - 0.3 and (not out or t - out[-1] >= 1.2):
            out.append(t)
    return out or [t for t in (2.0 + 4 * k for k in range(100)) if t < dur - 0.5]


def build(names: list[str], OW: int, OH: int, fps: float, dur: float, hit_times: list[float], src: str = "base",
          **extra) -> str:
    """Filter fragment from [src] to [fx], applying the effects in the order given. The cut-out effects
    (CUTOUT) are composed first, in one stage, and need the matte stream (extra: matte=label, bg=input index);
    extra also takes accent, title, pops (see C)."""
    check(names)
    c = C(OW, OH, fps, dur, hit_times, **extra)
    parts, a = [], src
    cut = [n for n in names if n in CUTOUT]
    if cut:
        parts.append(_compose(c, cut, a, "cx"))
        a = "cx"
    for k, n in enumerate(names):
        if n in CUTOUT:
            continue
        b = f"x{k}"
        parts.append(EFFECTS[n][1](c, a, b))
        a = b
    parts.append(f"[{a}]format=yuv420p,setsar=1[fx]")
    return ";".join(parts)

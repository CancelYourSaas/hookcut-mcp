"""Animated caption presets, written as ASS subtitles and burned in by libass.

Each word gets its own Dialogue event showing the whole word group, with the spoken word highlighted.
Sizes are for a 1080-wide frame and scale with the output.
"""

import re

STYLES = {
    "bold": dict(font="Montserrat Black", size=92, upper=True, fill="FFFFFF", active="FFE500", outline=8, shadow=0,
                 words=3, chars=16, mode="color", pop=True,
                 desc="Heavy white caps, yellow active word, thick black outline. The classic business-podcast look."),
    "pop": dict(font="Bangers", size=118, upper=True, fill="FFFFFF", active="FFD700", outline=9, shadow=5,
                words=2, chars=12, mode="scale", pop=True,
                desc="Comic caps, 1-2 words at a time, the active word grows and turns yellow. Loud, entertainment."),
    "karaoke": dict(font="Poppins ExtraBold", size=80, upper=False, fill="FFFFFF", active="C6FF00", outline=5,
                    shadow=2, words=6, chars=26, mode="color", pop=False,
                    desc="Two-line sentence case, a lime highlight moves word by word."),
    "pill": dict(font="Montserrat ExtraBold", size=80, upper=True, fill="FFFFFF", active="7C3AED", outline=6, shadow=0,
                 words=3, chars=16, mode="box", pop=True,
                 desc="Caps with the active word on a colored pill (uses the brand accent)."),
    "neon": dict(font="Bebas Neue", size=136, upper=True, fill="FFFFFF", active="FF2D95", outline=5, shadow=0,
                 words=2, chars=12, mode="glow", pop=True,
                 desc="Tall condensed caps with a neon glow in the accent color. Gaming, music, nightlife."),
    "clean": dict(font="Montserrat ExtraBold", size=64, upper=False, fill="FFFFFF", active="FFFFFF", outline=4,
                  shadow=3, words=6, chars=28, mode="none", pop=False,
                  desc="Calm sentence-case subtitles, no highlight. Interviews, B2B, documentary."),
    "soft": dict(font="Poppins ExtraBold", size=62, upper=False, fill="FFFFFF", active="FFD23F", outline=0, shadow=4,
                 words=4, chars=24, mode="color", pop=True,
                 desc="Outline-free captions on a soft shadow with a warm highlight. Educational, lifestyle."),
}
ALIASES = {"hormozi": "bold", "beast": "pop", "mrbeast": "pop", "ali": "soft", "box": "pill", "minimal": "soft"}


def get_style(name: str) -> dict:
    key = ALIASES.get(name.lower(), name.lower())
    if key not in STYLES:
        raise ValueError(f"Unknown caption style {name!r}. Pick one of: {', '.join(STYLES)}")
    return STYLES[key]


def color(hex_: str, alpha: int = 0) -> str:
    h = hex_.lstrip("#").upper()
    if not re.fullmatch(r"[0-9A-F]{6}", h):
        raise ValueError(f"Colors are #RRGGBB hex, got {hex_!r}")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}&"


def _luma(hex_: str) -> float:
    h = hex_.lstrip("#")
    return 0.299 * int(h[0:2], 16) + 0.587 * int(h[2:4], 16) + 0.114 * int(h[4:6], 16)


def ts(t: float) -> str:
    cs = max(int(round(t * 100)), 0)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _text(s: str) -> str:
    return s.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\r", " ").replace("\n", " ")


def group(words: list, n: int, chars: int) -> list[list]:
    """words: [(text, start, end)] -> groups that read well on screen."""
    out, cur = [], []
    for w in words:
        if cur and (len(cur) >= n or len(" ".join(x[0] for x in cur + [w])) > chars or w[1] - cur[-1][2] > 0.6):
            out.append(cur)
            cur = []
        cur.append(w)
        if w[0][-1:] in ".?!,;:":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def build(words: list, style: dict, W: int, H: int, y, dur: float, accent: str | None = None,
          font: str | None = None, emphasis=(), emphasis_color: str = "2EFF4D", title: str | None = None,
          title_fg: str = "111111", title_bg: str = "FFFFFF", handle: str | None = None,
          captions: bool = True, title_end: float | None = None) -> str:
    k = min(W, H) / 1080
    st = {**style}
    if accent and (st["mode"] in ("box", "glow") or _luma(accent) >= 110):
        st["active"] = accent.lstrip("#")  # dark brand colors stay on pills/glow/bar, never as text
    if st["mode"] == "none":
        st["active"] = st["fill"]
    fill, act, emph, black = color(st["fill"]), color(st["active"]), color(emphasis_color), color("000000")
    edge = act if st["mode"] == "glow" else black
    emph_set = {re.sub(r"[^\w']", "", e.lower()) for phrase in emphasis for e in phrase.split()}
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{re.sub(r'[,\r\n]', '', font or st['font'])},{st['size'] * k:.0f},{fill},&H000000FF&,{edge},&H96000000&,0,0,0,0,100,100,0,0,1,{st['outline'] * k:.1f},{st['shadow'] * k:.1f},5,{70 * k:.0f},{70 * k:.0f},0,1
Style: Title,Montserrat Black,{68 * k:.0f},{color(title_fg)},&H000000FF&,{color(title_bg)},&H00000000&,0,0,0,0,100,100,0,0,3,{16 * k:.0f},0,8,{100 * k:.0f},{100 * k:.0f},{170 * k:.0f},1
Style: Handle,Montserrat ExtraBold,{36 * k:.0f},&H40FFFFFF&,&H000000FF&,&H80000000&,&H00000000&,0,0,0,0,100,100,0,0,1,{2 * k:.1f},0,2,40,40,{H * 0.17:.0f},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if title:
        ev.append(f"Dialogue: 2,{ts(0)},{ts(dur if title_end is None else min(title_end, dur))},Title,,0,0,0,,{_text(title)}")
    if handle:
        ev.append(f"Dialogue: 1,{ts(0)},{ts(dur)},Handle,,0,0,0,,{_text(handle)}")
    if not captions:
        return head + "\n".join(ev) + "\n"

    def shown(t: str) -> str:
        t = _text(t)
        return re.sub(r"[.,;:]+$", "", t).upper() if st["upper"] else t

    groups = group(words, st["words"], st["chars"])
    y_at = y if callable(y) else (lambda _t: y)
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0][1] if gi + 1 < len(groups) else dur
        g_end = nxt if nxt - g[-1][2] < 0.5 else min(g[-1][2] + 0.25, nxt)
        for i, (_, s, _e) in enumerate(g):
            start = g[0][1] if i == 0 else s
            end = g[i + 1][1] if i + 1 < len(g) else g_end
            if end - start < 0.02:
                continue
            parts = []
            for j, (t, *_) in enumerate(g):
                key = re.sub(r"[^\w']", "", t.lower()) in emph_set or re.search(r"\d|^[$€£¥₹]", t)  # numbers stick
                base = emph if key else fill
                if j != i or st["mode"] == "none":
                    parts.append(f"{{\\1c{base}}}{shown(t)}")
                elif st["mode"] == "scale":
                    parts.append(f"{{\\1c{act}\\fscx122\\fscy122}}{shown(t)}{{\\fscx100\\fscy100}}")
                elif st["mode"] == "box":
                    pad = max(st["outline"] * 2.4, 14) * k
                    ink = color("111111" if _luma(st["active"]) > 150 else "FFFFFF")
                    parts.append(f"{{\\1c{ink}\\3c{act}\\bord{pad:.0f}}}{shown(t)}"
                                 f"{{\\3c{black}\\bord{st['outline'] * k:.1f}}}")
                else:
                    parts.append(f"{{\\1c{act}}}{shown(t)}")
            pos = f"\\pos({W // 2},{int(y_at(g[0][1]) * H)})"
            pop = "\\fscx86\\fscy86\\t(0,110,\\fscx100\\fscy100)" if st["pop"] and i == 0 else ""
            line = " ".join(parts)
            if st["mode"] == "glow":  # soft colored glow on a layer behind crisp text
                ev.append(f"Dialogue: 0,{ts(start)},{ts(end)},Cap,,0,0,0,,{{{pos}{pop}\\blur{9 * k:.0f}\\bord{12 * k:.0f}"
                          f"\\1a&HFF&\\3c{act}}}" + re.sub(r"\\1c&H[0-9A-F]{8}&", "", line))
                ev.append(f"Dialogue: 1,{ts(start)},{ts(end)},Cap,,0,0,0,,{{{pos}{pop}\\bord{2 * k:.1f}\\3c{black}}}" + line)
            else:
                ev.append(f"Dialogue: 0,{ts(start)},{ts(end)},Cap,,0,0,0,,{{{pos}{pop}}}" + line)
    return head + "\n".join(ev) + "\n"

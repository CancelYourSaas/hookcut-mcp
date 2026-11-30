"""Sound design: sound effects on the effects/transitions, a music bed ducked under speech, declicked cuts.

The SFX pack (sfx/*.flac) was rendered once with earshot (MIT; rendered output is free for any use), see
sfx/CREDITS.md. Placement, levels and taste rules follow earshot/take-one/video-director/explainroo/huashu-motion:
a sound lands with its loudest moment on the event, at most one sound per hit, repeats get quieter.
"""

import json
import re
from pathlib import Path

SFX = Path(__file__).with_name("sfx")
PACK = json.loads((SFX / "pack.json").read_text())  # name -> {id, dur, onset, peak} (seconds)
SOUNDS = {
    "whoosh": "Quick air whoosh", "whip": "Bright whip-pan whoosh", "zoom": "Whoosh that swells into the cut",
    "swoosh_in": "Rising swoosh that stops (something arriving)", "big_whoosh": "Heavy whoosh that lands on a thump",
    "glitch": "Digital glitch burst", "hit": "Short punchy hit", "impact": "Designed sub impact", "boom": "Sub drop boom",
    "pop": "Soft round pop", "pop2": "Tight tonal pop", "shutter": "Camera shutter click", "click": "Crisp snap click",
    "riser": "Dark riser that ends on the cue (tension into a reveal)", "downlifter": "Tape downlifter that ends on the cue",
    "ding": "Bright notification ding", "scratch": "Record scratch (the 'wait, what?' moment)",
}
END_ALIGNED = {"riser", "downlifter"}  # build-ups end on the cue; everything else peaks on it
# one sound per hit: the first accent effect in this list picks it
ON_HIT = [("freeze_pop", "impact"), ("glitch", "glitch"), ("flash", "shutter"), ("punch_in", "hit"), ("shake", "hit"),
          ("word_pop", "pop"), ("rgb_split", "click")]
TRANSITION = {"whip": "whip", "zoom_through": "zoom", "zoomin": "zoom", "blur_push": "zoom", "glitch_cut": "glitch",
              "pixelize": "glitch", "smash": "impact", "white_flash": "riser", "fadewhite": "riser", "leak": "whoosh",
              "wipeleft": "whoosh", "slideup": "whoosh", "smoothleft": "whoosh", "circleopen": "whoosh",
              "radial": "whoosh", "hblur": "whoosh"}  # fade, fadeblack, dissolve stay silent: soft cuts get no sound
MUSIC_LUFS, DUCK, DUCK_IN, DUCK_OUT, MERGE = -24.0, 0.602, 0.2, 0.5, 0.8  # bed 10 LU under -14 speech, -8 dB under words


def check(names) -> None:
    bad = [n for n in names if n not in PACK]
    if bad:
        raise ValueError(f"Unknown sound {bad}; valid sounds: {', '.join(PACK)}")


def _norm(s: str) -> str:
    return re.sub(r"[^\w']", "", s.lower())


def cues(fx: list[str], hits: list[float], dur: float, auto: bool, manual=(), words=()) -> tuple[list, list[str]]:
    """[(sound, time, gain)] for one rendered range, and warnings. Manual cues are [sound, seconds or word/phrase]."""
    w, warn = want(fx, hits, dur, auto, manual, words)
    return thin(w), warn


def want(fx: list[str], hits: list[float], dur: float, auto: bool, manual=(), words=()) -> tuple[list, list[str]]:
    """Unthinned [(sound, time, is_manual)] and warnings."""
    want, warn = [], []
    for name, at in manual:
        if isinstance(at, str):
            toks = [_norm(t) for t in at.split() if _norm(t)]
            ws = [_norm(w) for w, _, _ in words]
            i = next((i for i in range(len(ws)) if toks and ws[i:i + len(toks)] == toks), None)
            if i is None:
                warn.append(f"sound {name!r}: {at!r} is not spoken in this clip; skipped")
                continue
            at = words[i][1]
        if 0 <= at <= dur:
            want.append((name, float(at), True))
        else:
            warn.append(f"sound {name!r}: {at}s is outside the clip (0-{dur:.1f}s); skipped")
    if auto:
        hit_sound = next((s for e, s in ON_HIT if e in fx), None)
        if hit_sound:
            want += [(hit_sound, h, False) for h in hits]
        if "zoom_intro" in fx:
            want.append(("whoosh", 0.18, False))
        elif "blur_in" in fx:
            want.append(("swoosh_in", 0.8, False))
        if "text_behind" in fx:
            want.append(("hit", PACK["hit"]["peak"], False))
        if "fade_out" in fx and dur > 3:
            want.append(("downlifter", dur, False))
    return want, warn


def thin(want: list) -> list:
    """One sound per moment (manual cues win), pops alternate, repeats of a sound step down in level."""
    out, seen = [], {}
    for name, t, is_manual in sorted(want, key=lambda c: (not c[2], c[1])):  # manual cues win collisions
        if not is_manual and any(abs(t - u) < 0.12 for _, u, _ in out):
            continue
        k = seen[name] = seen.get(name, -1) + 1
        if name == "pop" and k % 2:  # alternate two pops so repeats don't sound cloned
            name = "pop2"
        out.append((name, t, max(0.55, 0.85 ** k)))  # repeats step down (video-director: 0.40 -> 0.25 over 6 hits)
    return sorted(out, key=lambda c: c[1])


def transition_cue(tr: str | None, t: float) -> list:
    return [(TRANSITION[tr], t, False)] if tr in TRANSITION else []


def duck(spans: list[tuple[float, float]]) -> str:
    """volume expression: 1 in pauses, -8 dB under speech; ramps start 0.2 s before a word, release 0.5 s after.
    Words less than 0.8 s apart merge so the bed doesn't pump between them (explainroo soundtrack.js)."""
    merged = []
    for s, e in sorted(spans):
        if merged and s - merged[-1][1] < MERGE:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    terms = "+".join(f"min(clip((t-{s - DUCK_IN:.3f})/{DUCK_IN},0,1),clip(({e + DUCK_OUT:.3f}-t)/{DUCK_OUT},0,1))"
                     for s, e in merged)
    return f"1-{DUCK}*({terms})" if terms else "1"


def speech(rel: list[tuple[float, float]], loud: str) -> str:
    """[0:a] -> [sp]: keep the ranges, with 5 ms fades at every join so cuts never click."""
    n = len(rel)
    p = [f"[0:a]asplit={n}" + "".join(f"[q{i}]" for i in range(n))]
    for i, (a, b) in enumerate(rel):
        p.append(f"[q{i}]atrim={a:.6f}:{b:.6f},asetpts=PTS-STARTPTS,afade=t=in:d=0.005,"
                 f"afade=t=out:st={max(b - a - 0.005, 0):.6f}:d=0.005[r{i}]")
    p.append("".join(f"[r{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,{loud},aresample=48000[sp]")
    return ";".join(p)


def mix(inputs: list, cue_list: list, dur: float, music: str | None = None, spans=(), src: str = "sp") -> str:
    """[src] + sound effects + music bed -> [a]. Appends the extra -i inputs to `inputs`; returns the filter."""
    p, labels = [], [f"[{src}]"]
    for i, (name, t, g) in enumerate(cue_list):
        idx = inputs.count("-i")
        inputs += ["-i", str(SFX / f"{name}.flac")]
        s = t - (PACK[name]["dur"] if name in END_ALIGNED else PACK[name]["peak"])  # land the peak (or end) on t
        head = f"atrim=start={-s:.3f},asetpts=PTS-STARTPTS," if s < 0 else ""
        p.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,{head}"
                 f"adelay={max(s, 0) * 1000:.0f}:all=1,volume={g:.2f}[x{i}]")
        labels.append(f"[x{i}]")
    if music:
        idx = inputs.count("-i")
        inputs += ["-stream_loop", "-1", "-i", music]
        # ponytail: one-pass (dynamic) loudnorm on the bed; two-pass if a track audibly pumps
        p.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
                 f"loudnorm=I={MUSIC_LUFS}:TP=-6:LRA=11,aresample=48000,volume='{duck(spans)}':eval=frame,"
                 f"afade=t=in:d=0.4,afade=t=out:st={max(dur - 1.5, 0):.3f}:d=1.5:curve=hsin[mu]")
        labels.append("[mu]")
    if len(labels) == 1:
        return f"[{src}]anull[a]"
    p.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0,"
             "alimiter=limit=0.8:level=0:latency=1,aresample=48000[a]")  # -1.9 dBFS sample peak: AAC overshoots ~0.5 dB
    return ";".join(p)

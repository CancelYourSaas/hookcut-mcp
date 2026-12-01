"""Clip rendering: snap to words, drop silences/fillers, reframe, captions, brand, loudness."""

import hashlib
import json
import math
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from . import audio, captions, effects, matte, qa, reframe
from .media import HOME, OUT, is_filler, local_path, sh, slug, win_path, write_atomic

FONTS = Path(__file__).with_name("fonts")
ASPECTS = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
PAD_IN, PAD_OUT, MAX_GAP = 0.08, 0.15, 0.5
CAPTION_Y = {"track": 0.70, "split": 0.50, "fit": 0.74}
ZOOM = {"zoom_intro": 1.35, "punch_in": 1.15, "jump_zoom": 1.1, "slow_zoom": 1.08, "slow_pull": 1.08, "shake": 1.07}


def snap(words: list, start: float, end: float) -> tuple[list, list, tuple]:
    """Words inside the requested range (cuts never split a word), warnings, and (prev_end, next_start)
    so padding never reaches into the neighbouring words."""
    # transcript lines show times rounded to 0.1 s, so a word starting up to 0.1 s early still counts
    idx = [i for i, w in enumerate(words) if (w["e"] > start + 0.05 or w["s"] >= start - 0.1)
           and (w["s"] < end - 0.05 or w["e"] <= end + 0.1)]
    if not idx:
        raise ValueError(f"No speech between {start:.1f}s and {end:.1f}s")
    i0, i1 = idx[0], idx[-1]
    warn = []
    if i0 and words[i0 - 1]["w"][-1:] not in ".?!" and words[i0]["s"] - words[i0 - 1]["e"] < 0.7:
        warn.append(f"starts mid-sentence (previous words: '...{' '.join(w['w'] for w in words[max(i0 - 4, 0):i0])}')")
    if words[i1]["w"][-1:] not in ".?!" and i1 + 1 < len(words) and words[i1 + 1]["s"] - words[i1]["e"] < 0.7:
        warn.append(f"ends mid-sentence (continues: '{' '.join(w['w'] for w in words[i1 + 1:i1 + 5])}...')")
    bounds = (words[i0 - 1]["e"] if i0 else 0.0, words[i1 + 1]["s"] if i1 + 1 < len(words) else 1e9)
    return words[i0:i1 + 1], warn, bounds


def keep_intervals(ws: list, tighten: bool, drop_fillers: bool, bounds: tuple = (0.0, 1e9)) -> list[list]:
    """Source time ranges to keep: one per run of speech, split at long pauses and removed fillers."""
    iv, brk, last_e = [], True, 0.0
    for i, w in enumerate(ws):
        if drop_fillers and is_filler(w):
            brk = True
            continue
        # pad, but never into a neighbouring word (which may be a cut filler)
        a = max(w["s"] - PAD_IN, ws[i - 1]["e"] if i else bounds[0])
        b = min(w["e"] + PAD_OUT, ws[i + 1]["s"] if i + 1 < len(ws) else bounds[1])
        if iv and (a <= iv[-1][1] or (not brk and (not tighten or w["s"] - last_e <= MAX_GAP))):
            iv[-1][1] = max(iv[-1][1], b)
        else:
            iv.append([a, b])
        brk, last_e = False, w["e"]
    if not iv:
        raise ValueError("Nothing left after removing fillers")
    iv[0][0] = max(iv[0][0], 0.0)
    return iv


def timemap(iv: list):
    acc, total = [], 0.0
    for a, b in iv:
        acc.append((a, b, total))
        total += b - a

    def f(t: float) -> float:
        for a, b, off in acc:
            if t <= b:
                return off + max(t - a, 0.0)
        return total
    return f, total


def untimemap(iv: list):
    """Output time -> source time (inverse of timemap)."""
    def g(t: float) -> float:
        off = 0.0
        for a, b in iv:
            if t < off + (b - a):
                return a + t - off
            off += b - a
        return iv[-1][1]
    return g


def prepped(meta: dict, trim_bottom: float | None = None, hide_box=None) -> dict:
    """Source clean-up before anything else sees the frame: drop the bottom edge (trim_bottom) and/or inpaint a
    box (hide_box = [x, y, w, h] fractions) over burned-in subtitles, watermarks or lower thirds."""
    pre, H0 = "", meta["height"]
    h = H0
    if trim_bottom:
        if not 0 < trim_bottom <= 0.45:
            raise ValueError("trim_bottom must be between 0 and 0.45")
        h = int(H0 * (1 - trim_bottom)) // 2 * 2
        pre += f"crop=iw:{h}:0:0,"
    if hide_box:
        W = meta["width"]
        x, y, w, hh = hide_box
        # fractions of the ORIGINAL frame; the trim crop keeps the top, so y maps 1:1 in pixels
        x0, y0 = max(int(x * W), 1), max(int(y * H0), 1)  # delogo needs a 1 px border inside the frame
        x1, y1 = min(int((x + w) * W), W - 2), min(int((y + hh) * H0), h - 2)
        if min(w, hh) <= 0 or x1 - x0 < 3 or y1 - y0 < 3:
            raise ValueError(f"hide_box {list(hide_box)} is outside the (trimmed) frame or too small; "
                             "use [x, y, w, h] fractions of the source frame")
        pre += f"delogo=x={x0}:y={y0}:w={x1 - x0}:h={y1 - y0},"
    return {**meta, "height": h, "pre": pre}


def _fit(meta: dict, rel: list, OW: int, OH: int, fps: float, out: str) -> str:
    """Whole source frame, fitted over a blurred copy of itself, speech ranges only -> [out]."""
    h = 0.5 / fps  # frames sit exactly on the cut grid; compare half a frame off it
    sel = "+".join(f"gte(t,{a - h:.4f})*lt(t,{b - h:.4f})" for a, b in rel)
    q = f"{OW // 4}:{OH // 4}"
    return (f"[0:v]{meta['pre']}fps={fps},select='{sel}',setpts=N/FRAME_RATE/TB,split=2[{out}f0][{out}f1];"
            f"[{out}f0]scale={q}:force_original_aspect_ratio=increase,crop={q},boxblur=10,scale={OW}:{OH},eq=brightness=-0.12[{out}bg];"
            f"[{out}f1]scale={OW}:{OH}:force_original_aspect_ratio=decrease:force_divisible_by=2[{out}fg];"
            f"[{out}bg][{out}fg]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}]")


def _dual(meta: dict, rel: list, OW: int, OH: int, fps: float) -> str:
    """[base] -> [dv]: wide source frame on top, center crop of the reframed video below."""
    top = OH // 4 * 2
    return (_fit(meta, rel, OW, top, fps, "dt") + f";[base]crop={OW}:{OH - top}:0:{OH // 10}[db];[dt][db]vstack,setsar=1[dv]")


def _filters(pl: dict, meta: dict, rel: list, OW: int, OH: int, fps: float) -> str:
    """Video graph: per shot, keep speech ranges, apply that shot's layout, then concat."""
    sw, sh_ = meta["width"], meta["height"]
    if pl["layout"] == "fit":
        return _fit(meta, rel, OW, OH, fps, "base")
    chains = []
    for sh in pl["shots"]:
        keep = [(max(a, sh["a"]), min(b, sh["b"])) for a, b in rel]
        h = 0.5 / fps
        sel = "+".join(f"gte(t,{a - h:.4f})*lt(t,{b - h:.4f})" for a, b in keep if b - a > 0.5 / fps)
        if not sel:
            continue
        k = len(chains)
        if sh["kind"] == "fit":
            q = f"{OW // 4}:{OH // 4}"
            chains.append(
                f"[s{k}]select='{sel}',split=2[f{k}a][f{k}b];"
                f"[f{k}a]scale={q}:force_original_aspect_ratio=increase,crop={q},boxblur=10,scale={OW}:{OH},"
                f"eq=brightness=-0.12[bg{k}];"
                f"[f{k}b]scale={OW}:{OH}:force_original_aspect_ratio=decrease:force_divisible_by=2[fg{k}];"
                f"[bg{k}][fg{k}]overlay=(W-w)/2:(H-h)/2,setpts=N/FRAME_RATE/TB,setsar=1[o{k}]")
        elif sh["kind"] == "track":
            cw = int(sh_ * OW / OH) // 2 * 2
            body = (f"crop=w={cw}:h={sh_}:x='{reframe.lerp_expr(pl['path'], sw)}':y=0,"
                    f"scale={OW}:{OH}:flags=lanczos")
            chains.append(f"[s{k}]select='{sel}',{body},setpts=N/FRAME_RATE/TB,setsar=1[o{k}]")
        else:
            crops = []
            for j, (x, y, w, h) in enumerate(sh["panels"]):
                cw, ch = int(w * sw) // 2 * 2, int(h * sh_) // 2 * 2
                crops.append(f"[p{k}{j}]crop={cw}:{ch}:{int(x * sw)}:{int(y * sh_)},scale={OW}:{OH // 2}:flags=lanczos,setsar=1[q{k}{j}]")
            chains.append(f"[s{k}]select='{sel}',split=2[p{k}0][p{k}1];{';'.join(crops)};"
                          f"[q{k}0][q{k}1]vstack,setpts=N/FRAME_RATE/TB[o{k}]")
    n = len(chains)
    outs = "".join(f"[o{k}]" for k in range(n))
    return (f"[0:v]{meta['pre']}fps={fps},split={n}" + "".join(f"[s{k}]" for k in range(n)) + ";" + ";".join(chains) +
            f";{outs}concat=n={n}:v=1:a=0,setsar=1[base]")


def _loudnorm(path: str, s0: float, e0: float, sel: str) -> str:
    """Two-pass loudnorm to -14 LUFS (one pass undershoots on short clips)."""
    base = "loudnorm=I=-14:TP=-1.5:LRA=11"
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", f"{s0:.3f}", "-t", f"{e0 - s0 + 0.05:.3f}",
                        "-i", path, "-vn", "-af", f"aselect='{sel}',asetpts=N/SR/TB,{base}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    try:
        m = json.loads(p.stderr[p.stderr.rindex("{"):p.stderr.rindex("}") + 1])
        if not all(math.isfinite(float(m[k])) for k in ("input_i", "input_tp", "input_lra", "input_thresh")):
            return base  # silent clip: -inf measurements would make pass 2 fail
        return (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
                f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    except (ValueError, KeyError):
        return base


def _decor(fc: str, last: str, inputs: list, brand: dict, style: dict, OW: int, OH: int, fps: float, dur: float):
    """Logo badge and progress bar on top of the captioned video."""
    if brand.get("logo"):
        idx = inputs.count("-i")
        inputs += ["-i", brand["logo"]]
        fc += (f";[{idx}:v]scale={int(OW * 0.1)}:-1,format=rgba,colorchannelmixer=aa=0.92[lg];"  # badge above the title
               f"[{last}][lg]overlay=W-w-{int(OW * 0.04)}:{int(min(OW, OH) * 0.022)}[v1]")
        last = "v1"
    if brand.get("progress_bar", True):
        bar = brand.get("accent") or style["active"]
        fc += (f";color=c=0x{bar.lstrip('#')}:s={OW}x{max(OH // 160, 8)}:r={fps}[pb];"
               f"[{last}][pb]overlay=x='-w+w*t/{dur:.3f}':y=0:shortest=1[v2]")
        last = "v2"
    return fc, last


def _encode(inputs: list, fc: str, last: str, audio: bool, ass: str, brand: dict, out: Path, fps: float,
            dur: float, crf: int, cwd: Path | None = None, extra_ass: dict | None = None) -> None:
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        tmp = Path(tmp)
        (tmp / "c.ass").write_text(ass)
        for name, text in (extra_ass or {}).items():
            (tmp / name).write_text(text)
        (tmp / "fonts").mkdir()
        for ttf in list(FONTS.glob("*.tt[fc]")) + ([Path(brand["font_file"])] if brand.get("font_file") else []):
            link = tmp / "fonts" / ttf.name
            link.unlink(missing_ok=True)  # a brand font may shadow a bundled file of the same name
            link.symlink_to(ttf.resolve())
        out.parent.mkdir(parents=True, exist_ok=True)
        inputs = [str((cwd / x).resolve()) if cwd and x.endswith(".mp4") else x for x in inputs]
        fca = ["-filter_complex", fc]
        if len(fc) > 60_000:  # argv entries cap at 128 KB: many hits x stacked accents can get there
            (tmp / "fc.txt").write_text(fc)
            fca = ["-filter_complex_script", str(tmp / "fc.txt")]
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", *inputs, *fca, "-map", f"[{last}]",
            *(["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if audio else []),
            "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-maxrate", "16M", "-bufsize", "32M",  # grain/noise effects otherwise hit 100+ Mbps
             "-pix_fmt", "yuv420p", "-profile:v", "high",
            "-r", str(fps), "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)], cwd=tmp)


def _result(out: Path, dur: float, **extra) -> dict:
    thumb = out.with_suffix(".jpg")
    sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{min(dur * 0.35, 8):.2f}", "-i", str(out),
        "-frames:v", "1", "-q:v", "3", str(thumb)])
    return {"file": str(out), "windows_path": win_path(out), "thumbnail": str(thumb), "duration": round(dur, 1), **extra}


CUT_LOCK, CUT_LOCKS = threading.Lock(), {}  # ponytail: per-process locks; a file lock if several servers share the cache
TIMES: dict = {}  # seconds spent in the last cut-out render: base pass, matting


def _cutout(key: dict, fc: str, inputs: list, OW: int, OH: int, fps: float, dur: float) -> tuple[Path, Path]:
    """Pass 1 for the cut-out effects: the reframed clip with no captions/effects/decor, plus its speaker matte.
    Both are cached by `key` (video, range, aspect, layout, cuts) so re-renders only redo the compose pass."""
    d = HOME / "cache"
    d.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()[:16]
    base, mt = d / f"cut-{h}.mp4", d / f"cut-{h}-matte.mp4"
    with CUT_LOCK:
        lock = CUT_LOCKS.setdefault(h, threading.Lock())
    with lock:  # variant packs render the same range in parallel: build the shared base/matte once
        return _cutout_build(base, mt, h, fc, inputs, OW, OH, fps, dur)


def _cutout_build(base: Path, mt: Path, h: str, fc: str, inputs: list, OW: int, OH: int, fps: float, dur: float):
    if not base.exists():
        t0, part = time.time(), base.with_name(f"cut-{h}.part.mp4")
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", *inputs, "-filter_complex", fc + ";[base]format=yuv420p[o]", "-map", "[o]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(fps), "-t", f"{dur:.3f}", str(part)])
        part.rename(base)
        TIMES["base"] = time.time() - t0
    if not mt.exists():
        t0, part = time.time(), mt.with_name(f"cut-{h}-matte.part.mp4")
        matte.make(base, part, OW, OH, fps)
        part.rename(mt)
        TIMES["matte"] = time.time() - t0
    return base, mt


def _title(clip: dict) -> str | None:
    return clip.get("title") if clip.get("show_title", True) else None


def render(meta: dict, words: list, clip: dict, out: Path, style: dict, brand: dict, aspect: str = "9:16",
           tighten: bool = True, drop_fillers: bool = True, show_captions: bool = True,
           decor: bool = True, crf: int = 20) -> dict:
    """One continuous range. decor=False renders a bare part (captions only, no loudnorm) for render_multi."""
    OW, OH = ASPECTS[aspect]
    fps = round(min(max(meta["fps"], 15), 60), 3)
    if "dual_view" in (clip.get("effects") or []) and any(e in effects.CUTOUT for e in clip["effects"]):
        raise ValueError("dual_view cannot be combined with the speaker cut-out effects "
                         f"({', '.join(effects.CUTOUT)}); drop one of them")
    if words:
        ws, warn, bounds = snap(words, clip["start"], clip["end"])
        iv = keep_intervals(ws, tighten, drop_fillers, bounds)
    else:  # no speech: plain cut
        a, b = max(clip["start"], 0.0), min(clip["end"], meta["duration"])
        if b - a < 0.5:
            raise ValueError(f"Range {clip['start']}-{clip['end']} is outside the video ({meta['duration']:.0f}s)")
        ws, warn, iv = [], ["no transcript: plain cut, no captions"], [[a, b]]
    iv[-1][1] = min(iv[-1][1], meta["duration"])
    s0, e0 = iv[0][0], min(iv[-1][1], meta["duration"])
    # cut on the output frame grid so audio (sample-exact) and video (whole frames) stay in sync across cuts
    rel = [(round((a - s0) * fps) / fps, round((b - s0) * fps) / fps) for a, b in iv]
    rel = [(a, b) for a, b in rel if b > a]
    f, dur = timemap(rel)
    inverse = untimemap(rel)
    if dur < 5 or dur > 180:
        warn.append(f"output is {dur:.0f}s (shorts work best at 15-60s)")
    jumps = tuple(sum(b - a for a, b in rel[:i]) for i in range(1, len(rel)))  # output times of tightening cuts

    meta = prepped(meta, clip.get("trim_bottom"), clip.get("hide_box"))
    samples, _ = reframe.sample_faces(meta["path"], s0, e0 - s0, meta["width"], meta["height"], pre=meta["pre"])
    cuts = reframe.scene_cuts(meta["path"], s0, e0 - s0)
    pl = reframe.plan(samples, cuts, e0 - s0, meta["width"], meta["height"], OW, OH,
                      "track" if "dual_view" in (clip.get("effects") or []) else clip.get("layout", "auto"), clip.get("focus_x"))

    fx = clip.get("effects") or []
    effects.check(fx)
    z = max([ZOOM.get(e, 1) for e in fx] + [1])
    if z > 1 and OH / meta["height"] * z > 2.2:  # take-one plate audit: past ~1.1x of an upscaled crop a face goes soft
        warn.append(f"zoom effects upscale this {meta['height']}p source {OH / meta['height'] * z:.1f}x: faces will look soft "
                    "(use a 4K source, or a lighter zoom such as pulse)")

    def caption_y(t_out: float) -> float:  # captions sit on the seam in split shots, lower otherwise
        if "dual_view" in fx:
            return 0.5
        sh = reframe.shot_at(pl, inverse(t_out))
        return CAPTION_Y[sh["kind"] if sh else "fit"]

    cap_words = [(w["w"], f(w["s"] - s0), f(w["e"] - s0)) for w in ws if not (drop_fillers and is_filler(w))]
    ass = captions.build(cap_words, style, OW, OH, caption_y, dur, accent=brand.get("accent"),
                         font=brand.get("font"), emphasis=clip.get("emphasis") or [],
                         emphasis_color=brand.get("emphasis_color", "2EFF4D"),
                         title=_title(clip) if decor and "text_behind" not in fx else None, title_end=clip.get("title_seconds"),
                         title_fg=brand.get("title_fg", "111111"), title_bg=brand.get("title_bg", "FFFFFF"),
                         handle=brand.get("handle") if decor else None, captions=show_captions and bool(cap_words))

    sel = "+".join(f"gte(t,{a:.3f})*lt(t,{b:.3f})" for a, b in rel)
    fc = _filters(pl, meta, rel, OW, OH, fps)
    inputs = ["-ss", f"{s0:.3f}", "-t", f"{e0 - s0 + 0.05:.3f}", "-i", meta["path"]]
    cut, extra_ass, kw, hit = [e for e in fx if e in effects.CUTOUT], {}, {}, []
    if cut:  # pass 1 (cached): reframed clip + speaker matte; this pass then composes them as inputs 1 and 2
        key = {"id": meta["id"], "range": [round(s0, 3), round(e0, 3)], "aspect": aspect, "fps": fps, "rel": rel,
               **{k: clip.get(k) for k in ("layout", "focus_x", "trim_bottom", "hide_box")}}
        base, mt = _cutout(key, fc, inputs, OW, OH, fps, dur)
        inputs += ["-i", str(base), "-i", str(mt)]
        fc = "[1:v]setsar=1[base];[2:v]format=gray[mt]"
        kw = {"matte": "mt"}
        if "bg_swap" in cut and clip.get("background"):
            bgp = local_path(clip["background"])
            if not bgp.is_file():
                raise ValueError(f"background image not found: {bgp}")
            inputs += ["-loop", "1", "-framerate", str(fps), "-i", str(bgp)]
            kw["bg"] = 3
        if "text_behind" in cut:
            kw["title"] = _title(clip) or (clip.get("emphasis") or [clip.get("title")])[0]
            if not kw["title"]:
                raise ValueError("text_behind needs a title or an emphasis phrase")
    if fx:  # effects sit between the reframed video and the captions, so text stays crisp on top
        src = "base"
        if "dual_view" in fx:
            fc += ";" + _dual(meta, rel, OW, OH, fps)
            src = "dv"
        hit = effects.hits(cap_words, clip.get("emphasis") or [], dur)
        kw.update(accent=brand.get("accent"), pops=tuple(effects.pops(cap_words, clip.get("emphasis") or [], hit)), cuts=jumps)
        extra_ass = effects.ass_files(fx, effects.C(OW, OH, fps, dur, hit, **kw))
        fc += ";" + effects.build(fx, OW, OH, fps, dur, hit, src, **kw)
        fc += ";[fx]ass=c.ass:fontsdir=fonts[v0]"
    else:
        fc += ";[base]ass=c.ass:fontsdir=fonts[v0]"
    last = "v0"
    if decor:
        fc, last = _decor(fc, last, inputs, brand, style, OW, OH, fps, dur)
    has_audio, extra = meta["audio"], {}
    if decor:
        sounds, w = audio.cues(fx, hit, dur, clip.get("sfx", False), clip.get("sounds") or [], cap_words)
        warn += w
    else:  # a part of render_multi: the final pass places these (and the manual cues) on the joined timeline
        sounds, _ = audio.want(fx, hit, dur, clip.get("sfx", False))
        extra = {"_cues": sounds, "_words": cap_words, "_hits": hit}
    if has_audio:
        fc += ";" + audio.speech(rel, _loudnorm(meta["path"], s0, e0, sel) if decor else "anull")
        fc += ";" + (audio.mix(inputs, sounds, dur, _music(clip), [(s, e) for _, s, e in cap_words]) if decor else "[sp]anull[a]")
    elif decor and (sounds or clip.get("music")):
        warn.append("the source has no audio track: sound effects and music skipped")
    _encode(inputs, fc, last, has_audio, ass, brand, out, fps, dur, crf, extra_ass=extra_ass)
    if decor:
        warn += qa.check(out, hit)
    return _result(out, dur, source_range=[round(s0, 2), round(e0, 2)], cuts_removed=len(iv) - 1,
                   layout=pl["layout"], layout_reason=pl.get("why"), warnings=warn,
                   **({"_words": cap_words} if decor and (clip.get("motion") or clip.get("hf_captions")) else {}), **extra)


def _music(clip: dict) -> str | None:
    if not clip.get("music"):
        return None
    p = local_path(clip["music"])
    if not p.is_file():
        raise ValueError(f"music file not found: {p}")
    return str(p)


def _dur(path: Path) -> float:
    return float(sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(path)]).strip())


def _xfade(tmp: Path, n: int, tr: str, fps: float, audio: bool) -> None:
    """Join p0..p{n-1}.mp4 into joined.mp4 with xfade/acrossfade; each join overlaps the parts by TRANSITION_SECONDS."""
    d, T = [_dur(tmp / f"p{i}.mp4") for i in range(n)], effects.seconds(tr)
    W, H = map(int, sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(tmp / "p0.mp4")]).strip().split(","))
    if min(d) < 2 * T + 0.2:
        raise ValueError(f"transitions need every segment to be at least {2 * T + 0.2:.1f}s long after cuts")
    v, a, last_v, last_a, acc = [], [], "0:v", "0:a", d[0]
    for i in range(1, n):
        v.append(effects.xfade(tr, last_v, f"{i}:v", f"v{i}", acc - T, T, W, H, fps))
        a.append(f"[{last_a}][{i}:a]acrossfade=d={T}[a{i}]")
        last_v, last_a, acc = f"v{i}", f"a{i}", acc + d[i] - T
    inputs = [x for i in range(n) for x in ("-i", f"p{i}.mp4")]
    sh(["ffmpeg", "-nostdin", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(v + (a if audio else [])),
        "-map", f"[{last_v}]", *(["-map", f"[{last_a}]", "-c:a", "aac", "-b:a", "192k"] if audio else []),
        "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(fps), "joined.mp4"], cwd=tmp)


def prepend(opener: Path, clip_mp4: Path, out: Path, tr: str, sfx: bool = False) -> float:
    """Join an opener shot (e.g. an AI shot) in front of a rendered clip with transition tr; returns the new length.
    The opener is first matched to the clip's size, fps and audio format so xfade/acrossfade accept both."""
    effects.check([], tr)
    W, H, rate = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                     "-of", "csv=p=0", str(clip_mp4)]).strip().split(",")
    a, b = rate.split("/")
    fps = round(float(a) / float(b), 3)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        tmp = Path(tmp)
        has_audio = bool(sh(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                             "-of", "csv=p=0", str(clip_mp4)]).strip())
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(opener), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-filter_complex", f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1,"
            "format=yuv420p[v]", "-map", "[v]", *(["-map", "1:a", "-shortest"] if has_audio else []), "-c:v", "libx264",
            "-preset", "fast", "-crf", "14", *(["-c:a", "aac", "-ar", "48000", "-ac", "2"] if has_audio else ["-an"]),
            "-t", f"{_dur(opener):.3f}", str(tmp / "p0.mp4")])
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(clip_mp4), "-c:v", "copy",
            *(["-c:a", "aac", "-ar", "48000", "-ac", "2"] if has_audio else ["-an"]), str(tmp / "p1.mp4")])
        _xfade(tmp, 2, tr, fps, has_audio)
        inputs, fc = ["-i", str(tmp / "joined.mp4")], ""
        if sfx and has_audio:  # a heavy whoosh lands on the join
            fc = audio.mix(inputs, [("big_whoosh", _dur(tmp / "p0.mp4") - effects.seconds(tr) / 2, 1.0)],
                           _dur(tmp / "joined.mp4"), src="0:a")
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", *inputs,
            *(["-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"] if fc
              else ["-c", "copy"]), "-movflags", "+faststart", str(out)])
    dur = _dur(out)
    sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{min(_dur(opener) + 1.5, dur - 0.1):.2f}", "-i", str(out),
        "-frames:v", "1", "-q:v", "3", str(out.with_suffix(".jpg"))])
    return round(dur, 1)


INTRO_FX = {"fade_in", "zoom_intro", "blur_in", "text_behind"}


def render_multi(meta: dict, words: list, clip: dict, out: Path, style: dict, brand: dict, aspect: str = "9:16",
                 tighten: bool = True, drop_fillers: bool = True, show_captions: bool = True) -> dict:
    """Several source ranges joined into one short (cold open, supercut). Each part is reframed and captioned
    on its own, then title, brand and loudness go on in one final pass over the joined video."""
    OW, OH = ASPECTS[aspect]
    fps = round(min(max(meta["fps"], 15), 60), 3)
    warn, layouts, ranges, parts = [], [], [], []
    tr = clip.get("transition")
    effects.check([], tr)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        tmp = Path(tmp)
        segs, fx = clip["segments"], clip.get("effects") or []
        for i, (a, b) in enumerate(segs):
            part_fx = [e for e in fx if not (e in INTRO_FX and i > 0 or e == "fade_out" and i < len(segs) - 1)]
            if i % 2:  # alternate push-in / pull-back per segment so cuts read as new angles
                part_fx = [{"slow_zoom": "slow_pull", "slow_pull": "slow_zoom"}.get(e, e) for e in part_fx]
            try:
                r = render(meta, words, {**clip, "start": a, "end": b, "effects": part_fx}, tmp / f"p{i}.mp4", style, brand, aspect,
                           tighten, drop_fillers, show_captions, decor=False, crf=14)
            except ValueError as e:
                raise ValueError(f"segment {i + 1} ({a}-{b}): {e}") from e
            warn += [f"segment {i + 1}: {w}" for w in r["warnings"] if "shorts work best" not in w]
            layouts.append(r["layout"])
            ranges.append(r["source_range"])
            parts.append(r)
        if tr:
            _xfade(tmp, len(ranges), tr, fps, meta["audio"])
        else:
            (tmp / "list.txt").write_text("".join(f"file 'p{i}.mp4'\n" for i in range(len(ranges))))
            sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "list.txt",
                "-c", "copy", "joined.mp4"], cwd=tmp)
        dur = _dur(tmp / "joined.mp4")  # real joined length (transitions overlap the parts)
        if dur < 5 or dur > 180:
            warn.append(f"output is {dur:.0f}s (shorts work best at 15-60s)")
        ass = captions.build([], style, OW, OH, 0.7, dur, title=None if "text_behind" in fx else _title(clip), title_end=clip.get("title_seconds"),
                             title_fg=brand.get("title_fg", "111111"), title_bg=brand.get("title_bg", "FFFFFF"),
                             handle=brand.get("handle"), captions=False)
        inputs = ["-i", "joined.mp4"]
        fc, last = _decor("[0:v]ass=c.ass:fontsdir=fonts[v0]", "v0", inputs, brand, style, OW, OH, fps, dur)
        sounds, jw, hits, t0, T = [], [], [], 0.0, effects.seconds(tr) if tr else 0.0
        for i, r in enumerate(parts):  # move each part's cues, words and hits onto the joined timeline
            if i:
                t0 -= T
                sounds += audio.transition_cue(tr, t0 + T / 2) if clip.get("sfx") else []
            sounds += [(n, t + t0, m) for n, t, m in r["_cues"]]
            jw += [(w, s + t0, e + t0) for w, s, e in r["_words"]]
            hits += [h + t0 for h in r["_hits"]]
            t0 += _dur(tmp / f"p{i}.mp4")
        manual, w = audio.want([], [], dur, False, clip.get("sounds") or [], jw)
        warn += w
        if meta["audio"]:
            fc += (f";[0:a]{_loudnorm(str(tmp / 'joined.mp4'), 0, dur, '1')},aresample=48000[sp];"
                   + audio.mix(inputs, audio.thin(sounds + manual), dur, _music(clip), [(s, e) for _, s, e in jw]))
        elif clip.get("sfx") or clip.get("sounds") or clip.get("music"):
            warn.append("the source has no audio track: sound effects and music skipped")
        _encode(inputs, fc, last, meta["audio"], ass, brand, out, fps, dur, 20, cwd=tmp)
    warn += qa.check(out, hits)
    return _result(out, dur, source_ranges=ranges, layout="+".join(layouts), warnings=warn,
                   **({"_words": jw} if clip.get("motion") or clip.get("hf_captions") else {}))


def frame(path: str, t: float, w: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                          "-vf", f"scale={w}:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                         capture_output=True, check=True).stdout
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def sheet(results: list, per: int = 3, w: int = 200) -> bytes:
    """Contact sheet of rendered clips: one column per clip, `per` frames down."""
    cols = []
    for r in results:
        fr = [frame(r["file"], r["duration"] * (i + 0.5) / per, w) for i in range(per)]
        col = np.vstack(fr)
        label = f'{r["file"].rsplit("/", 1)[-1][:2]} {r.get("variant") or r.get("style") or ""}'[:16]
        cv2.putText(col, label, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
        cv2.putText(col, label, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 255, 60), 2)
        cols.append(col)
    h = max(c.shape[0] for c in cols)
    cols = [np.pad(c, ((0, h - c.shape[0]), (0, 4), (0, 0))) for c in cols]
    return cv2.imencode(".jpg", np.hstack(cols), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()


LOCK = threading.Lock()  # ponytail: one process-wide lock for index allocation + manifest writes


def out_dir(meta: dict) -> Path:
    return OUT / f"{slug(meta['title'], 50)}-{meta['id'][:6]}"


def write_manifest(d: Path, entries: list) -> Path:
    m = d / "clips.json"
    with LOCK:
        try:
            old = json.loads(m.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            old = []
        write_atomic(m, json.dumps(old + entries, indent=1))
    return m


def reserve(d: Path, names: list[tuple[str, str | None]]) -> list[Path]:
    """Allocate NN-title.mp4 names after the highest existing index (safe across concurrent calls)."""
    with LOCK:
        d.mkdir(parents=True, exist_ok=True)
        nums = [int(p.name.split("-", 1)[0]) for p in d.glob("*-*.*") if p.name.split("-", 1)[0].isdigit()]
        first = max(nums, default=0) + 1
        outs = [d / f"{first + i:02d}-{slug(t, 40)}{'-' + slug(v, 16) if v else ''}.mp4" for i, (t, v) in enumerate(names)]
        for o in outs:
            o.with_suffix(".jpg").touch()  # placeholder claims the index until the render lands
        return outs


def copy_logo(path: str, name: str) -> str:
    dst = HOME / "brands" / f"{slug(name)}{Path(path).suffix.lower()}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dst)
    return str(dst)

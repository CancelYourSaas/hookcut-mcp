"""Post-render QA: one ffmpeg decode pass -> thumbnail, photosensitivity, frozen-picture and loudness warnings."""

import json
import re
import subprocess
from pathlib import Path

import numpy as np

W = 128  # analysis width: plenty for frame means, and 180 s at 60 fps stays near 300 MB


def _decode(path: str, want_audio: bool) -> tuple[np.ndarray, float, str]:
    """Return (frames[n,h,w] uint8 gray, fps, ffmpeg stderr). Video and ebur128 audio share one ffmpeg run."""
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,avg_frame_rate", "-of", "json", path],
        capture_output=True, text=True, timeout=60)
    s = json.loads(p.stdout)["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    n, _, d = s["avg_frame_rate"].partition("/")
    fps = float(n) / float(d or 1) if float(d or 1) else 0.0
    fps = fps if fps > 0 else 30.0
    oh = max(2, 2 * round(h * W / w / 2))
    fc = f"[0:v]scale={W}:{oh}:flags=area,format=gray[v]"
    cmd = ["ffmpeg", "-v", "info", "-nostdin", "-i", path, "-filter_complex"]
    if want_audio:
        cmd += [fc + ";[0:a]ebur128=peak=true:framelog=quiet[a]", "-map", "[v]", "-f", "rawvideo", "pipe:1",
                "-map", "[a]", "-f", "null", "-"]
    else:
        cmd += [fc, "-map", "[v]", "-f", "rawvideo", "pipe:1"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace").strip()[-300:])
    f = np.frombuffer(p.stdout, np.uint8)
    f = f[: len(f) // (W * oh) * W * oh].reshape(-1, oh, W)
    return f, fps, p.stderr.decode(errors="replace")


def _has_audio(path: str) -> bool:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index",
                        "-of", "csv=p=0", path], capture_output=True, text=True, timeout=60)
    return bool(p.stdout.strip())


def _flashes(lum: np.ndarray, fps: float) -> list[float]:
    """Times (s) of WCAG general flashes: a pair of opposing mean-luminance changes >= 0.10, darker state < 0.80."""
    trans = []  # (frame, sign, level before, level after)
    i, n = 0, len(lum)
    while i < n - 1:
        for k in (1, 2, 3):  # up to 3 frames, to catch 2-frame ramps
            if i + k < n and abs(lum[i + k] - lum[i]) >= 0.10:
                trans.append((i + k, 1 if lum[i + k] > lum[i] else -1, lum[i], lum[i + k]))
                i += k
                break
        else:
            i += 1
    out, j = [], 0
    while j < len(trans) - 1:
        a, b = trans[j], trans[j + 1]
        if a[1] != b[1]:
            if min(a[2], a[3], b[3]) < 0.80:
                out.append(b[0] / fps)
            j += 2
        else:
            j += 1
    return out


def check(path: str | Path, declared: list[float] = (), lufs: float = -14.0) -> list[str]:
    """Measure a finished render; return human-readable warnings (empty list = clean)."""
    try:
        path = str(path)
        audio = _has_audio(path)
        frames, fps, err = _decode(path, audio)
        if not len(frames):
            return ["qa skipped: no video frames"]
        out: list[str] = []
        f0 = frames[0].astype(np.float32)
        m0, s0 = float(f0.mean()), float(f0.std())
        if m0 < 8:
            out.append(f"first frame is black (mean {m0:.0f}/255): the thumbnail and muted autoplay cover will be empty; "
                       "start without fade_in/blur_in or pick another start")
        elif s0 < 6:
            out.append(f"first frame is flat (contrast {s0:.1f}): weak thumbnail; start without fade_in/blur_in "
                       "or pick another start")

        fl = _flashes(frames.mean((1, 2)) / 255, fps)
        best, at = 0, 0.0
        for k, t in enumerate(fl):
            c = sum(1 for u in fl[k:] if u < t + 1.0)
            if c > best:
                best, at = c, t
        if best > 3:
            note = " (intended accents included)" if any(abs(d - at) <= 1.15 for d in declared) else ""
            out.append(f"possible photosensitivity risk: {best} flashes within 1 s at t≈{at:.1f} s{note}")

        d = np.concatenate([np.abs(np.diff(frames[i:i + 301].astype(np.int16), axis=0)).mean((1, 2))  # chunked: long clips
                            for i in range(0, len(frames) - 1, 300)]) if len(frames) > 1 else np.array([])
        d = d[: int((len(frames) / fps - 0.3) * fps)]  # ignore the last 0.3 s: end holds are normal
        run = 0
        for i in range(len(d) + 1):
            if i < len(d) and d[i] < 0.25:
                run += 1
                continue
            if run / fps >= 1.0:
                out.append(f"picture does not move for {run / fps:.1f} s at t≈{(i - run) / fps:.1f} s (a frozen frame, or a static shot: check it)")
            run = 0

        # ponytail: take the last summary values; if ebur128 output is unparseable we just skip the audio checks
        sm = err.rsplit("Summary:", 1)[-1] if "Summary:" in err else ""
        mi = re.search(r"^\s*I:\s+(-?[\d.]+)\s+LUFS", sm, re.M)
        mp = re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", sm)
        if mi and abs(float(mi.group(1)) - lufs) > 1.5:  # two-pass loudnorm lands up to ~1 LU low on short clips
            out.append(f"loudness {float(mi.group(1)):.1f} LUFS (target {lufs:g})")
        if mp and float(mp.group(1)) > -1.0:
            out.append(f"true peak {float(mp.group(1)):.1f} dBTP (clipping risk after upload; keep <= -1)")
        return out
    except Exception as e:  # renders must never fail because QA failed
        return [f"qa skipped: {e}"]

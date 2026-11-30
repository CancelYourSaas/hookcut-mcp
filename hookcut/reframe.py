"""Face sampling and a steady 'virtual camera' for 16:9 -> vertical reframing.

All positions are fractions of the source frame (0-1). Times are seconds from the clip's seek point.
"""

import re
import statistics
import subprocess
from pathlib import Path

import cv2
import numpy as np

cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_SILENT)  # DNN backend spam; real failures raise

MODEL = Path(__file__).with_name("face_detection_yunet_2023mar.onnx")
SAMPLE_W = 768
SAMPLE_FPS = 6.0


def sample_faces(path, start: float, dur: float, src_w: int, src_h: int, keep: int = 0, pre: str = ""):
    """Detect faces at SAMPLE_FPS. Returns ([(t, [(cx, cy, w, h), ...largest first])], kept_frames)."""
    W, H = SAMPLE_W, round(src_h * SAMPLE_W / src_w / 2) * 2
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
                          "-i", str(path), "-vf", f"{pre}fps={SAMPLE_FPS},scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    det = cv2.FaceDetectorYN.create(str(MODEL), "", (W, H), 0.7)
    want = {round(i * dur * SAMPLE_FPS / keep) for i in range(keep)} if keep else set()
    out, frames, i, size, prev = [], [], 0, W * H * 3, None
    while len(buf := p.stdout.read(size)) == size:
        f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.int16)
        _, faces = det.detect(f)
        fs = []
        for x, y, w, h in ([] if faces is None else faces[:, :4].tolist()):
            fs.append(((x + w / 2) / W, (y + h / 2) / H, w / W, h / H, _talk(gray, prev, x, y, w, h)))
        prev = gray
        fs = sorted((f_ for f_ in fs if f_[2] > 0.025), key=lambda f_: -f_[2] * f_[3])
        out.append((i / SAMPLE_FPS, fs))
        if i in want:
            frames.append((i / SAMPLE_FPS, f.copy()))
        i += 1
    p.wait()
    return out, frames


def _talk(gray, prev, x, y, w, h) -> float:
    """Speaking signal: motion around the mouth minus motion around the eyes (cancels head moves and cuts)."""
    if prev is None:
        return 0.0
    x0, x1 = max(int(x + w * 0.2), 0), max(int(x + w * 0.8), 1)

    def m(a, b):
        y0, y1 = max(int(y + h * a), 0), max(int(y + h * b), 1)
        d = np.abs(gray[y0:y1, x0:x1] - prev[y0:y1, x0:x1])
        return float(d.mean()) if d.size else 0.0
    return max(m(0.62, 1.0) - m(0.2, 0.45), 0.0)


def speaker_targets(samples: list, cw: float, window: float = 2.0) -> list:
    """Per sample, the x to frame. When two faces are too far apart to share one crop, pick the side
    whose mouth moved more often within +-window seconds (ponytail: mouth-motion heuristic, swap in a real
    active-speaker model if this misfires on your footage)."""
    sides = []
    for t, fs in samples:
        if len(fs) > 1 and abs(fs[1][0] - fs[0][0]) >= cw * 0.6 and fs[1][2] > fs[0][2] * 0.5:
            sides.append((t, *sorted(fs[:2])))
        elif len(fs) > 1 and fs[1][2] > fs[0][2] * 0.6:
            sides.append((t, (fs[0][0] + fs[1][0]) / 2))  # both fit in frame: center on the pair
        else:
            sides.append((t, fs[0][0] if fs else None))
    out = []
    for t, *v in sides:
        if len(v) == 1:
            out.append((t, v[0]))
            continue
        near = [s for s in sides if len(s) == 3 and abs(s[0] - t) <= window]
        left = sum(s[1][4] > s[2][4] for s in near)  # majority vote: robust to one noisy frame
        right = sum(s[2][4] > s[1][4] for s in near)
        out.append((t, (v[0] if left >= right else v[1])[0]))
    return out


def _clamp(v, lo, hi):
    return min(max(v, lo), hi)


def camera(targets: list, cw: float, dead: float = 0.2, hold: int = 2, pan: float = 0.45,
           min_shot: float = 1.5) -> list:
    """Steady virtual camera. targets: [(t, center_x | None)]. Returns piecewise-linear [(t, left_x)].

    Holds still while the subject stays inside a dead zone, pans when it leaves for `hold` samples,
    and hard-cuts when the jump is big (a camera switch in the source)."""
    known = [x for _, x in targets if x is not None]
    left = lambda x: _clamp(x - cw / 2, 0.0, 1.0 - cw)  # noqa: E731
    if not known:
        return [(0.0, left(0.5))]
    last, filled = known[0], []
    for t, x in targets:
        last = last if x is None else x
        filled.append((t, last))
    cam = left(statistics.median(x for _, x in filled[:6]))
    pts, streak = [(0.0, cam)], 0
    for i, (t, x) in enumerate(filled):
        if abs(left(x) - cam) <= dead * cw:
            streak = 0
            continue
        streak += 1
        if streak < hold or (len(pts) > 1 and t - pts[-1][0] < min_shot and abs(left(x) - cam) <= cw * 0.5):
            continue  # too soon after the last move (big jumps = source cuts still go through)
        want = left(statistics.median(x_ for _, x_ in filled[i - hold + 1:i + 1]))
        t0 = max(filled[i - hold + 1][0] - 0.5 / SAMPLE_FPS, pts[-1][0] + 0.01)
        if abs(want - cam) > cw * 0.5:
            pts += [(t0, cam), (t0 + 0.001, want)]  # cut
        else:
            pts += [(t0, cam), (t0 + pan, want)]  # pan
        cam, streak = want, 0
    return pts


def lerp_expr(pts: list, scale: float) -> str:
    """ffmpeg expression in t for a piecewise-linear path (constant outside the points)."""
    e = f"{pts[-1][1] * scale:.1f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
        a, b = v0 * scale, v1 * scale
        seg = f"{a:.1f}" if abs(a - b) < 0.5 else f"{a:.1f}+({b - a:.1f})*(t-{t0:.3f})/{max(t1 - t0, 1e-3):.3f}"
        e = f"if(lt(t,{t1:.3f}),{seg},{e})"
    return e


def scene_cuts(path, start: float, dur: float) -> list[float]:
    """Hard cuts in the source (seconds from start). Dissolves are not detected."""
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(path),
                        "-an", "-vf", "scale=192:-2,scdet=threshold=8", "-f", "null", "-"], capture_output=True, text=True)
    return [float(x) for x in re.findall(r"lavfi\.scd\.time: ([\d.]+)", p.stderr)]


def _panels(pairs: list, ar_src: float, out_w: int, out_h: int) -> list:
    pa = out_w / (out_h / 2)  # panel aspect
    panels = []
    for k in (0, 1):
        cx = statistics.median(p[k][0] for p in pairs)
        cy = statistics.median(p[k][1] for p in pairs)
        fh = statistics.median(p[k][3] for p in pairs)
        ph = _clamp(fh * 3.2, 0.4, 1.0)
        pw = min(ph * pa / ar_src, 1.0)
        ph = pw * ar_src / pa
        head = 0.62 if k == 0 else 0.42  # top panel: face lower, leaving room for the hook title
        panels.append((_clamp(cx - pw / 2, 0, 1 - pw), _clamp(cy - ph * head, 0, 1 - ph), pw, ph))
    return panels


def plan(samples: list, cuts: list, dur: float, src_w: int, src_h: int, out_w: int, out_h: int,
         layout: str = "auto", focus_x: float | None = None) -> dict:
    """Pick a layout per shot. Returns {layout, cw, path, shots: [{a, b, kind, panels}], why}.

    track: crop follows the speaker (one global camera path, reset at every cut)
    split: two people far apart -> both stacked; fit: whole frame on a blurred background."""
    ar_src, ar_out = src_w / src_h, out_w / out_h
    if ar_out >= ar_src - 1e-3:
        return {"layout": "fit", "shots": [], "why": "source is already as narrow as the output"}
    cw = ar_out / ar_src  # crop width as a fraction of source width, full height
    n = max(len(samples), 1)
    with_face = sum(1 for _, fs in samples if fs) / n
    why = f"faces in {with_face:.0%} of samples, {len(cuts)} cuts"
    if not samples or layout == "fit" or (layout == "auto" and focus_x is None and with_face < 0.3):
        return {"layout": "fit", "shots": [], "why": why}
    bounds = [0.0] + [c for c in cuts if 0.3 < c < dur - 0.3] + [dur + 1]
    shots, path = [], []
    for a, b in zip(bounds, bounds[1:]):
        ss = [x for x in samples if a <= x[0] < b] or [min(samples, key=lambda x: abs(x[0] - a))]
        pairs = [sorted(fs[:2]) for _, fs in ss if len(fs) >= 2 and abs(fs[0][0] - fs[1][0]) > cw * 0.8
                 and fs[1][2] * fs[1][3] > fs[0][2] * fs[0][3] * 0.35]
        kind = layout if layout in ("track", "split") else "split" if len(pairs) / len(ss) > 0.6 and focus_x is None else "track"
        if kind == "split" and not pairs:
            kind = "track"
        sizes = [fs[0][2] for _, fs in ss if fs]
        if layout == "auto" and focus_x is None and kind == "track" and (not sizes or statistics.median(sizes) < 0.05):
            kind = "fit"  # only tiny faces (audiogram cover photo, far stage shot): show the whole frame
        shot = {"a": a, "b": b, "kind": kind}
        if kind == "split":
            shot["panels"] = _panels(pairs, ar_src, out_w, out_h)
        if shots and shots[-1]["kind"] == kind and kind != "split":
            shots[-1]["b"] = b
        else:
            shots.append(shot)
        targets = [(t, focus_x) for t, _ in ss] if focus_x is not None else speaker_targets(ss, cw)
        seg = [(max(t + a, a), x) for t, x in camera([(t - a, x) for t, x in targets], cw)]
        if path:  # hold the previous framing right up to the cut (drop a pan that would cross it)
            hold = eval_path(path, a - 0.001)
            path = [q for q in path if q[0] < a - 0.001] + [(a - 0.001, hold)]
        path += seg
    kinds = {s["kind"] for s in shots}
    return {"layout": "+".join(sorted(kinds)), "cw": cw, "path": path, "shots": shots, "why": why}


def shot_at(pl: dict, t: float) -> dict | None:
    return next((s for s in pl.get("shots", []) if s["a"] <= t < s["b"]), None)


def draw_plan(frames: list, pl: dict, samples: list) -> bytes:
    """Contact sheet of source frames with the planned crop drawn in green, faces in yellow."""
    tiles = []
    for t, f in frames:
        f = f.copy()
        H, W = f.shape[:2]
        fs = min(samples, key=lambda s: abs(s[0] - t))[1] if samples else []
        for cx, cy, w, h, *_ in fs:
            cv2.rectangle(f, (int((cx - w / 2) * W), int((cy - h / 2) * H)),
                          (int((cx + w / 2) * W), int((cy + h / 2) * H)), (0, 220, 255), 2)
        sh_ = shot_at(pl, t)
        rects = []
        if sh_ and sh_["kind"] == "track":
            rects = [(eval_path(pl["path"], t), 0, pl["cw"], 1)]
        elif sh_ and sh_["kind"] == "split":
            rects = sh_["panels"]
        for x, y, w, h in rects:
            cv2.rectangle(f, (int(x * W), int(y * H)), (int((x + w) * W) - 1, int((y + h) * H) - 1), (60, 255, 60), 3)
        cv2.putText(f, f"{t:.1f}s {sh_['kind'] if sh_ else 'fit'}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        tiles.append(f)
    while len(tiles) % 3:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]
    return cv2.imencode(".jpg", np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def eval_path(pts: list, t: float) -> float:
    return float(np.interp(t, [p[0] for p in pts], [p[1] for p in pts]))

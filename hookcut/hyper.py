"""HyperFrames motion-graphics layer: headline, keyword captions, big numbers and a stamp rendered over a finished
hookcut clip by the motion-fx skill (~/claude-editing-skills/skills/motion-fx). Times are seconds of the output clip."""

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from .media import HOME, sh

MOTION_FX = Path.home() / "claude-editing-skills" / "skills" / "motion-fx"
MOTION_PY = Path.home() / "claude-editing-skills" / "kit" / ".venv" / "bin" / "python"
HF_VERSION = "0.8.34"
KINDS = ("headline", "captions", "numbers", "stamps")


class MotionFailed(RuntimeError):
    """motion-fx ran but produced no video; the plain clip was put back"""
HEAD_Y, NUM_Y, STAMP_Y = 250, 240, 340   # headline top, number top, stamp centre (the single top zone)
NUM_SECONDS, HEAD_SECONDS, L2_DELAY = 2.5, 3.5, 0.45


def _bare(w: str) -> str:
    keep = "".join(c for c in w.lower() if c.isalnum() or c in "'-,").strip("-")
    return keep.replace(",", "") if not keep.replace(",", "").isdigit() else keep


def _toks(s: str) -> list[str]:
    return [t for t in (_bare(w) for w in s.split()) if t]


def merge_words(words: list) -> list:
    """Whisper writes "11 ,000" and "$1 .2" as separate tokens; glue them so a number is one spoken word."""
    out = []
    for w, s, e in words:
        if out and re.match(r"^[.,]\d", w) and re.search(r"\d$", out[-1][0]):
            out[-1] = (out[-1][0] + w, out[-1][1], e)
        else:
            out.append((w, s, e))
    return out


def _find(words: list, phrase: str):
    """(first index, last index) of the first place `phrase` is spoken, or None."""
    want = _toks(phrase)
    bw = [_bare(w) for w, _, _ in words]
    for i in range(len(bw) - len(want) + 1):
        if want and bw[i:i + len(want)] == want:
            return i, i + len(want) - 1
    return None


def _split_title(title: str, emphasis: list[str]) -> tuple[str, str]:
    ws = title.replace("*", "").split()
    if len(ws) < 2:
        return " ".join(ws), ""
    emph = {t for p in emphasis for t in _toks(p)}
    hit_last, hit_prev = _bare(ws[-1]) in emph, _bare(ws[-2]) in emph
    k = 2 if (hit_prev and not hit_last) else 1 if hit_last else (2 if len(ws) >= 4 else 1)
    return " ".join(ws[:-k]), " ".join(ws[-k:])


def motion_spec(clip: dict, words_out: list, dur: float) -> dict:
    """Build the motion-fx spec (without video/out/transcript) from a clip dict. Returns
    {"spec": {...}, "warnings": [...]}. Only numbers actually spoken are shown; no two top-zone effects overlap."""
    kinds, warns = set(clip.get("motion") or []), []
    if "all" in kinds:
        kinds = set(KINDS)
    emphasis = [e for e in (clip.get("emphasis") or []) if e.strip()]
    words = merge_words(words_out)
    fx = []
    # one top zone (over the head, y~240-470): headline, numbers and stamp take turns, never overlap
    head = None
    if "headline" in kinds and clip.get("title"):
        l1, l2 = _split_title(clip["title"], emphasis)
        head_end = min(float(clip.get("title_seconds") or HEAD_SECONDS), dur)
        size = max(64, min(100, int(2300 / max(len(l1), len(l2), 1))))
        head = {"type": "headline", "l1": l1, "l2": l2, "tone": clip.get("motion_tone", "blue"), "at": 0,
                "l2_at": L2_DELAY if l2 else None, "until": round(head_end, 2), "y": HEAD_Y, "size": size}
        fx.append(head)
    if "captions" in kinds:
        fx.append({"type": "keyword_captions", "keys": emphasis, "y": 1400})
    if clip.get("hf_captions"):  # motion-fx `size` is a scale (1 = the component's own size), so leave it out
        fx.append({"type": "block_captions", "name": clip["hf_captions"], "y": 1400})
    spoken = [(p, _find(words, p)) for p in emphasis]
    tops = []  # (t0, effect) for numbers and the stamp
    if "numbers" in kinds:
        for p, hit in spoken:
            if not hit or not any(ch.isdigit() for ch in p):
                continue
            ws_ = words[hit[0]:hit[1] + 1]
            num = next((w for w, _, _ in ws_ if any(ch.isdigit() for ch in w)), None)
            if not num:
                continue
            label = " ".join(w for w, _, _ in ws_ if w != num).strip(" .,").upper()
            t0 = ws_[0][1]
            tops.append((t0, {"type": "big_number", "value": num.strip(".,"), "label": label, "at": round(t0, 2),
                              "until": round(min(t0 + NUM_SECONDS, dur), 2), "y": NUM_Y, "size": 150}))
    if "stamps" in kinds and emphasis:
        hit = spoken[-1][1]
        if hit:
            ws_ = words[hit[0]:hit[1] + 1][-3:]
            text = " ".join(w for w, _, _ in ws_).strip(" .,").upper()
            while len(text) > 17 and len(ws_) > 1:
                ws_ = ws_[1:]
                text = " ".join(w for w, _, _ in ws_).strip(" .,").upper()
            tops.append((ws_[0][1], {"type": "stamp", "text": text, "at": round(ws_[0][1], 2), "x": 540, "y": STAMP_Y}))
        else:
            warns.append(f"motion: stamp skipped ({spoken[-1][0]!r} is not in the spoken words)")
    tops.sort(key=lambda x: x[0])
    kept = []
    for t0, e in tops:
        if head and t0 < head["until"]:  # the headline gives way if it has had 1.5 s, else the effect is skipped
            if t0 >= 1.5:
                head["until"] = round(t0, 2)
            else:
                warns.append(f"motion: {e['type']} at {t0:.1f}s skipped (headline still on screen)")
                continue
        prev = kept[-1][1] if kept else None
        if prev and (prev["type"] == "stamp" or t0 < prev["until"]):  # stamp stays to the end
            if t0 - kept[-1][0] >= 0.8 and prev["type"] == "big_number":
                prev["until"] = round(t0, 2)
            else:
                warns.append(f"motion: {e['type']} at {t0:.1f}s skipped (top zone busy)")
                continue
        kept.append((t0, e))
    fx += [e for _, e in kept]
    for p, hit in spoken:
        if not hit:
            warns.append(f"motion: emphasis {p!r} is not in the spoken words of this clip")
    return {"spec": {"start": 0, "end": round(dur, 3), "captions": False,
                     "effects": fx}, "warnings": warns}


def _paths() -> tuple[Path, Path]:
    mfx = Path(os.environ.get("HOOKCUT_MOTION_FX") or MOTION_FX)
    py = Path(os.environ.get("HOOKCUT_MOTION_PY") or MOTION_PY)
    if not (mfx / "build.py").is_file():
        raise RuntimeError(f"motion-fx not found at {mfx}/build.py; set HOOKCUT_MOTION_FX to the skill folder")
    if not py.is_file():
        raise RuntimeError(f"motion-fx python not found at {py}; set HOOKCUT_MOTION_PY (kit/.venv/bin/python)")
    return mfx, py


def apply(out_mp4: Path, clip: dict, words_out: list, dur: float, aspect: str) -> list[str]:
    """Render the motion layer over out_mp4 in place. Returns warnings. Raises (with the plain clip put back) when
    motion-fx is missing or fails, so the caller can re-render with hookcut's own title and captions."""
    kinds = set(clip.get("motion") or [])
    hf = clip.get("hf_captions")
    if not kinds and not hf:
        return []
    if aspect != "9:16":
        return [f"motion graphics skipped: only 9:16 is supported (this clip is {aspect})"]
    mfx, py = _paths()
    built = motion_spec(clip, words_out, dur)
    spec, warns = built["spec"], built["warnings"]
    if not spec["effects"]:
        return warns + ["motion: nothing to draw"]
    work = out_mp4.parent / f".hf-{out_mp4.stem}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        src = work / "in.mp4"
        out_mp4.replace(src)
        words = merge_words(words_out)
        (work / "in.transcript.json").write_text(json.dumps(
            {"words": [{"word": w, "start": round(s, 3), "end": round(e, 3)} for w, s, e in words], "duration": round(dur, 3)}))
        spec.update(video="in.mp4", out="out.mp4")
        (work / "spec.json").write_text(json.dumps(spec, indent=1))
        t = time.time()
        try:
            r = subprocess.run([str(py), str(mfx / "build.py"), str(work / "spec.json")], capture_output=True,
                               text=True, timeout=600, cwd=work)
            ok = r.returncode == 0 and (work / "out.mp4").is_file()
            err = (r.stderr or r.stdout)[-600:]
        except subprocess.TimeoutExpired:
            ok, err = False, "timed out after 10 minutes"
        if not ok:
            src.replace(out_mp4)  # keep the plain clip
            raise MotionFailed(err.strip())
        (work / "out.mp4").replace(out_mp4)
        sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{min(dur * 0.35, 8):.2f}", "-i", str(out_mp4),
            "-frames:v", "1", "-q:v", "3", str(out_mp4.with_suffix(".jpg"))])
        return warns + [f"motion graphics added in {time.time() - t:.0f}s"]
    except BaseException:  # never lose the render
        if not out_mp4.exists() and (work / "in.mp4").exists():
            (work / "in.mp4").replace(out_mp4)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


CATALOG = HOME / "hf-catalog.json"


def catalog(query: str = "", tag: str | None = None, limit: int = 40) -> list[dict]:
    """HyperFrames registry items (blocks and components), cached 7 days."""
    data = None
    if CATALOG.is_file() and time.time() - CATALOG.stat().st_mtime < 7 * 86400:
        data = json.loads(CATALOG.read_text())
    if data is None:
        r = subprocess.run(["npx", "--yes", f"hyperframes@{HF_VERSION}", "catalog", "--json"], capture_output=True,
                           text=True, timeout=300, env={**os.environ, "ONNXRUNTIME_NODE_INSTALL_CUDA": "skip"})
        if r.returncode:
            raise RuntimeError(f"hyperframes catalog failed: {(r.stderr or r.stdout)[-300:]}")
        data = json.loads(r.stdout)
        CATALOG.parent.mkdir(parents=True, exist_ok=True)
        CATALOG.write_text(json.dumps(data))
    q = query.lower().split()
    rows = []
    for it in data:
        hay = " ".join([it.get("name", ""), it.get("title", ""), it.get("description", ""), *it.get("tags", [])]).lower()
        if (tag and tag not in it.get("tags", [])) or not all(w in hay for w in q):
            continue
        d = it.get("dimensions") or {}
        rows.append({"name": it["name"], "type": it.get("type"), "tags": it.get("tags", []),
                     "dims": f"{d.get('width')}x{d.get('height')}", "description": it.get("description", "")})
    return rows[:limit]

"""Measure a reference video's style: frame sheets, cuts, pace, colours, loudness, words.

    python3 analyze.py <video file or URL> [more ...] --out <folder>

Writes per video, in <out>/<name>/:
  hook.jpg    the first 6 s at 3 fps (what the viewer sees before deciding to stay)
  sheet.jpg   the whole video, 36 frames
  still_*.png full-size frames at 0.5 s, 25%, 50%, 75% and 3 s before the end
  stats.json  duration, size, fps, hard cuts, how often the picture changes, colours, loudness
  words.md    the narration with word times (via explainroo cut, when it is installed)
Needs ffmpeg/ffprobe and numpy. URLs are fetched with yt-dlp, for analysis only.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

W, H = 72, 128  # analysis size: enough for change and colour stats, cheap to decode


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **{"text": True, **kw})


def fetch(src: str, d: Path) -> Path:
    if Path(src).exists():
        return Path(src)
    d.mkdir(parents=True, exist_ok=True)
    r = sh(["yt-dlp", "--no-update", "-q", "--no-warnings", "-f", "bv*[height<=1280][ext=mp4]+ba[ext=m4a]/b[height<=1280]",
            "--merge-output-format", "mp4", "-o", str(d / "%(id)s.%(ext)s"), "--print", "after_move:filepath", src])
    if r.returncode:
        raise SystemExit(f"download failed for {src}: {r.stderr.strip()[-300:]}")
    return Path(r.stdout.strip().splitlines()[-1])


def probe(p: Path) -> dict:
    d = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                       "-of", "json", str(p)]).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a, b = v["r_frame_rate"].split("/")
    return {"duration": round(float(d["format"]["duration"]), 2), "width": v["width"], "height": v["height"],
            "fps": round(int(a) / int(b), 3), "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def frames(p: Path, fps: float) -> np.ndarray:
    raw = sh(["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
             text=False).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def hexs(rgb) -> str:
    return "#%02x%02x%02x" % tuple(min(int(x), 255) for x in rgb)


def palette(f: np.ndarray) -> dict:
    px = f.reshape(-1, 3).astype(int) // 12 * 12 + 6
    v, c = np.unique(px, axis=0, return_counts=True)
    o = np.argsort(-c)
    sat = [i for i in o if v[i].max() - v[i].min() > 80 and c[i] > len(px) * 0.002]
    return {"common": [[hexs(v[i]), round(float(100 * c[i] / len(px)), 1)] for i in o[:5]],
            "accents": [[hexs(v[i]), round(float(100 * c[i] / len(px)), 2)] for i in sat[:6]]}


def loudness(p: Path) -> dict:
    err = sh(["ffmpeg", "-nostdin", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    if "Summary" not in err:
        return {}
    t = err[err.rindex("Summary"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", t).group(1))
    return {"lufs": g("I"), "lra": g("LRA"), "true_peak": g("Peak")}


def cuts(p: Path) -> list[float]:
    err = sh(["ffmpeg", "-i", str(p), "-vf", "scale=160:-2,select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"]).stderr
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", err)]


def analyse(src: str, out: Path) -> dict:
    p = fetch(src, out / "_downloads")
    d = out / p.stem
    d.mkdir(parents=True, exist_ok=True)
    m = probe(p)
    dur = m["duration"]
    ff = lambda *a: sh(["ffmpeg", "-v", "error", "-y", *a])
    ff("-t", "6", "-i", str(p), "-vf", "fps=3,scale=180:-2,tile=6x3:padding=3", "-frames:v", "1", str(d / "hook.jpg"))
    ff("-i", str(p), "-vf", f"fps={36 / dur:.4f},scale=150:-2,tile=12x3:padding=3", "-frames:v", "1", str(d / "sheet.jpg"))
    for name, t in {"0s5": 0.5, "25": dur * .25, "50": dur * .5, "75": dur * .75, "end": max(dur - 3, 0)}.items():
        ff("-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", str(d / f"still_{name}.png"))

    f = frames(p, 4).astype(np.int16)  # 4 fps: "the picture changed" between samples 0.25 s apart
    diff = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2, 3)) if len(f) > 1 else np.zeros(1)
    moving = diff > 2.0  # mean abs change per pixel (0-255) that a viewer notices
    still = longest = 0
    for mv in moving:
        still = 0 if mv else still + 1
        longest = max(longest, still)
    c = cuts(p)
    g = f.astype(np.float32) / 255
    sat = (g.max(-1) - g.min(-1)).mean()
    stats = {**m, "source": src, "file": str(p),
             "hard_cuts": len(c), "cut_times": c[:60], "avg_shot_s": round(dur / (len(c) + 1), 2),
             "changing_share": round(float(moving.mean()), 2),  # share of 0.25 s steps where the picture visibly moves
             "longest_still_s": round(longest / 4, 2),
             "brightness": round(float(g.mean()), 2), "saturation": round(float(sat), 2),
             "palette": palette(f[:: max(len(f) // 40, 1)].astype(np.uint8)),
             "loudness": loudness(p) if m["audio"] else {}}

    if m["audio"] and shutil.which("npx"):  # word times with explainroo's Whisper (local, free)
        cp = d / p.name
        if not cp.exists():
            shutil.copy(p, cp)
        sh(["npx", "--yes", "explainroo", "cut", str(cp)], timeout=900)
        md = cp.with_suffix(".cut.md")
        if md.exists():
            md.replace(d / "words.md")
            md = d / "words.md"
            text = md.read_text()
            n = len(re.findall(r"@\d", text)) or len(re.sub(r"[`#>*_\[\]@\d.:|-]", " ", text).split())
            stats["words_per_s"] = round(n / dur, 2)
        cp.unlink(missing_ok=True)
    (d / "stats.json").write_text(json.dumps(stats, indent=1))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for s in a.src:
        st = analyse(s, Path(a.out))
        print(json.dumps({k: v for k, v in st.items() if k not in ("cut_times", "palette")}), flush=True)
        print("  palette:", st["palette"], flush=True)


if __name__ == "__main__":
    sys.exit(main())

"""Fetching, probing and cached word-level transcription."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

HOME = Path(os.environ.get("HOOKCUT_HOME", "~/.hookcut")).expanduser()
OUT = Path(os.environ.get("HOOKCUT_OUTPUT_DIR", "~/hookcut")).expanduser()
FILLERS = {"um", "uh", "uhm", "umm", "erm", "hmm", "mhm"}  # no "er"/"ah": real words in other languages


def sh(cmd: list[str], **kw) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode:
        raise RuntimeError(f"{Path(cmd[0]).name} failed: {p.stderr.strip()[-1500:]}")
    return p.stdout


def is_url(s: str) -> bool:
    return bool(re.match(r"https?://", s.strip()))


def local_path(p: str) -> Path:
    """Accepts Linux paths and Windows paths (C:\\...) when running under WSL."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)", p.strip())
    if m:
        p = f"/mnt/{m[1].lower()}/{m[2].replace(chr(92), '/')}"
    return Path(p).expanduser().resolve()


def win_path(p: Path) -> str | None:
    m = re.match(r"^/mnt/([a-z])/(.*)", str(p))
    return f"{m[1].upper()}:\\{m[2].replace('/', chr(92))}" if m else None


def slug(s: str, n: int = 50) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n].strip("-") or "clip"


def source_id(source: str, model: str = "small", language: str | None = None) -> str:
    if is_url(source):
        key = source.strip()
    else:
        p = local_path(source)
        st = p.stat()
        key = f"{p}:{st.st_size}:{st.st_mtime_ns}"
    return hashlib.sha1(f"{key}|{model}|{language}".encode()).hexdigest()[:10]


def fetch(source: str, dest: Path) -> Path:
    if not is_url(source):
        p = local_path(source)
        if not p.is_file():
            raise FileNotFoundError(f"No such file: {p}")
        return p
    if not shutil.which("yt-dlp"):
        raise RuntimeError("yt-dlp is not installed; download the video and pass a file path instead")
    out = sh(["yt-dlp", "--no-playlist", "--no-warnings", "-q",
              "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b",
              "--merge-output-format", "mp4", "-o", str(dest / "%(title).80B.%(ext)s"),
              "--print", "after_move:filepath", source.strip()])
    return Path(out.strip().splitlines()[-1])


def probe(p: Path) -> dict:
    d = json.loads(sh(["ffprobe", "-v", "error", "-show_entries",
                       "format=duration:stream=codec_type,width,height,avg_frame_rate:stream_side_data=rotation",
                       "-of", "json", str(p)]))
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise ValueError(f"{p.name} has no video stream")
    num, den = (v.get("avg_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    w, h = v["width"], v["height"]
    if any(abs(int(sd.get("rotation", 0))) == 90 for sd in v.get("side_data_list", [])):
        w, h = h, w  # phone footage: ffmpeg auto-rotates on decode
    return {"duration": float(d["format"]["duration"]), "width": w, "height": h,
            "fps": round(fps, 3), "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


_models: dict = {}


def transcribe(path: Path, duration: float, model: str, language: str | None, progress) -> tuple[list, str]:
    from faster_whisper import WhisperModel

    # ponytail: decode with ffmpeg instead of faster-whisper's PyAV path (version clashes, slower)
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if model not in _models:
        _models[model] = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
    segs, info = _models[model].transcribe(audio, word_timestamps=True, vad_filter=True, beam_size=1,
                                           language=language, condition_on_previous_text=False)
    words = []
    for s in segs:
        words += [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)}
                  for w in s.words or [] if w.word.strip()]
        progress(min(s.end / max(duration, 1), 1.0))
    return words, info.language


def video_dir(vid: str) -> Path:
    return HOME / "videos" / vid


def load(vid: str) -> tuple[dict, list] | None:
    d = video_dir(vid)
    try:
        return json.loads((d / "meta.json").read_text()), json.loads((d / "words.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None  # missing or half-written: treat as not ingested


def ingest(source: str, vid: str, model: str, language: str | None, state: dict) -> dict:
    d = video_dir(vid)
    d.mkdir(parents=True, exist_ok=True)
    state["stage"] = "downloading" if is_url(source) else "probing"
    path = fetch(source, d)
    info = probe(path)
    state["stage"] = "transcribing"
    words, lang = ([], None)
    if info["audio"]:
        words, lang = transcribe(path, info["duration"], model, language, lambda f: state.update(progress=f))
    meta = {"id": vid, "source": source, "path": str(path), "title": path.stem, **info,
            "language": lang, "model": model}
    write_atomic(d / "words.json", json.dumps(words))
    write_atomic(d / "meta.json", json.dumps(meta, indent=1))  # last: its presence marks the ingest complete
    return meta


def write_atomic(p: Path, text: str) -> None:
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, p)


def lines(words: list, max_words: int = 28, gap: float = 1.0) -> list[list]:
    """Sentence-ish transcript lines: break at . ? !, long pauses, or max_words."""
    out, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > gap or len(cur) >= max_words):
            out.append(cur)
            cur = []
        cur.append(w)
        if w["w"][-1:] in ".?!":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def is_filler(w: dict) -> bool:
    return re.sub(r"[^a-z]", "", w["w"].lower()) in FILLERS

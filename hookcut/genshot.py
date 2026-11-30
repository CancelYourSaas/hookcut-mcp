"""AI "wow shots" from one frame via fal.ai (camera moves + named effects), normalized to a 1080x1920 clip.

Needs env FAL_KEY. Stdlib only. Wire-up: generate(frame_jpg, "orbit_right", out_mp4) -> concat with a hookcut clip.
"""

import base64
import hashlib
import re
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

CAM = "minimax/h3-max/camera-controls"  # billed per second: 768P standard $0.08/s (fal.ai, from 2026-11-16)
FX = "fal-ai/pixverse/v5/effects"  # billed per clip: 720p 5 s $0.20, 8 s $0.40
_CAM_PARAMS = {"resolution": "768P", "prompt_expansion_mode": "balanced"}


def _orbit(az: float, dist: tuple = (1, 1), el: tuple = (0, 0), start: float = 0) -> list:
    """camera_trajectory keyframes (time 0-1; azimuth/elevation in degrees; distance relative)."""
    return [{"time": 0, "azimuth": start, "elevation": el[0], "distance": dist[0]},
            {"time": 1, "azimuth": az, "elevation": el[1], "distance": dist[1]}]


def _cam(desc: str, **extra) -> dict:
    return {"endpoint": CAM, "params": {**_CAM_PARAMS, **extra}, "description": desc,
            "est_cost_usd": 0.40, "per_second": 0.08}


def _fx(effect: str, desc: str) -> dict:
    return {"endpoint": FX, "params": {"effect": effect, "resolution": "720p"}, "description": desc,
            "est_cost_usd": 0.20, "per_second": None}


# est_cost_usd is for the default 5 s shot
PRESETS: dict[str, dict] = {
    "orbit_right": _cam("Full 360 degree orbit around the subject", camera_trajectory=_orbit(360)),
    "orbit_left": _cam("Full 360 degree orbit the other way", camera_trajectory=_orbit(-360)),
    "spiral_in": _cam("Orbit that spirals in close to the subject",
                      camera_trajectory=_orbit(360, dist=(1, 0.35))),
    "push_in": _cam("Straight dolly push-in", free_camera_preset="dolly_in"),
    "pull_out": _cam("Straight dolly pull-out reveal", free_camera_preset="dolly_out"),
    "reveal_orbit": _cam("Quarter orbit that settles front-on while pulling back",
                         camera_trajectory=_orbit(0, dist=(0.6, 1), start=-70)),
    "thunder_god": _fx("Thunder God", "Lightning storm, subject becomes a thunder god"),
    "holy_wings": _fx("Holy Wings", "Glowing angel wings unfold behind the subject"),
    "figurine": _fx("3D Figurine Factory", "Subject turns into a collectible 3D figurine"),
    "liquid_metal": _fx("Liquid Metal", "Subject melts into chrome liquid metal"),
    "dragon_evoker": _fx("Dragon Evoker", "Subject summons a dragon"),
    "earth_zoom": _fx("Earth Zoom", "Zoom out from the subject to the whole planet"),
    "dolly_zoom": _fx("Hitchcock Dolly Zoom", "Vertigo dolly-zoom on the subject"),
    "wukong": _fx("Black Myth: Wukong", "Monkey King armor transformation"),
}


def _key() -> str:
    k = os.environ.get("FAL_KEY", "").strip()
    if not k:  # ponytail: one hardcoded vault row; make it configurable if a second key source shows up
        try:
            p = subprocess.run(["saas-passwords", "get", "hookcut-mcp", "fal.ai API key"], capture_output=True,
                               text=True, timeout=60)
            m = re.search(r"^password:\s*(\S+)\s*$", p.stdout, re.M) if p.returncode == 0 else None
            k = m.group(1) if m else ""
        except (OSError, subprocess.TimeoutExpired):
            k = ""
    if k and re.search(r"\s", k):
        raise RuntimeError("the fal.ai key contains whitespace; check FAL_KEY / the saas-passwords row")
    if not k:
        raise RuntimeError("FAL_KEY is not set: export FAL_KEY=<your fal.ai API key> (https://fal.ai/dashboard/keys)")
    return k


def _http(url: str, key: str | None = None, body: dict | None = None, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    if key:
        req.add_header("Authorization", f"Key {key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        try:
            msg = e.read().decode(errors="replace")[:500]
        except Exception:
            msg = ""
        raise RuntimeError(f"fal.ai HTTP {e.code}: {msg or e.reason}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"network error talking to {url.split('?')[0]}: {e.reason}") from None
    except (ValueError, OSError) as e:  # never echo the request (it carries the key)
        raise RuntimeError(f"request to {url.split('?')[0]} failed: {type(e).__name__}") from None


def _retry(fn, what: str, rid: str, tries: int = 5):
    """Polling/download after a paid submit: retry transient failures; the submit itself is never retried."""
    for i in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            if i == tries - 1 or "HTTP 4" in str(e):
                raise RuntimeError(f"{what} failed for fal.ai request {rid}: {e}. Calling generate_shot again with "
                                   "the same arguments resumes this request instead of paying again.") from None
            time.sleep(2 * (i + 1))


def _ffmpeg(args: list) -> None:
    p = subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.strip()[-400:]}")


def frame_from_video(path, t: float, out_jpg, width: int = 1080, height: int = 1920, focus_x: float = 0.5) -> Path:
    """Grab the frame at t seconds, center-crop to width:height (crop center at focus_x 0-1), write a JPEG."""
    fx = min(max(focus_x, 0.0), 1.0)
    vf = (f"crop=w='min(iw,ih*{width}/{height})':h='min(ih,iw*{height}/{width})':"
          f"x='min(max(iw*{fx}-ow/2,0),iw-ow)':y='(ih-oh)/2',scale={width}:{height},setsar=1")
    Path(out_jpg).unlink(missing_ok=True)
    _ffmpeg(["-ss", f"{max(t, 0):.3f}", "-i", str(path), "-frames:v", "1", "-vf", vf, "-q:v", "2", str(out_jpg)])
    if not Path(out_jpg).is_file():
        raise ValueError(f"no frame at {t}s (past the end of the video?)")
    return Path(out_jpg)


def _normalize(src: Path, out: Path) -> None:
    """1080x1920, 30 fps, yuv420p H.264 + silent stereo 48 kHz AAC; non-9:16 input gets blurred fill."""
    fc = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30[bg];"
          "[b]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,fps=30,"
          "format=yuv420p,setsar=1[v]")
    _ffmpeg(["-i", str(src), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", fc,
             "-map", "[v]", "-map", "1:a", "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out)])


def generate(image_path: str, preset: str, out_path: Path, prompt: str | None = None, duration: int = 5,
             timeout: int = 600) -> dict:
    """Make an AI shot from an image. Returns {file, preset, endpoint, duration, est_cost_usd, request_id}."""
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; valid: {', '.join(PRESETS)}")
    p = PRESETS[preset]
    key = _key()
    if p["per_second"]:
        if not 3 <= duration <= 15:
            raise ValueError("camera presets take duration 3-15 seconds")
        cost = round(p["per_second"] * duration, 2)
    else:
        if duration not in (5, 8):
            raise ValueError("effect presets take duration 5 or 8 seconds")
        cost = p["est_cost_usd"] * (2 if duration == 8 else 1)
    img = Path(image_path).read_bytes()
    mime = "image/png" if img[:4] == b"\x89PNG" else "image/jpeg"
    payload = {**p["params"], "image_url": f"data:{mime};base64,{base64.b64encode(img).decode()}"}
    if p["endpoint"] == CAM:
        payload["duration"] = duration
        if prompt:
            payload["prompt"] = prompt
    else:
        payload["duration"] = str(duration)  # pixverse enum is "5" | "8"; effects are template-driven, prompt unused
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    job = out_path.with_suffix(".job.json")
    if out_path.exists() and not job.exists():
        return {"file": str(out_path), "preset": preset, "endpoint": p["endpoint"], "duration": duration,
                "est_cost_usd": 0, "request_id": None, "reused": True}
    if job.exists():  # an earlier paid request for these exact inputs: collect it instead of paying again
        sub = json.loads(job.read_text())
    else:
        sub = json.loads(_http(f"https://queue.fal.run/{p['endpoint']}", key, payload))
        job.write_text(json.dumps({k: sub[k] for k in ("request_id", "status_url", "response_url")}))
    rid = sub["request_id"]
    status_url, result_url = sub["status_url"], sub["response_url"]

    t0, wait = time.time(), 2.0
    while True:
        st = json.loads(_retry(lambda: _http(status_url, key), "status check", rid))
        if st.get("error"):
            job.unlink(missing_ok=True)  # failed for good: the next call may submit again
            raise RuntimeError(f"fal.ai generation failed (request {rid}): {st['error']}")
        if st.get("status") == "COMPLETED":
            break
        if time.time() - t0 > timeout:
            raise RuntimeError(f"timed out after {timeout}s waiting for fal.ai request {rid} "
                               f"(last status {st.get('status')}, queue position {st.get('queue_position')})")
        time.sleep(wait)
        wait = min(wait * 1.5, 10.0)
    res = json.loads(_retry(lambda: _http(result_url, key), "result fetch", rid))
    vurl = (res.get("video") or {}).get("url")
    if not vurl:
        raise RuntimeError(f"fal.ai result for request {rid} has no video url: {str(res)[:300]}")

    raw = out_path.with_suffix(".raw.mp4")
    raw.write_bytes(_retry(lambda: _http(vurl, timeout=300), "video download", rid))
    try:
        _normalize(raw, out_path)
    finally:
        raw.unlink(missing_ok=True)
    job.unlink(missing_ok=True)
    return {"file": str(out_path), "preset": preset, "endpoint": p["endpoint"], "duration": duration,
            "est_cost_usd": cost, "request_id": rid}

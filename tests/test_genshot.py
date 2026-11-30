import base64
import io
import json
import subprocess
import urllib.error
from pathlib import Path

import pytest

from hookcut import genshot


def ff(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", *args], check=True)


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,"
                                   "pix_fmt,r_frame_rate,sample_rate,channels", "-of", "json", str(path)])
    return {s["codec_type"]: s for s in json.loads(out)["streams"]}


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


@pytest.fixture
def fal(tmp_path, monkeypatch):
    """Fake fal.ai: records requests, serves submit -> IN_QUEUE -> COMPLETED -> result -> mp4 (16:9, 24 fps, no audio)."""
    src = tmp_path / "fake.mp4"
    ff("-f", "lavfi", "-i", "testsrc=s=320x180:r=24:d=1", "-pix_fmt", "yuv420p", str(src))
    img = tmp_path / "frame.jpg"
    ff("-f", "lavfi", "-i", "testsrc=s=108x192", "-frames:v", "1", str(img))
    st = {"calls": [], "polls": 0, "status_error": None}

    def urlopen(req, timeout=None):
        url, h = req.full_url, {k.lower(): v for k, v in req.header_items()}
        st["calls"].append((req.get_method(), url, h, req.data))
        if url.startswith("https://queue.fal.run/") and "/requests/" not in url:
            ep = url[len("https://queue.fal.run/"):]
            base = "https://queue.fal.run/" + "/".join(ep.split("/")[:2]) + "/requests/rid1"
            return Resp(json.dumps({"request_id": "rid1", "status_url": base + "/status", "response_url": base}).encode())
        if url.endswith("/status"):
            st["polls"] += 1
            if st["status_error"]:
                return Resp(json.dumps({"status": "COMPLETED", "error": st["status_error"]}).encode())
            s = {"status": "IN_QUEUE", "queue_position": 1} if st["polls"] == 1 or st.get("never") else {"status": "COMPLETED"}
            return Resp(json.dumps(s).encode())
        if url.endswith("/requests/rid1"):
            return Resp(json.dumps({"video": {"url": "https://v3.fal.media/files/x/output.mp4"}}).encode())
        if url == "https://v3.fal.media/files/x/output.mp4":
            return Resp(src.read_bytes())
        raise AssertionError(url)

    monkeypatch.setattr(genshot.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(genshot.time, "sleep", lambda s: None)
    monkeypatch.setenv("FAL_KEY", "secret-key")
    st["img"] = img
    return st


def submitted(st):
    c = st["calls"][0]
    return c[1], c[2], json.loads(c[3])


def test_camera_preset(fal, tmp_path):
    out = tmp_path / "o" / "shot.mp4"
    r = genshot.generate(str(fal["img"]), "orbit_right", out, prompt="slow", duration=5)
    url, h, body = submitted(fal)
    assert url == "https://queue.fal.run/minimax/h3-max/camera-controls"
    assert h["authorization"] == "Key secret-key"
    assert body["camera_trajectory"][-1]["azimuth"] == 360 and body["duration"] == 5 and body["prompt"] == "slow"
    assert body["resolution"] == "768P"
    assert body["image_url"] == "data:image/jpeg;base64," + base64.b64encode(fal["img"].read_bytes()).decode()
    assert fal["polls"] == 2
    assert not any("authorization" in c[2] for c in fal["calls"] if "fal.media" in c[1])
    assert r == {"file": str(out), "preset": "orbit_right", "endpoint": genshot.CAM, "duration": 5,
                 "est_cost_usd": 0.4, "request_id": "rid1"}
    s = probe(out)
    assert (s["video"]["width"], s["video"]["height"]) == (1080, 1920)
    assert s["video"]["pix_fmt"] == "yuv420p" and s["video"]["codec_name"] == "h264"
    assert s["video"]["r_frame_rate"] == "30/1"
    assert s["audio"]["codec_name"] == "aac" and s["audio"]["sample_rate"] == "48000" and s["audio"]["channels"] == 2
    assert not list(out.parent.glob("*.raw.mp4"))


def test_free_preset_and_effect(fal, tmp_path):
    genshot.generate(str(fal["img"]), "push_in", tmp_path / "a.mp4")
    assert submitted(fal)[2]["free_camera_preset"] == "dolly_in"
    fal["calls"].clear(); fal["polls"] = 0
    r = genshot.generate(str(fal["img"]), "thunder_god", tmp_path / "b.mp4", duration=8)
    url, _, body = submitted(fal)
    assert url == "https://queue.fal.run/fal-ai/pixverse/v5/effects"
    assert body["effect"] == "Thunder God" and body["duration"] == "8" and body["resolution"] == "720p"
    assert r["est_cost_usd"] == 0.4


def test_unknown_preset(tmp_path):
    with pytest.raises(ValueError, match="orbit_right.*thunder_god"):
        genshot.generate("x.jpg", "nope", tmp_path / "o.mp4")


def test_missing_key(monkeypatch, tmp_path):
    monkeypatch.delenv("FAL_KEY", raising=False)
    with pytest.raises(RuntimeError, match="FAL_KEY"):
        genshot.generate("x.jpg", "orbit_right", tmp_path / "o.mp4")


def test_bad_duration(fal, tmp_path):
    with pytest.raises(ValueError):
        genshot.generate(str(fal["img"]), "thunder_god", tmp_path / "o.mp4", duration=6)


def test_failure_and_timeout(fal, tmp_path, monkeypatch):
    fal["status_error"] = "bad image"
    with pytest.raises(RuntimeError, match="bad image"):
        genshot.generate(str(fal["img"]), "push_in", tmp_path / "o.mp4")
    fal["status_error"] = None
    fal["never"] = True
    with pytest.raises(RuntimeError, match="timed out"):
        genshot.generate(str(fal["img"]), "push_in", tmp_path / "o.mp4", timeout=-1)


def test_http_error_hides_key(fal, monkeypatch, tmp_path):
    def boom(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 422, "Unprocessable", {}, io.BytesIO(b'{"detail":"invalid image"}'))
    monkeypatch.setattr(genshot.urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError, match="422.*invalid image") as e:
        genshot.generate(str(fal["img"]), "push_in", tmp_path / "o.mp4")
    assert "secret-key" not in str(e.value)


def test_frame_from_video(tmp_path):
    src = tmp_path / "wide.mp4"
    ff("-f", "lavfi", "-i", "testsrc=s=640x360:r=10:d=2", "-pix_fmt", "yuv420p", str(src))
    for fx in (0.0, 0.5, 1.0):
        j = genshot.frame_from_video(src, 1.0, tmp_path / f"f{fx}.jpg", focus_x=fx)
        s = probe(j)["video"]
        assert (s["width"], s["height"]) == (1080, 1920)


def test_key_from_vault_takes_only_the_password_line(monkeypatch):
    import subprocess as sp
    from hookcut import genshot
    monkeypatch.delenv("FAL_KEY", raising=False)
    out = "service: fal.ai API key\nurl: https://fal.ai\nusername: me\npassword: abc123:def456\notp: \nnotes: x\n"
    monkeypatch.setattr(genshot.subprocess, "run", lambda *a, **k: sp.CompletedProcess(a, 0, out, ""))
    assert genshot._key() == "abc123:def456"

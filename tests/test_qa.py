import subprocess

import pytest

from hookcut.qa import check

SIZE = "270x480"


def ff(out, *args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(out)], check=True)


def vid(tmp_path, name, vf, dur=3, audio=None):
    out = tmp_path / name
    a = ["-f", "lavfi", "-i", audio] if audio else []
    ff(out, "-f", "lavfi", "-i", f"testsrc2=s={SIZE}:r=25:d={dur}", *a, "-vf", vf, "-pix_fmt", "yuv420p",
       *(["-c:a", "aac"] if audio else []), "-t", str(dur))
    return out


def bad(w, key):
    return [x for x in w if key in x]


def test_clean(tmp_path):
    p = tmp_path / "clean.mp4"
    ff(p, "-f", "lavfi", "-i", f"testsrc2=s={SIZE}:r=25:d=4", "-f", "lavfi", "-i", "sine=f=440:d=4",
       "-af", "loudnorm=I=-14:TP=-2", "-pix_fmt", "yuv420p", "-t", "4")
    w = check(p)
    for k in ("first frame", "photosensitivity", "frozen", "qa skipped"):
        assert not bad(w, k), w


def test_black_first_frame(tmp_path):
    w = check(vid(tmp_path, "b.mp4", "fade=t=in:st=0:d=1"))
    assert bad(w, "first frame is black"), w


def test_strobe(tmp_path):
    p = tmp_path / "s.mp4"
    ff(p, "-f", "lavfi", "-i", f"color=c=white:s={SIZE}:r=25:d=3", "-vf",
       "geq=lum='if(lt(mod(N,4),2),0,255)':cb=128:cr=128,format=yuv420p", "-t", "3")
    w = check(p, declared=[1.0])
    assert bad(w, "photosensitivity"), w
    assert bad(w, "intended accents"), w


def test_frozen(tmp_path):
    w = check(vid(tmp_path, "f.mp4", "trim=duration=2,tpad=stop_mode=clone:stop_duration=2", dur=4))
    assert bad(w, "frozen"), w


def test_loud(tmp_path):
    p = vid(tmp_path, "l.mp4", "null", audio="sine=f=440:d=3")
    q = tmp_path / "loud.mp4"
    ff(q, "-i", str(p), "-c:v", "copy", "-af", "volume=20dB,aresample=48000", "-c:a", "aac")
    w = check(q)
    assert bad(w, "true peak") or bad(w, "loudness"), w


def test_garbage(tmp_path):
    g = tmp_path / "nope.mp4"
    g.write_bytes(b"not a video")
    assert "qa skipped" in check(g)[0]
    assert "qa skipped" in check(tmp_path / "missing.mp4")[0]

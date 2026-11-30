import json
import subprocess

from hookcut import audio, render


def W(w, s, e):
    return {"w": w, "s": s, "e": e}


def test_cues_place_manual_words_and_thin_auto_hits():
    words = [("This", 0.2, 0.5), ("is", 0.6, 0.8), ("wait", 1.0, 1.3), ("what", 1.4, 1.7)]
    c, warn = audio.cues(["word_pop", "flash"], [1.0, 2.0, 3.0, 4.0], 6, True,
                         [["scratch", "wait what"], ["ding", 5.5], ["boom", "nowhere"]], words)
    names = [n for n, _, _ in c]
    assert ("scratch", 1.0) in [(n, t) for n, t, _ in c] and "shutter" not in [n for n, t, _ in c if t == 1.0]
    assert names.count("shutter") == 3 and "pop" not in names  # flash outranks word_pop: one sound per hit
    gains = [g for n, _, g in c if n == "shutter"]
    assert gains == sorted(gains, reverse=True) and gains[0] == 1.0  # repeats step down
    assert any("nowhere" in w for w in warn) and ("ding", 5.5, 1.0) in c
    pops, _ = audio.cues(["word_pop"], [1.0, 2.0], 5, True)
    assert [n for n, _, _ in pops] == ["pop", "pop2"]
    assert audio.cues(["word_pop"], [1.0], 5, False)[0] == []  # sfx off: no auto sounds


def test_duck_merges_close_words():
    assert audio.duck([]) == "1"
    e = audio.duck([(1.0, 1.4), (1.9, 2.2), (5.0, 5.5)])
    assert e.count("min(") == 2 and "0.800" in e and "2.700" in e  # 1.0-2.2 merged (gap 0.5 < 0.8)


def mk_source(path, dur=8):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=25:d={dur}",
                    "-f", "lavfi", "-i", f"sine=f=220:d={dur},volume=0.3", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return {"id": "t", "path": str(path), "title": "t", "duration": dur, "width": 640, "height": 360, "fps": 25.0, "audio": True}


WORDS = [W(x, 0.3 + i * 0.7, 0.8 + i * 0.7) for i, x in enumerate("We grew revenue 300% in two months wait what".split())]


def ebur(path):
    err = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    tail = err[err.rindex("Summary"):]
    return float(tail.split("I:")[1].split()[0]), float(tail.split("Peak:")[-1].split()[0])


def test_render_with_sfx_sounds_and_music(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "HOME", tmp_path)
    meta = mk_source(tmp_path / "src.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=3", "-c:a", "aac",
                    str(tmp_path / "bed.m4a")], check=True)
    clip = {"start": 0, "end": 7.5, "title": "Revenue", "emphasis": ["revenue", "wait"],
            "effects": ["punch_in", "flash", "fade_out"], "sfx": True, "sounds": [["scratch", "wait"]],
            "music": str(tmp_path / "bed.m4a")}
    out = tmp_path / "o.mp4"
    r = render.render(meta, WORDS, clip, out, render.captions.get_style("bold"), {})
    assert out.exists() and not any(k.startswith("_") for k in r)
    i, peak = ebur(out)
    assert abs(i + 14) < 2.0 and peak <= -0.5, (i, peak)  # loudnorm + limiter hold with sfx and a bed
    assert abs(r["duration"] - float(json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(out)]))["format"]["duration"])) < 0.15


def test_render_multi_places_transition_and_part_cues(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "HOME", tmp_path)
    meta = mk_source(tmp_path / "src.mp4")
    clip = {"segments": [[0, 3.6], [3.7, 7.5]], "title": "t", "emphasis": ["revenue"], "effects": ["slow_zoom", "glitch"],
            "transition": "whip", "sfx": True, "sounds": [["ding", "months"]]}
    out = tmp_path / "m.mp4"
    r = render.render_multi(meta, WORDS, clip, out, render.captions.get_style("bold"), {})
    assert out.exists() and not any("not spoken" in w for w in r["warnings"])


def test_out_of_range_cue_warns():
    c, warn = audio.cues([], [], 5, False, [["ding", 9.0]])
    assert c == [] and any("outside the clip" in w for w in warn)


def test_no_sfx_means_no_transition_sound_and_no_false_upscale_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "HOME", tmp_path)
    meta = mk_source(tmp_path / "src.mp4")
    seen = []
    real = audio.mix
    monkeypatch.setattr(audio, "mix", lambda inputs, cl, *a, **k: seen.append(cl) or real(inputs, cl, *a, **k))
    clip = {"segments": [[0, 3.6], [3.7, 7.5]], "title": "t", "transition": "whip", "sounds": [["ding", "months"]]}
    r = render.render_multi(meta, WORDS, clip, tmp_path / "m.mp4", render.captions.get_style("bold"), {})
    assert [n for n, _, _ in seen[-1]] == ["ding"]  # sfx off: the manual cue only, no whoosh on the join
    r = render.render(meta, WORDS, {"start": 0, "end": 7.5, "title": "t"}, tmp_path / "o.mp4", render.captions.get_style("bold"), {})
    assert not any("upscale" in w for w in r["warnings"])  # 360p source, but no zoom effect

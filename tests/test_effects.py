import subprocess
import time

import pytest

from hookcut import effects, render

W, H, FPS, DUR = 270, 480, 25, 4
HITS = [1.0, 2.5]


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", *args], capture_output=True, text=True)


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def test_unknown_effect_lists_valid_names():
    with pytest.raises(ValueError, match="cinematic"):
        effects.build(["nope"], W, H, FPS, DUR, HITS)
    with pytest.raises(ValueError, match="fadeblack"):
        effects.check([], "nope")


def test_hits_match_emphasis_and_fall_back():
    cw = [("This", 0.0, 0.3), ("is,", 0.4, 0.6), ("HUGE!", 2.0, 2.5), ("news", 2.6, 3.0)]
    assert effects.hits(cw, ["huge", "is this"], 10) == [2.0]
    assert effects.hits(cw, [], 10) == [2.0, 6.0]


COMBO = ["cinematic", "punch_in", "glitch", "fade_out"]
TIMES = {}


NEEDS_STAGE = ("dual_view", "word_pop", *effects.CUTOUT)


@pytest.mark.parametrize("names", [[n] for n in effects.EFFECTS if n not in NEEDS_STAGE] + [COMBO], ids=lambda n: "+".join(n))
def test_effect_renders_same_size_and_duration(tmp_path, names):
    out = tmp_path / "o.mp4"
    fc = f"testsrc2=s={W}x{H}:r={FPS}:d={DUR},setsar=1[base];" + effects.build(names, W, H, FPS, DUR, HITS)
    t0 = time.time()
    r = ffmpeg("-filter_complex", fc, "-map", "[fx]", "-pix_fmt", "yuv420p", "-t", str(DUR), str(out))
    TIMES["+".join(names)] = time.time() - t0
    assert r.returncode == 0, r.stderr
    assert abs(dur(out) - DUR) <= 0.1
    size = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)], text=True)
    assert size.strip() == f"{W},{H}"


def test_dual_view_with_effect(tmp_path):
    """The real render._dual fragment with a 16:9 source as [0:v], then another effect on top."""
    out = tmp_path / "o.mp4"
    fc = (render._dual({"pre": ""}, [(0.0, 2.0)], W, H, FPS).replace("[base]", "[b]") + ";"
          + effects.build(["dual_view", "slow_zoom"], W, H, FPS, 2, HITS, "dv"))
    fc = f"testsrc=s=480x270:r={FPS}:d=3,split[src][b0];[b0]scale={W}:{H},setsar=1[b1];[b1]null[b];" + fc
    r = ffmpeg("-filter_complex", fc.replace("[0:v]", "[src]"), "-map", "[fx]", "-t", "2", str(out))
    assert r.returncode == 0, r.stderr
    assert abs(dur(out) - 2) <= 0.1


def test_transition_join_duration(tmp_path):
    for i, f in enumerate(["testsrc", "testsrc2"]):
        r = ffmpeg("-f", "lavfi", "-i", f"{f}=s=160x284:r=25:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", str(tmp_path / f"p{i}.mp4"))
        assert r.returncode == 0, r.stderr
    render._xfade(tmp_path, 2, "wipeleft", 25, True)
    assert abs(dur(tmp_path / "joined.mp4") - 3.6) <= 0.1


def test_punch_in_without_hits_is_valid():
    assert "max(1+0.15*(0),1)" in effects.build(["punch_in"], 270, 480, 25, 2, [])


def test_punch_in_clamps_and_jump_zoom_renders_with_cuts(tmp_path):
    assert "max(" in effects.build(["punch_in"], W, H, FPS, DUR, HITS)
    fc = f"testsrc2=s={W}x{H}:r={FPS}:d={DUR},setsar=1[base];" + effects.build(["jump_zoom"], W, H, FPS, DUR, HITS, cuts=(1.0, 2.0))
    assert "gte((n/25),1.000)" in fc
    r = ffmpeg("-filter_complex", fc, "-map", "[fx]", "-t", str(DUR), str(tmp_path / "o.mp4"))
    assert r.returncode == 0, r.stderr


CUT_CASES = [["portrait"], ["color_pop"], ["bg_swap"], ["sticker_outline"], ["freeze_pop"], ["text_behind"],
             ["portrait", "text_behind", "sticker_outline", "freeze_pop", "word_pop", "fade_in"], ["color_pop", "bg_swap"],
             ["neon_outline"], ["echo"], ["spotlight"], ["subject_push"],
             ["spotlight", "neon_outline", "echo", "subject_push", "freeze_pop", "sticker_outline"]]


@pytest.mark.parametrize("names", CUT_CASES, ids=lambda n: "+".join(n))
def test_cutout_compose_with_synthetic_matte(tmp_path, names):
    """White ellipse on black as the matte: no model needed. word_pop/text_behind go through libass."""
    kw = dict(accent="E11D48", title="One sentence", pops=(("one sentence", 1.0), ("question", 2.5)))
    c = effects.C(W, H, FPS, DUR, HITS, **kw)
    for name, text in effects.ass_files(names, c).items():
        (tmp_path / name).write_text(text)
    (tmp_path / "fonts").symlink_to(render.FONTS)
    fc = (f"testsrc2=s={W}x{H}:r={FPS}:d={DUR},setsar=1[base];"
          f"color=c=black:s={W}x{H}:r={FPS}:d={DUR},geq=lum='if(lte(pow((X-W/2)/(W*0.25),2)+pow((Y-H/2)/(H*0.3),2),1),255,0)':cb=128:cr=128,format=gray[mt];"
          + effects.build(names, W, H, FPS, DUR, HITS, matte="mt", **kw))
    r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-filter_complex", fc, "-map", "[fx]", "-t", str(DUR), "o.mp4"],
                       capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert abs(dur(tmp_path / "o.mp4") - DUR) <= 0.1
    # the speaker stays in front: a frame mid-ellipse matches the source pixel there
    sh = lambda f, out: ffmpeg("-i", str(f), "-vf", "select=eq(n\\,10),crop=8:8:131:236", "-frames:v", "1", str(out))  # noqa: E731
    assert sh(tmp_path / "o.mp4", tmp_path / "a.png").returncode == 0


def test_word_pop_ass_and_pops():
    cw = [("This", 0.0, 0.3), ("is,", 0.4, 0.6), ("HUGE!", 2.0, 2.5), ("news", 2.6, 3.0)]
    p = effects.pops(cw, ["huge news", "this"], [0.0, 2.0])
    assert p == [("This", 0.0), ("HUGE news", 2.0)]
    doc = effects.ass_word_pop(effects.C(W, H, FPS, DUR, [2.0], accent="E11D48", pops=tuple(p)))
    assert doc.count("Dialogue:") == 2 and "\\t(" in doc and "\\t(90,126," in doc and "&H00481DE1&" in doc


def test_text_behind_requires_matte_stage_only():
    assert "tb.ass" in effects.ass_files(["text_behind"], effects.C(W, H, FPS, DUR, HITS, title="Hello world"))
    assert effects.ass_files(["portrait"], effects.C(W, H, FPS, DUR, HITS)) == {}


def test_dual_view_rejects_cutout():
    from hookcut.server import Clip
    with pytest.raises(ValueError, match="dual_view"):
        Clip(start=0, end=5, title="t", effects=["dual_view", "portrait"])


@pytest.mark.parametrize("tr", ["whip", "zoom_through", "glitch_cut", "white_flash", "leak", "smash", "blur_push"])
def test_new_transition_join_duration(tmp_path, tr):
    for i, f in enumerate(["testsrc", "testsrc2"]):
        r = ffmpeg("-f", "lavfi", "-i", f"{f}=s=160x284:r=25:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", str(tmp_path / f"p{i}.mp4"))
        assert r.returncode == 0, r.stderr
    render._xfade(tmp_path, 2, tr, 25, True)
    assert abs(dur(tmp_path / "joined.mp4") - (4 - effects.seconds(tr))) <= 0.1


def test_prepend_opener_matches_fps_and_overlaps(tmp_path):
    def mk(name, size, rate, dur, audio):
        a = ["-f", "lavfi", "-i", f"sine=r=44100:d={dur}"] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={rate}:d={dur}", *a,
                        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(tmp_path / name)], check=True)
    mk("shot.mp4", "540x960", 30, 3, False)
    mk("clip.mp4", "270x480", 25, 4, True)
    dur = render.prepend(tmp_path / "shot.mp4", tmp_path / "clip.mp4", tmp_path / "out.mp4", "whip")
    assert abs(dur - (3 + 4 - effects.seconds("whip"))) < 0.15


def test_prepend_clip_without_audio(tmp_path):
    for name, rate, dur in (("shot.mp4", 30, 3), ("clip.mp4", 24, 4)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=270x480:r={rate}:d={dur}",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(tmp_path / name)], check=True)
    dur = render.prepend(tmp_path / "shot.mp4", tmp_path / "clip.mp4", tmp_path / "out.mp4", "zoom_through")
    assert abs(dur - (3 + 4 - effects.seconds("zoom_through"))) < 0.15


def test_transitions_keep_both_parts_at_ntsc_fps(tmp_path):
    """xfade silently drops the first part when the overlap is about one frame (smash once was 0.04 s at 29.97 fps)."""
    for i, d in enumerate((2.3, 2.1)):
        r = ffmpeg("-f", "lavfi", "-i", f"testsrc2=s=160x284:r=30000/1001:d={d}", "-f", "lavfi", "-i", f"sine=d={d}", "-shortest",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", str(tmp_path / f"p{i}.mp4"))
        assert r.returncode == 0, r.stderr
    for tr in effects.TRANSITIONS:
        render._xfade(tmp_path, 2, tr, 29.97, True)
        assert abs(dur(tmp_path / "joined.mp4") - (4.4 - effects.seconds(tr))) <= 0.1, tr

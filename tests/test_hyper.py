import pytest

from hookcut import hyper
from hookcut.server import Clip

W = [("I", 0.0, 0.2), ("was", 0.2, 0.4), ("broke.", 0.4, 0.9), ("I", 5.0, 5.2), ("emailed", 5.2, 5.6), ("the", 5.6, 5.7),
     ("50", 5.8, 6.2), ("richest", 6.2, 6.6), ("people", 6.6, 7.0), ("a", 8.0, 8.1), ("$1", 8.2, 8.5), (".2", 8.5, 8.7),
     ("million", 8.7, 9.0), ("contract", 9.0, 9.5), ("no", 20.0, 20.2), ("one", 20.2, 20.4), ("responded.", 20.4, 21.0)]
CLIP = {"title": "Broke, married, and nobody answered", "emphasis": ["broke", "50 richest", "no one responded"],
        "motion": ["headline", "captions", "numbers", "stamps"], "motion_tone": "red"}


def fx(spec, t):
    return [e for e in spec["spec"]["effects"] if e["type"] == t]


def test_headline_split_and_tone():
    h = fx(hyper.motion_spec(CLIP, W, 22), "headline")[0]
    assert (h["l1"], h["l2"]) == ("Broke, married, and", "nobody answered")
    assert h["tone"] == "red" and h["at"] == 0 and h["until"] == 3.5 and h["y"] == 250


def test_headline_prefers_emphasis_in_l2():
    assert hyper._split_title("The $1.2M contract that changed everything", ["contract"]) == ("The $1.2M contract that", "changed everything")
    assert hyper._split_title("We hit a record", ["record"]) == ("We hit a", "record")
    assert hyper._split_title("Never hire fast again", ["fast"]) == ("Never hire", "fast again")
    assert hyper._split_title("Wow", []) == ("Wow", "")


def test_title_seconds_sets_until():
    h = fx(hyper.motion_spec({**CLIP, "title_seconds": 2}, W, 22), "headline")[0]
    assert h["until"] == 2


def test_numbers_only_spoken_digits():
    s = hyper.motion_spec({**CLIP, "emphasis": ["50 richest", "$1.2 million", "11 thousand"]}, W, 22)
    nums = fx(s, "big_number")
    assert [n["value"] for n in nums] == ["50", "$1.2"]  # "11 thousand" is not spoken: never invented
    assert nums[0]["label"] == "RICHEST" and nums[1]["label"] == "MILLION"
    assert nums[0]["until"] == pytest.approx(nums[1]["at"])  # second number takes over the zone, no overlap
    assert fx(hyper.motion_spec({**CLIP, "emphasis": ["broke"]}, W, 22), "big_number") == []


def test_number_during_headline():
    early = [("50", 0.5, 0.8), ("people", 0.8, 1.0)] + [("x", 4 + i, 4.5 + i) for i in range(5)]
    s = hyper.motion_spec({**CLIP, "emphasis": ["50 people"]}, early, 10)
    assert fx(s, "big_number") == [] and any("headline" in w for w in s["warnings"])
    mid = [("50", 2.0, 2.3), ("people", 2.3, 2.6)] + [("x", 4 + i, 4.5 + i) for i in range(5)]
    s = hyper.motion_spec({**CLIP, "emphasis": ["50 people"]}, mid, 10)
    assert fx(s, "headline")[0]["until"] == 2.0 and fx(s, "big_number")


def test_stamp_is_last_emphasis_uppercase():
    st = fx(hyper.motion_spec(CLIP, W, 22), "stamp")[0]
    assert st["text"] == "NO ONE RESPONDED" and st["at"] == 20.0 and "until" not in st


def test_no_top_zone_collision():
    w = W + [("$90", 19.0, 19.4), (",000", 19.4, 19.7)]
    w.sort(key=lambda x: x[1])
    s = hyper.motion_spec({**CLIP, "emphasis": ["50 richest", "$90,000", "no one responded"], "motion": ["numbers", "stamps"]}, w, 22)
    nums, st = fx(s, "big_number"), fx(s, "stamp")[0]
    assert [n["value"] for n in nums] == ["50", "$90,000"] and nums[-1]["until"] <= st["at"]
    wins = sorted((e["at"], e.get("until", 99)) for e in nums + [st])
    assert all(a2 >= b1 for (_, b1), (a2, _) in zip(wins, wins[1:]))
    same = hyper.motion_spec({**CLIP, "emphasis": ["$90,000"], "motion": ["numbers", "stamps"]}, w, 22)
    assert len(fx(same, "big_number")) == 1 and not fx(same, "stamp") and same["warnings"]


def test_captions_keys_and_skipped_unspoken():
    s = hyper.motion_spec({**CLIP, "emphasis": ["broke", "ghost phrase"], "motion": ["captions", "stamps"]}, W, 22)
    assert fx(s, "keyword_captions")[0]["keys"] == ["broke", "ghost phrase"]
    assert any("ghost phrase" in w for w in s["warnings"])
    assert s["spec"]["captions"] is False and not fx(s, "headline")


def test_merge_words():
    assert [w for w, _, _ in hyper.merge_words([("11", 1, 2), (",000", 2, 3), ("x", 3, 4)])] == ["11,000", "x"]


def test_clip_validation():
    base = dict(start=1, end=20, title="t")
    assert Clip(**base, motion=["all"]).motion == ["all"]
    with pytest.raises(ValueError):
        Clip(**base, motion=["captions"], hf_captions="x")
    Clip(**base, motion=["headline"], hf_captions="x")


def test_apply_skips_non_vertical(tmp_path):
    w = hyper.apply(tmp_path / "a.mp4", {"motion": ["all"]}, [], 10, "16:9")
    assert "9:16" in w[0]


def test_motion_failure_rerenders_with_hookcut_title_and_captions(monkeypatch, tmp_path):
    """motion switched hookcut's title/captions off; if the layer fails, the clip is rendered again with them on"""
    from hookcut import server, hyper, render
    calls = []

    def fn(meta, words, clip, out, *rest):
        calls.append((clip.get("show_title", True), rest[-1]))
        return {"warnings": [], "_words": [("hi", 0.0, 0.3)]}

    def boom(*a, **k):
        raise hyper.MotionFailed("render failed")

    monkeypatch.setattr(hyper, "apply", boom)
    monkeypatch.setattr(render, "_dur", lambda p: 5.0)
    c = server.Clip(start=0, end=5, title="Broke and married", motion=["all"])
    r = server._with_opener(fn, c, {}, [], c.model_dump(), tmp_path / "x.mp4", {}, {}, "9:16", True, True, True)
    assert calls == [(False, False), (True, True)]           # motion render, then the plain re-render
    assert "_words" not in r and "hookcut's own title and captions" in r["warnings"][-1]


def test_hf_captions_effect_uses_component_scale():
    from hookcut.hyper import motion_spec
    fx = motion_spec({"hf_captions": "caption-highlight", "title": "x"}, [("hi", 0.0, 0.4)], 5.0)["spec"]["effects"]
    blk = [e for e in fx if e["type"] == "block_captions"]
    assert blk == [{"type": "block_captions", "name": "caption-highlight", "y": 1400}]  # no size: 1 = native scale

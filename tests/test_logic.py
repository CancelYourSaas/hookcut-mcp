from hookcut import captions, reframe, render


def W(w, s, e):
    return {"w": w, "s": s, "e": e}


WORDS = [W("Hello.", 0.0, 0.5), W("This", 1.0, 1.2), W("um", 1.3, 1.6), W("works", 1.7, 2.0),
         W("great.", 4.0, 4.4), W("Next", 4.6, 4.9)]


def test_snap_never_splits_words_and_warns():
    ws, warn, _ = render.snap(WORDS, 1.1, 4.2)  # starts and ends inside words
    assert [w["w"] for w in ws] == ["This", "um", "works", "great."]
    assert warn == []
    ws, warn, _ = render.snap(WORDS, 0.9, 1.25)  # "This" runs straight into "um"
    assert any("ends mid-sentence" in x for x in warn)


def test_keep_intervals_drops_fillers_and_pauses():
    ws, _, _ = render.snap(WORDS, 1.0, 4.4)
    iv = render.keep_intervals(ws, tighten=True, drop_fillers=True)
    assert len(iv) == 3  # This | works | great. (filler cut + 2 s pause cut)
    assert iv[0][1] <= 1.3 and iv[1][0] >= 1.6 - render.PAD_IN
    assert len(render.keep_intervals(ws, tighten=False, drop_fillers=False)) == 1
    f, total = render.timemap([(0, 1), (3, 4)])
    assert f(0.5) == 0.5 and f(3.5) == 1.5 and total == 2


def test_camera_holds_pans_and_cuts():
    cw = 0.316
    still = [(i / 6, 0.5 + (0.01 if i % 2 else -0.01)) for i in range(30)]
    assert len(reframe.camera(still, cw)) == 1  # jitter inside dead zone: no movement
    jump = [(i / 6, 0.25 if i < 12 else 0.75) for i in range(30)]
    pts = reframe.camera(jump, cw)
    assert len(pts) == 3 and pts[2][0] - pts[1][0] < 0.01  # big jump -> hard cut
    expr = reframe.lerp_expr([(0, 0.1), (1, 0.1), (1.5, 0.3)], 1920)
    assert expr.startswith("if(lt(t,1.000),192.0,")


def test_caption_colors_and_groups():
    assert captions.color("#FFE500") == "&H0000E5FF&"
    assert captions.ts(61.234) == "0:01:01.23"
    g = captions.group([("Hi", 0, .2), ("there.", .3, .5), ("New", .6, .8), ("one", .9, 1)], 3, 20)
    assert [len(x) for x in g] == [2, 2]
    ass = captions.build([("Hi", 0, .4), ("there", .5, .9)], captions.get_style("hormozi"), 1080, 1920, .7, 1.0,
                         title="Hook", handle="@me")
    assert "Style: Cap,Montserrat Black" in ass and ass.count("Dialogue: 0") == 2 and "@me" in ass


def test_padding_never_bleeds_into_neighbour_words():
    words = [W("Hello", 1.0, 1.3), W("world.", 1.35, 1.9), W("Next", 1.96, 2.3)]
    ws, _, bounds = render.snap(words, 1.0, 1.9)
    iv = render.keep_intervals(ws, True, True, bounds)
    assert iv[-1][1] <= 1.96 and iv[0][0] >= 0.0


def test_snap_keeps_short_first_word_at_rounded_line_time():
    words = [W("you.", 136.0, 138.0), W("I", 138.86, 138.93), W("then", 139.0, 139.3), W("applied.", 139.4, 141.7)]
    ws, warn, _ = render.snap(words, 138.9, 141.7)  # "[138.9-141.7]" as the transcript shows it
    assert ws[0]["w"] == "I" and ws[-1]["w"] == "applied." and warn == []


def test_title_seconds_and_variant_names(tmp_path):
    ass = captions.build([], captions.get_style("bold"), 1080, 1920, .7, 30.0, title="Hook", captions=False, title_end=4)
    assert "Dialogue: 2,0:00:00.00,0:00:04.00,Title" in ass
    names = [p.name for p in render.reserve(tmp_path, [("Same title", "A"), ("Same title", "B")])]
    assert names == ["01-same-title-a.mp4", "02-same-title-b.mp4"]


def test_hide_box_uses_source_coordinates_with_trim():
    meta = {"width": 1920, "height": 1080}
    pre = render.prepped(meta, 0.2, [0.1, 0.5, 0.8, 0.1])["pre"]
    assert "crop=iw:864:0:0," in pre and "delogo=x=192:y=540:w=1536:h=108" in pre
    import pytest
    with pytest.raises(ValueError):
        render.prepped(meta, 0.2, [0.1, 0.85, 0.8, 0.1])  # box lies in the trimmed-away strip
    ass = captions.build([], captions.get_style("bold"), 1080, 1920, .7, 30.0, title="T", captions=False, title_end=0.5)
    assert "0:00:00.00,0:00:00.50,Title" in ass

---
name: video-style-copy
description: Analyze a reference video or channel (YouTube Shorts, TikTok, Reels, any MP4) and copy its STYLE so you can make new videos that look and sound like it - layout, fonts, colours, captions, motion, pacing, sound, structure. Builds a reusable style (a HyperFrames style or an explainroo format for animated explainers, a hookcut recipe or motion-fx spec for footage), then generates videos in it. Use when the user says "copy this style", "make videos like this channel", "mimic", "in the style of", "same look as", or shares a reference video/channel and asks for videos like it.
---

# Copy a video style

You copy a style's design language, never its identity. Allowed: layout, type choices, colour roles,
caption treatment, motion, pacing, sound design, story structure. Never copy: logos, names, handles,
catchphrases ("follow the X"), mascots and characters, their footage, images or music, or a look so
exact it could pass as their channel. Reference downloads are for analysis only and stay in scratch.
Never invent facts for the new videos: every claim, number and date comes from a checked source.

Saved styles live in `styles/` next to this file and are listed at the end; check there first.

## 1. Get references

Pick 2-3 videos: the best performer and two typical ones (for a channel:
`yt-dlp --flat-playlist --print "%(id)s|%(view_count)s|%(title)s" <channel>/shorts`).

```bash
PY=~/projects/cancelyoursaas/agents-mcps/hookcut-mcp/.venv/bin/python   # has numpy; system python does not
$PY -I ~/.claude/skills/video-style-copy/analyze.py <url-or-file> [...] --out <scratch>/style-an
```

Per video you get `hook.jpg` (first 6 s at 3 fps), `sheet.jpg` (whole video), full-size stills,
`stats.json` (hard cuts, avg shot, `changing_share`, `longest_still_s`, palette, LUFS, words/s) and
`words.md` (narration with word times). Look at every image with Read. Pull more frames with ffmpeg
at moments that matter (hook, first chapter change, payoff, end card).

## 2. Decide what kind of video it is

| What you see | Engine |
|---|---|
| A real person/camera footage most of the time, captions on top | hookcut (clips the user's own long video) |
| Drawn UI, text, diagrams, icons, screenshots; AI or voice-over narration; few or no hard cuts | **HyperFrames** (default: HTML + GSAP, local Kokoro voice) or explainroo |
| Footage plus heavy graphics | hookcut to cut, then the HyperFrames `motion-fx` / editing skills on top (see hookcut-effects) |

`hard_cuts` near 0 with `changing_share` > 0.2 means one animated canvas (motion graphics).

## 3. Write the style spec

Write `styles/REFERENCE-<name>.md` (see `REFERENCE-buildarc.md` for the bar). Sections: ground,
type (closest Google Fonts, sizes in px on a 1080-wide frame), layout zones as % of height, captions
(case, words per chunk, keyword treatment, position), recurring objects, motion and transitions,
pace (changes per second, words/s, length), sound (voice, music, sfx, LUFS), story structure (hook,
chapters, payoff, end card), measured hex colours, and a "do not copy" list of their branding.

## 4. Build the style

- **HyperFrames** (default for motion graphics): copy `styles/editorial-hf/` to `styles/<name>-hf/` and change
  the CSS block, layout constants and the visual types in `build.py` to the measured look; keep the pipeline
  (per-scene `hyperframes tts`, whisper word times, captions, sfx, loudnorm, sheet). Update its `guide.md` and
  add a fictional or fact-checked `example/video.json` that renders. Ready-made pieces: `npx hyperframes
  catalog --json` (334 blocks: charts, code, chat, flowcharts, transitions) and `hyperframes add <name>`.
  Needs `~/claude-editing-skills` (kit fonts, GSAP, venv with faster-whisper + kokoro-onnx).
- **explainroo** (run `npx --yes explainroo docs`, then `docs formats`, `docs short-video`,
  `docs settings custom-looks`, `docs scene-api`): make a format folder `styles/<name>/` with
  `format.json`, `guide.md` (< 4 KB, for an agent who never saw it), `format.js` helpers for each
  recurring object, a look JSON with the measured colours and fonts, `video.json`, and a short
  fictional example that passes `check`. A neutral follow card uses the user's own name/handle
  from `video.json`, or none; never invent a handle.
- **hookcut**: write `styles/<name>.json` with the caption style, effects, transitions, sfx and
  brand settings (see the hookcut-effects and hookcut-brand skills), plus the clip-picking rules
  (length, hook type, pacing), and save the brand with `save_brand`.

Compare before you call it done: put 4 of your frames beside 4 reference frames at matching
moments (`ffmpeg ... hstack/vstack`, ~1400 px wide) into `compare.jpg`, look at it, fix the biggest
differences (fonts, sizes, positions, colours, spacing, pace), at most twice.

## 5. Make videos in the style

For HyperFrames, per video: fact sheet first (as below), then `mkdir <workdir>/<slug>`, write `video.json` per
the style's `guide.md`, run `~/claude-editing-skills/kit/.venv/bin/python styles/<name>-hf/build.py video.json`,
Read the sheet plus 4 frames at scene changes, fix and re-render (at most twice), report length and path.

For explainroo, per video:
1. Facts first: a fact sheet with sources. News goes through web research (agy per the user's
   rules) and is re-checked; drop anything you can't confirm.
2. `cp -r styles/<name> <workdir>/videos/<slug>`; remove the example's `build/`, `out/`, `example.mp4`.
3. Write `script.md` (hook line first, 6-14 word sentences, one promise paid off, `*stars*` on 1-2
   keywords a sentence) and `scenes.js` with the format's helpers; keep scene names in both files.
4. `npx --yes explainroo voice`, `check` (fix every error and warning), `sheet`, `still`; look at them.
5. `render`, then `verify`; report its last line, the length and the path.

Many videos: run them in parallel sub-agents (Sonnet for anything that writes files), each given
the fact sheet, the format folder and this procedure. Spot-check every result's sheet yourself.

## Saved styles

| Style | Engine | For |
|---|---|---|
| `styles/editorial-hf/` | HyperFrames | the editorial look below, rendered by HyperFrames; `guide.md` has the video.json format |
| `styles/dev-editorial/` | explainroo format | calm AI/dev explainers: serif two-line headline (italic red/blue), chapter pills, UI cards, blue cursor, small word captions |
| `styles/dev-news/` | explainroo format | fast AI/dev news: pastel blob ground, huge uppercase captions with a blue keyword box, big blue numbers, logos and screenshots |

All three come from `REFERENCE-buildarc.md` (the buildarcAi channel, analysed 2026-11-30).

---
name: motion-fx
description: Adds independent motion-graphics effects (editorial headline, kicker pill, chapter row, status card with heartbeat, code card, cursor, big number, news captions, strike-through, stamp) and two layout grounds to a talking-head clip, in the buildarcAi design language. Each effect is anchored to spoken words. Use when the user runs /motion-fx or asks for a headline, stamp, big number, news-style captions or "cards on top, me at the bottom" on a 9:16 clip.
---

# /motion-fx

Pick effects, anchor each to a word. Every effect is a separate `type`; use 2 to 3 per clip.

## First use
Resolve the kit from this skill's "Base directory" and set up once:
```bash
SKILL_DIR="<base directory of this skill>"
KIT=$(python3 -c 'import os,sys;print(os.path.realpath(os.path.join(sys.argv[1],"..","..","kit")))' "$SKILL_DIR")
PY="$KIT/.venv/bin/python"; [ -x "$PY" ] || bash "$KIT/setup.sh"
```
Needs ffmpeg, Node, and `GROQ_API_KEY` for the first transcription.

## Steps
1. `"$PY" "$KIT/reel.py" words <video>` for word times; pick whole sentences for `start`/`end`.
2. `"$PY" "$KIT/reel.py" frame <video> <t> f.jpg` to read where the head top and chin are (y in 1080x1920).
3. Write `<clip>.motion-fx.json` (below). Times are seconds from `start` or a spoken word (`"sauce"`, `"sauce#2"`, `"sauce+0.2"`).
4. `"$PY" "$SKILL_DIR/build.py" spec.json` -> mp4 + `.sheet.jpg`. Look at the sheet and at frames at the effect moments.

## Spec
```json
{"video": "emails.mp4", "start": 0, "end": 8.7, "captions": true, "caption_y": 1440,
 "effects": [
  {"type": "editorial_ground", "panel_top": 820, "panel_w": 860},
  {"type": "headline", "l1": "50 cold", "l2": "emails.", "tone": "red", "at": "emailed", "l2_at": "50", "y": 250, "size": 112},
  {"type": "big_number", "value": "50", "label": "people emailed", "at": "50", "until": 7.8, "y": 500, "size": 190},
  {"type": "stamp", "text": "0 REPLIES", "at": "no", "x": 540, "y": 720}
]}
```
All effects take `at` and optionally `until` (default: to the end). Normal word captions show unless `captions:false`, `keyword_captions` or `block_captions` is present.

| type | fields |
|---|---|
| `headline` | `l1`, `l2` (italic, coloured), `tone` red=problem / blue=answer, `l2_at` (l2 blurs in), `y`, `size` |
| `kicker` | `text`, `tone` red ("● BREAKING") or blue (mono pale pill), `y` |
| `chapters` | `names[]`, `steps:[{chapter, at}]` (1-based), `y` |
| `status_card` | `title`, `sub`, `status`, `status_end`, `flat_at` (heartbeat flatlines), `counter:{from,to,label,at}`, `y` |
| `code_card` | `tab`, `lines[]` ("✓ " prefix = tick), `hl` token, `line_at[]`, `y` |
| `cursor` | `x`, `y`, `at` (click word), `drop` (pill text) |
| `big_number` | `value` (as spoken, counts up), `label`, `y`, `size` |
| `keyword_captions` | `keys[]` (words or phrases, blue box), `bad[]` (red box), `y` |
| `block_captions` | `name` (a HyperFrames `caption-*` component, table below), `y` (caption centre, default 1400), `size` (font scale, default 1) |
| `strike` | `text`, `at` (line draws), `show_at`, `y` |
| `stamp` | `text`, `x`, `y` (centre) |
| `editorial_ground` | `panel_top`, `panel_w`, `head_top` (source y of the head top, default 480) |
| `blob_ground` | same as editorial_ground, drifting pastel blobs |

## Taste
- Numbers and words on screen must be ones the speaker says. Never invent figures.
- Without a ground, effects sit over footage on a white plate; keep them in y 220-540 (above the head) or move `y`. With a ground the top is free: stack headline, number or card above the panel.
- Keep text out of the top 220 px, bottom 420 px, 100 px at each side. Keep captions under the chin (`caption_y`/`y` about 1400-1450); on a ground move `panel_top`/`panel_w` so the chin ends above them.
- Red = problem, blue = answer. Land each effect on the word that names it.
- Copy the look only: no logo, handle, mascot or end card.

## block_captions (HyperFrames registry caption styles)
`{"type": "block_captions", "name": "caption-highlight", "y": 1400}`. `blocks.py` fetches the component once into `~/.cache/hyperframes-blocks/`, swaps in the clip's filler-free words and times, regenerates its group/keyword tables, converts 1920x1080 to 1080x1920 with an 880 px text width, and mounts it as a nested composition over the footage. It replaces the normal captions. Needs network for the Google Fonts and GSAP CDNs the components load. Renders on `demo/fx/captions/` (sold.mp4):

| name | look |
|---|---|
| `caption-highlight` | white caps, red plate wipes in behind each word as it is said |
| `caption-clip-wipe` | caps wiped in left to right, key words yellow |
| `caption-editorial-emphasis` | left-aligned cream serif lines, key word set huge in italic Playfair |
| `caption-emoji-pop` | bold caps, key words in pink / red / cyan |
| `caption-glitch-rgb` | white caps with RGB-split glitch on each word |
| `caption-gradient-fill` | lowercase, rainbow gradient fills each word as it is said |
| `caption-kinetic-slam` | one huge condensed word at a time slamming in, key words gold |
| `caption-matrix-decode` | green mono letters scramble then decode into each word |
| `caption-neon-accent` | caps, key words in green / red / yellow, slight wiggle |
| `caption-neon-glow` | caps with pink (key) and cyan neon glow |
| `caption-pill-karaoke` | grey-to-dark words on a light pill, karaoke |
| `caption-texture` | condensed caps filled with a moving lava texture |
| `caption-particle-burst` | caps with a confetti burst on key words (text shadow added for light clothes) |
| `caption-weight-shift` | thin lowercase that turns bold per word (shadow added) |
| `caption-parallax-layers` | key word in huge red serif BEHIND the speaker (uses the cut-out), white serif in front |
| `caption-camera-follow` | camera pushes through a pile of content words, one per spoken word (see caveats in the test report) |

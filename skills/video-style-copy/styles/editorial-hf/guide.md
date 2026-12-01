# editorial-hf: calm AI/dev explainer, rendered with HyperFrames

Look 1 of `../REFERENCE-buildarc.md`: warm off-white ground, two-line serif headline (line 2 italic, red =
problem, blue = answer), mono chapter pills, one UI object per scene, a blue cursor, word captions that go
grey -> ink as spoken with blue keywords. No footage, local Kokoro voice, 30-45 s.

## Run

```bash
PY=~/claude-editing-skills/kit/.venv/bin/python        # has faster-whisper + kokoro-onnx
$PY build.py <dir>/video.json            # -> <dir>/out/<name>.mp4 + .sheet.jpg (~1 min for 36 s)
$PY build.py <dir>/video.json --prepare  # composition only, to edit the HTML by hand
```

Each scene is voiced separately (`hyperframes tts`, cached by text), so scene boundaries are exact. Word times
come from faster-whisper matched onto the script; numbers read out ("three hundred thirty-four") are
interpolated. Sounds come from hookcut's sfx folder. Loudness is normalised to -15 LUFS.

## video.json

```json
{"name": "my-video", "voice": "am_michael", "speed": 1.05,
 "chapters": ["THE IDEA", "THE VOICE", "RESULTS"],
 "scenes": [
  {"pill": "NEW", "head": ["Timelines are", "*optional.*"], "tone": "red",
   "say": "Timelines are optional now. Your AI can edit video with a web page.", "keys": ["web", "page."],
   "visual": {"type": "dark_card", "title": "Timeline editor", "sub": "drag · trim · export",
              "status": "MANUAL", "label": "clips on a timeline", "fail_at": "optional"}},
  {"chapter": 1, "head": ["A video is", "*a web page.*"], "say": "...", "keys": ["MP4."],
   "visual": {"type": "diagram", "nodes": ["HTML", "Chrome", "MP4"], "node_at": ["HTML", "Chrome", "MP4."],
              "cursor": [560, 930, "every"], "drop": "→ every frame"}}
 ]}
```

- Scene: `say` (narration, 1-2 sentences of 6-14 words), `head` [line 1, `*italic line 2*`], `tone` red|blue,
  `pill` (red kicker before chapter 1) or `chapter` (1-based), `keys` (caption words in blue, as written in `say`),
  `visual` (optional). Anchors (`at`, `node_at`, `type_at`, `pick_at`, `fail_at`, cursor word) are words from
  that scene's `say` (first match) or seconds into the scene.
- Visuals: `dark_card` (app tile, title, mono sub, status pill, timeline bars, `fail_at` greys it out),
  `diagram` (2-3 nodes joined by blue lines, `tags` [[text, word]]), `code` (white card, `tab`, `lines` typed one
  by one, `✓` lines get blue ticks, `hl` token boxed), `tiles` (grid of [glyph, label], `pick` index outlined
  on `pick_at` with an automatic cursor), `steps` (checklist [[label, word]] with a filling progress bar),
  `number` (`value` with `*italic*`, mono `label`).
- Any visual can take `"cursor": [x, y, word]` and `"drop": "→ text"` (a blue pill under the click).
- Voices: am_michael (calm male, default), am_adam, bm_george, af_heart, af_nova, bf_emma (`hyperframes tts --list`).

## Taste

One object per scene; headline line 2 lands on its word; 4-7 scenes; the last scene is a one-line reframe with
no visual. Text stays out of the top 220 px and below 1500 px. Every fact and number comes from a checked
source. No logos, handles or end cards copied from the reference; a follow card only with the user's own handle.

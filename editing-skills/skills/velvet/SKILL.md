---
name: velvet
description: Edits a talking-head clip into a velvet studio reel. The speaker is cut out onto a deep red (or deep blue) studio backdrop with a soft light spot and a lens flare. A tall glass phone frame with one big word scales in around the head, small glass cards and gold orb chips pop in on numbers and key words, a neon line chart takes over the frame on a "down" or "up" word, and an optional warm plate shows a round photo with glass labels orbiting it. Bold white captions set key words in a gold serif italic. Use when the user runs /velvet or asks for "a dark studio background with glass cards and gold chips" on a 9:16 clip.
---

# /velvet

```
┌──────────────────────┐
│ ✦ flare              │  red studio, light spot behind the head
│  ╭──────────────╮    │
│  │ there's like │✔   │  glass phone frame, lead line + big word
│  │   another    │    │
│  │   ╭head╮     │    │
│ ↗│   ╰────╯  ◉ 800TH │  glass card, gold orb chip
│  ╰───speaker───╯     │
│  bold *gold* captions│  y ~1380
└──────────────────────┘
 plates (speaker hidden): neon chart on near-black, or a beige plate with a round photo + orbiting pills
```

## First use
This skill's folder is the "Base directory" Claude Code shows when it loads it. Resolve the kit from it (works through symlinks), and set up once:
```bash
SKILL_DIR="<base directory of this skill>"   # the path Claude Code printed as "Base directory for this skill"
KIT=$(python3 -c 'import os,sys;print(os.path.realpath(os.path.join(sys.argv[1],"..","..","kit")))' "$SKILL_DIR")
PY="$KIT/.venv/bin/python"; [ -x "$PY" ] || bash "$KIT/setup.sh" --cutout
```
`GROQ_API_KEY` must be set to transcribe (free at console.groq.com). Needs ffmpeg and Node.

## Steps
1. **Clip.** Use the 9:16 clip the user gave (any size; it is cropped to 1080x1920). Ask for it only if none was given.
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints every word with its time. Pick a stretch of 8 to 15 seconds made of whole sentences: `start` is the first word's time, `end` is the last sentence's `[ends …]`. Note one strong word for the phone, any number said, and a word that sounds like "down" or "up" for the chart.
3. **Framing.** `"$PY" "$KIT/reel.py" frame <video> <a time in the stretch> frame.jpg`, then look at it. Read the y of the eyes (`eye_y`) and the x of the face centre (`face_x`). The speaker is scaled to 66% and moved so the eyes sit at y 900 and the face at the centre.
4. **Spec.** Write `<clip name>.velvet.json` next to the clip (fields below). Paths are relative to the spec file. Every time is seconds from `start` or a spoken word (`"viral"`, `"viral#2"` for its second time, `"viral+0.2"`).
5. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>`. It cuts the stretch, cuts the speaker out (about 0.5 s per frame), renders with HyperFrames and writes `<out>.sheet.jpg`. The sheet tints the Instagram zones red, so the sides and bottom of every thumbnail look tinted; that is normal.
6. **Check.** Look at the sheet and at a few frames from ffmpeg. Fix the spec and rebuild if:
   - the phone text collides with the hair (lower `eye_to` or raise `scale`), or the phone is off the face (`face_x`)
   - a caption shows a word from outside the stretch (move `start` or `end` to sentence edges)
   - the speaker's shoulders end in a visible vertical edge (lower `scale`)
7. **Hand over** the mp4 path and say in one line what each graphic shows.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 10.86, "end": 22.86, "out": "my-clip.velvet.mp4",
  "color": "red", "eye_y": 700, "face_x": 640,
  "keys": ["massively", "solve"],
  "phone": {"lead": "massively", "word": "complex", "at": "complex", "until": "didn't"},
  "chips": [{"label": "PCI", "at": "PCI"}],
  "cards": [{"icon": "up", "label": "standards", "at": "standards"}],
  "chart": {"dir": "down", "at": "want", "dur": 1.3, "label": "deal with it"},
  "plate": {"image": "photo.jpg", "title": "any good *startup*", "at": "like", "until": "of#2",
            "labels": [{"text": "Startup", "at": "good"}, {"text": "Solve it"}]}
}
```
- `color`: `red` (default) or `blue` (deep navy studio).
- `eye_y` / `face_x`: where the eyes and the face centre are in the source frame (defaults 700 / 540). Optional `scale` (0.66), `eye_to` (900).
- `keys`: caption words set in the gold serif italic. The phone word is added automatically.
- `phone`: `word` + `at` is the word shown big, `lead` is the small line above it (if it is said in the clip, the phone appears when the lead is said; otherwise one word before `word`), `until` is the word it goes away on (default 1.7 s after `word`). Leave it out to get the longest non-filler word; `"phone": false` turns it off.
- `chips`: gold orb chips with an uppercase label, popping at `at` for `dur` seconds (1.3). If left out, one chip lands on the first number said.
- `cards`: glass cards that fly in from the side. `icon` is `up` or `down`, `label` is one or two words, `dur` defaults to 1.4.
- `chart`: the speaker disappears, the backdrop goes near black and a glowing line draws across. `dir` is `down` (red) or `up` (green), `dur` 1.4, optional `label` on the arrow card.
- `plate`: a full-screen warm plate with a round `image`, a `title` (`*word*` in orange serif italic) and up to 6 `labels` that pop in and orbit. `until` ends it. The speaker is hidden while it shows.

## Taste
- One phone, one or two chips, one or two cards, and at most one full-screen plate (chart or photo) per 12 seconds. The backdrop and captions carry the rest.
- Land every graphic on the word that names it. Nothing appears before it is said.
- Chart only on a word that really means down or up. The photo plate needs the user's own image; never use a picture that implies something the speaker did not say.
- Chip labels and card labels must be words or numbers from the clip. Never invent figures.
- Captions stay at y ~1380 and above the bottom 420 px zone; the phone, cards and chips stay inside the side margins.

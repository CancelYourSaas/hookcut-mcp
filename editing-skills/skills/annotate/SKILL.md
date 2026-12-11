---
name: annotate
description: Edits a talking-head clip into a paper-board reel with hand-made marks. The whole frame is a warm off-white paper board; the speaker plays inside a tilted photo card that springs between positions, and big bold text builds word by word as it is said, with key words in an orange serif, a yellow highlighter swipe, a hand-drawn circle or a hand-drawn underline. No full-frame footage. Use when the user runs /annotate or asks for a clean editorial "cards on paper" look, text-led, with the speaker in a small photo card.
---

# /annotate

```
┌──────────────────────┐
│ small grey lead      │
│ BIG BOLD TEXT   ╭───╮│  text left, card right (tilted, drop shadow)
│ builds as said  │ ◔ ││  next phrase: card slides to another spot,
│ with a ◯ circle ╰───╯│  or low in a corner under wide text,
│ ▁▁ highlight, serif  │  or gone for a text-only phrase
└──────────────────────┘  paper board, faint grain, soft vignette
```

## First use
This skill's folder is the "Base directory" Claude Code shows when it loads it. Resolve the kit from it (works through symlinks), and set up once:
```bash
SKILL_DIR="<base directory of this skill>"   # the path Claude Code printed as "Base directory for this skill"
KIT=$(python3 -c 'import os,sys;print(os.path.realpath(os.path.join(sys.argv[1],"..","..","kit")))' "$SKILL_DIR")
PY="$KIT/.venv/bin/python"; [ -x "$PY" ] || bash "$KIT/setup.sh"
```
`GROQ_API_KEY` must be set to transcribe (free at console.groq.com). Needs ffmpeg and Node. This skill does not need the speaker cut-out.

## Steps
1. **Clip.** Use the 9:16 clip the user gave (any size; it is cropped to 1080x1920). Ask for it only if none was given.
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints one sentence per line with `[ends …]`. Pick a stretch of 8 to 15 seconds made of whole sentences: `start` is the first word's time, `end` the last sentence's `[ends …]` (source seconds).
3. **Eye line.** `"$PY" "$KIT/reel.py" frame <video> <a time in the stretch> frame.jpg`, look at it and read the y of the eyes (`eye_y`, about 700 to 800). The card shows a 4:5 crop with the eyes at 45% of its height.
4. **Spec.** Write `<clip name>.annotate.json` next to the clip (fields below). Paths are relative to the spec file. The minimum spec is `video`, `start`, `end`: it splits the transcript into phrases, alternates the layouts and sets one serif key word per phrase. Add `marks` for the words that matter.
5. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>` (about 1 minute, no cut-out). It writes the mp4 and `<out>.sheet.jpg`.
6. **Check.** Look at the sheet and a few frames. Red is what Instagram covers. Fix and rebuild if:
   - text is small or breaks into 5 or more lines (shorten phrases with `phrases`, or pick a `low-*` layout)
   - a mark sits on the last word of a phrase and the phrase leaves before it is drawn (the build holds the phrase 0.3 s, so keep marks off one-word-before-the-pause when you can)
   - the face is cropped badly (move `eye_y`, or set `zoom` above 1 for a closer crop)
7. **Hand over** the mp4 path and say in one line which words carry marks.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 4.9, "end": 15.7, "out": "my-clip.annotate.mp4",
  "eye_y": 740,
  "marks": [{"word": "hard", "type": "highlight"}, {"word": "AI", "type": "circle"},
            {"word": "end", "type": "underline"}, {"word": "hugging", "type": "serif"}],
  "leads": {"pitch": "The pitch"},
  "phrases": ["And what", {"at": "I could", "layout": "left"}, "And so"],
  "layouts": ["right", "low-left", "left", "low-right", "none"]
}
```
- `marks`: `type` is `serif` (orange Instrument Serif italic), `highlight` (yellow swipe behind the word), `circle` (hand-drawn orange ring) or `underline` (wavy red stroke). Applies every time the word is said. A phrase with no marked word gets its longest meaningful word in the serif.
- `leads`: `{"word": "small grey line"}`. The line appears above the phrase at the moment the word is said. Text you write here is yours: do not put claims or numbers in it that the speaker did not say.
- `phrases`: optional. Each entry (a word anchor, or `{"at": word, "layout": name}`) starts a phrase that runs to the next entry. Default: sentences, split to at most 9 words at commas and linking words, one or two word phrases joined to a neighbour.
- `layouts`: cycle used for phrases without their own `layout`: `right` (text left, card right), `left`, `low-right` and `low-left` (wide text on top, smaller card low in a corner), `none` (text only, bigger). A side layout whose text would get small turns into its `low-*` twin, and the same layout never comes twice in a row.
- `eye_y`, `zoom`: the card crop (see Steps).

## Taste
- Marks are seasoning: 3 or 4 in a reel, on the words the speaker leans on. One highlight, one circle, one underline and a few serifs is plenty.
- Short phrases read best (3 to 7 words, 2 to 4 lines). Break the transcript with `phrases` at the thoughts, not at the sentences, if the speaker runs long.
- Use `none` rarely, on a punch line, so the card's return feels like an event.
- The text is always the speaker's own words; nothing appears before it is said.

---
name: ribbon
description: Edits a talking-head clip into a dark, glowing product-UI reel. The footage is darkened with a vignette, a translucent glass ribbon sweeps behind the speaker among bokeh orbs, frosted UI cards (a note with a checklist, a numbered stack, a button with a cursor, a toggle) pop up around the head on key words, a white chip carries the running phrase and key words land as big sans plus serif-italic lines, with short full-screen accent plates between. Use when the user runs /ribbon or asks for a "violet glass ribbon behind me", "dark moody UI cards" or a glowing SaaS-product look on a 9:16 clip.
---

# /ribbon

```
┌──────────────────────┐
│ ╭─note────╮     (o)  │  frosted cards peek around the head (behind the cutout)
│ │ Every day│  ~~~~   │  glass ribbon + bokeh orbs sweep BEHIND the speaker
│ │ ✓ coffee │ ( head )│
│ ╰──────────╯ ~~~~    │
│     [ chip phrase ]  │  white pill, the running words
│    a weak  ritual    │  sans + serif italic key word
└──────────────────────┘
 plate (1-2 s): accent stripes + rings, one stack / button card centred
```

## First use
This skill's folder is the "Base directory" Claude Code shows when it loads it.
```bash
SKILL_DIR="<base directory of this skill>"   # the path Claude Code printed as "Base directory for this skill"
KIT=$(python3 -c 'import os,sys;print(os.path.realpath(os.path.join(sys.argv[1],"..","..","kit")))' "$SKILL_DIR")
PY="$KIT/.venv/bin/python"; [ -x "$PY" ] || bash "$KIT/setup.sh" --cutout
```
`GROQ_API_KEY` must be set to transcribe. Needs ffmpeg and Node.

## Steps
1. **Clip.** The user's 9:16 talking head, one person, waist up. The cutout needs a clear speaker.
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints one sentence per line with `[ends …]`. Pick 10 to 14 seconds of whole sentences: `start` is the first word's time, `end` the last `[ends …]`.
3. **Framing.** `"$PY" "$KIT/reel.py" frame <video> <t> frame.jpg` and look. Cards sit BEHIND the speaker, so they only show where the head is not. Tight framing leaves little room: give a card `"front": true`, or move it with `slot` / `left` / `right` / `top`. The chip sits at `chip_top` (1215) and the big line at `big_top` (1330): both should be under the chin.
4. **Spec.** Write `<clip>.ribbon.json` (below). Paths are relative to the spec file. Times are seconds from `start` or spoken words (`"stored"`, `"day#2"`, `"PCI+0.2"`).
5. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>`. The cutout takes about 0.5 s per frame the first time, then it is cached; the render takes a few minutes.
6. **Check.** Look at `<out>.sheet.jpg` (red = Instagram zones, which only the plates and the background may enter):
   - a card hidden behind the head: set `front` or move it
   - the chip or big line covers the mouth: change `chip_top` / `big_top`
   - a plate lingers or hides a key moment: shorten `dur`
7. **Hand over** the mp4 path.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 2.34, "end": 14.12, "out": "my-clip.ribbon.mp4",
  "color": "violet",
  "keys": ["this *problem*", "around the *world*", "credit *card data*"],
  "cards": [
    {"type": "note", "title": "Credit *card*", "at": "stored", "until": "comply", "items": ["credit card", "reservations"]},
    {"type": "toggle", "label": "PCI compliance", "at": "comply", "flip_at": "PCI", "front": true, "right": 40, "top": 270}
  ],
  "plates": [
    {"type": "button", "text": "OpenTable", "at": 0.0, "dur": 1.6},
    {"type": "stack", "items": ["restaurants", "credit card data", "PCI"], "at": "restaurants", "dur": 1.9}
  ]
}
```
Only `video`, `start` and `end` are required. With nothing else you get the graded footage, ribbon, orbs, chip captions, big lines on up to four words picked from the transcript, and one note card built from those words.
- `color`: `violet` (default `#A57BFF`), `lime` (`#C6F36B`), `blue`, `pink`, or any `#rrggbb`.
- `keys`: the big lines. `"credit"` or `"card data"` (a lone word borrows the word before it), `"a weak *ritual*"` (the `*word*` is set in serif italic and appears as it is said), `"day#2"` (second time said), or `{"text": "...", "at": "word"}`.
- `cards`: pop up around the head, from `at` until `until` (default 3.6 s for a note, 2.6 s otherwise). `type` is one of:
  - `note`: `title` (`*italic*` word) plus `items`, a checklist whose rows appear when said and tick 0.35 s later. An item is a string (matched to the word spoken after `at`) or `{"text", "at"}`.
  - `toggle`: a switch that flips from green to red with a cross at `flip_at`; optional `label`.
  - `stack`: up to 3 numbered cards, `items` are their labels.
  - `button`: `text`; a cursor arrow moves in and clicks.
  - Placement: `slot` (`tl`, `tr`, `ml`, `mr`), or `left` / `right` / `top` (px) and `rot`; `front: true` puts it over the speaker.
- `plates`: full-screen accent plates with one `stack` or `button` card, `at` and `dur` (default 1.7 s).
- `chip_top`, `big_top`: caption heights.

## Taste
- Two or three card kinds in a 12 s clip, and at most two plates. The ribbon and the grade carry the look.
- Land each card on the word that names it; its text comes from the transcript or the user, never invented numbers.
- Plates are a beat, 1 to 2 s, and only on a moment worth a pause (a product, a list). They hide the speaker, so do not stack them.
- Keep key lines to 2 to 3 words, one italic word each.

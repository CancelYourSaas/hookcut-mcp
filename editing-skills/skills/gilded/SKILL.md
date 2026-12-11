---
name: gilded
description: Edits a talking-head clip into a dark, warm, cinematic gold reel. A giant condensed gold word sits BEHIND the speaker's head over a faint radar dial (an optional gauge needle sweeps on a word), karaoke captions run on the chest, key phrases flip to a big serif italic line, full-screen gold plates build a message line by line, and a burst of confetti can land on a word. Use when the user runs /gilded or asks for "a big gold word behind me", "dark cinematic captions" or a premium dark look on a 9:16 clip.
---

# /gilded

```
┌──────────────────────┐
│   ◌ radar dial ◌     │  thin rings + rotating sweep, low opacity, on a dark gradient
│    NUMBER ONE        │  giant condensed gold word, BEHIND the head, swaps on chosen words
│      ╭──head──╮      │  (footage is shrunk a little so the word has room above the hair)
│      ╰────────╯      │
│  SALES RECORDS IN    │  karaoke caption: each word dim -> white as spoken
│    number one        │  key phrase: big serif italic
└──────────────────────┘
 plate (1.5-3 s): dark gold glow + dot grid, small lead, big gold lines building, chip with star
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
1. **Clip.** The user's 9:16 talking head. The cutout works best on one person, waist up, on a plain background.
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints one sentence per line with `[ends ...]`. Pick 10 to 14 seconds of whole sentences that carry a story or an argument: `start` is the first word's time, `end` is the last `[ends ...]`.
3. **Head.** `"$PY" "$KIT/reel.py" frame <video> <t> frame.jpg`, look at it and read the y of the top of the hair on the red ruler. That is `head_top`. If it is above about 450, the footage is shrunk so the word fits above the head (clamped at 78 %, the sides fade into a blurred copy of the footage). If the head is already low, leave `head_top` out.
4. **Spec.** Write `<clip>.gilded.json` (below). Paths are relative to the spec file. Times are seconds from `start` or spoken words (`"records"`, `"number#2"`, `"verizon+0.2"`).
5. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>`. The cutout takes about 0.1 s per frame.
6. **Check.** Look at `<out>.sheet.jpg` and a few frames:
   - the word is fully inside the frame, its bottom just touches the hair, and it is legible
   - captions sit under the chin and are readable (move `caption_top`)
   - plates and confetti don't fire on a filler word
   - nothing sits in the red zones (the plate and the dark top are full-bleed and exempt)
7. **Hand over** the mp4 path.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 43.55, "end": 54.4, "out": "my-clip.gilded.mp4",
  "head_top": 170, "caption_top": 1385,
  "words": ["despite", "people", {"text": "NUMBER ONE", "at": "number"}, "records"],
  "keys": ["number one", "part time"],
  "gauge": {"at": "records", "to": 42},
  "plates": [{"lead": "PEOPLE BOUGHT IT BECAUSE", "lines": ["A UNIQUE", "PITCH"], "chip": "sales",
              "at": "because", "dur": 2.2, "lines_at": ["unique", "pitch"]}],
  "confetti_at": "records"
}
```
- `head_top`: y of the top of the hair in the source frame (see step 3). `shrink` (0.78 to 1) overrides the computed value, `head_target` (default 560) is where the hair top should land.
- `words`: the giant behind-head words, each shown from its `at` until the next one (vertical slide and mask). A bare string is both the anchor and the text (uppercased); `{"text", "at"}` shows other text. Left out, the skill picks one heavy word per clause, at least 1.4 s apart.
- `keys`: phrases said in the clip. While one is said, the caption becomes a big serif italic line.
- `plates`: full-screen cards. `at` is the word it starts on, `dur` its length (1.5 to 3 s), `lead` the small caps line, `lines` the gold lines (they land on `lines_at` words, or one after another), `chip` a small pill with a star (`chip_at` optional).
- `gauge`: `{"at", "until", "from", "to"}` (degrees, 0 is straight up). An arc with ticks fades in over the head and the needle sweeps on `at`.
- `confetti_at`: a burst of small gold flakes from behind the head on that word.
- Smaller knobs: `word_size` (290), `word_baseline` (y of the word's baseline), `caption_top` (1370).

## Taste
- The giant word is the beat, not the sentence: 1 or 2 words, a noun or the number. Change it at most every 1.4 s.
- One plate per clip, on the line that makes the point. It covers the speaker, so keep it to 2 to 3 s.
- Gauge and confetti are accents for the climax: use them once, on the same word if you use both.
- Text comes from the spec or the transcript. Never invent numbers or claims in a plate or a chip.

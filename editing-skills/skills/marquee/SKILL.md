---
name: marquee
description: Edits a talking-head clip so one key word of every phrase is set enormous in an accent colour BEHIND the speaker's head, with the phrase's lead-in words typed small above it and the remaining words small and low on the body. Giant words enter with a motion blur and a whip-blur cuts between some phrases. Use when the user runs /marquee or asks for "a giant word behind me", "big text behind the head" or the "one huge word per phrase" look on a 9:16 clip.
---

# /marquee

```
┌──────────────────────┐
│                      │
│   Starting an online │  lead-in: small, white, typed word by word
│  ███ store ███       │  ONE giant word (200-260 px, accent colour + glow)
│     ╭─head─╮  ← covers part of the word: base video, word, speaker cutout
│     │      │          │
│ ╰──────────╯         │
│       over my        │  other words: small, white, low on the body
└──────────────────────┘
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
1. **Clip.** The user's 9:16 talking head. It needs headroom: the word sits just above the head. If the head touches the top of the frame, set `shrink` (below).
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints one sentence per line with `[ends …]`. Pick 8 to 15 seconds of whole sentences: `start` is the first word's time, `end` the last sentence's `[ends …]`.
3. **Spec.** Write `<clip name>.marquee.json` (below). The minimum is `video`, `start` and `end`: the giant words are picked for you. Paths are relative to the spec file; times are seconds from `start` or spoken words.
4. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>`. It cuts the stretch, cuts the speaker out (about 0.1 s per frame), measures where the head is, renders with HyperFrames and writes `<out>.sheet.jpg`.
5. **Check.** Look at the sheet and at a few frames (`ffmpeg -ss T -i out.mp4 -frames:v 1 f.png`). Rebuild if:
   - a giant word is unreadable (the head hides it): use `word_y` to lift it, or `head_top`, or a shorter word
   - a word is the wrong pick: set `phrases` yourself
   - anything sits in the red zones (top 220 px, bottom 420 px, 100 px at the sides)
6. **Hand over** the mp4 path.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 47.4, "end": 59.5, "out": "my-clip.marquee.mp4",
  "color": "lime",
  "phrases": [
    {"word": "store", "lead": "Starting an online", "at": "store"},
    {"word": "Shopify", "lead": "until I tried", "at": "shopify", "end": "tried+2"}
  ],
  "whip": true
}
```
- `color`: `lime` (default, #D4FF3A), `blue`, `gold`, `orange`, `red`, `sage`, or any `"#RRGGBB"`.
- `phrases` (optional): `word` is the giant word as shown, `at` the spoken word it lands on (default: `word`), `lead` the words typed above it. The lead is matched to the words said right before `at` and typed as they are spoken, so it must be those words. `end` (optional) is when the word leaves; by default when the next phrase starts, at most 3 s.
- Without `phrases`: at most one giant word per 1.8 s (a phrase that would start sooner is skipped, its words run as small low words). The transcript is cut by sentence (a sentence of more than 7 words is split into balanced parts). The longest meaningful word of each chunk (stopwords skipped, numbers count) becomes the giant word and up to 3 words before it the lead.
- Every word that is neither a lead nor a giant word shows small and white at y 1380, one or two at a time.
- `whip`: `true` (a whip-blur at every second phrase change), `false`, or a list of phrase indexes (0-based) to whip before.
- `shrink` (default 1): below 1 the speaker is scaled down, anchored bottom-centre, its edges feathered into a blurred, enlarged copy of the clip that fills the frame, which leaves room above the head for the word. Use 0.65 to 0.8 when the head touches the top of the frame (a tight crop).
- Placement, measured from the cutout unless set: `head_top` (y of the top of the head), `word_y` (centre of the giant word), `word_x` (centre, kept within 380 to 700), `size` (largest font size, 250; shorter words use it, long ones shrink to fit 940 px).

## Taste
- The giant word is ONE word. Pick the one that carries the meaning: a noun, a verb, a number. Not "that" or "really".
- Keep the accent to one colour. Lime on dark or neutral footage, gold on cool footage; avoid a colour that matches the wall behind the speaker.
- The head is meant to cover part of the word, not all of it. With a tight crop the head fills the width and hides the word: set `shrink` (0.65 to 0.8) or use footage where the head sits lower in the frame.
- Never invent text. Every word shown, big or small, is a word the speaker says, at the moment they say it.
- Fewer, stronger giant words beat one on every phrase: give `phrases` for 4 to 6 key words and let the rest run as small words.

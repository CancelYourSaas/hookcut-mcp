---
name: steel
description: Edits a talking-head clip into a premium dark and metallic reel. Footage stays full frame with chest captions (a small caps line plus a big serif italic key word), huge silver words sit BEHIND the speaker's head over a dotted globe, full-screen ribbed charcoal plates cut in on chosen phrases, and a gauge arc and a 3-step progress card land on key words, with a quick zoom blur into and out of each plate. Use when the user runs /steel or asks for "a word behind my head", "metallic text", "plates and charts" or a premium editorial look on a 9:16 clip.
---

# /steel

```
┌──────────────────────┐
│    ╭ gauge arc ╮     │  gauge sweeps over the head on a word
│   U N I Q U E        │  huge silver word BEHIND the head (over a dotted globe)
│       ( head )       │
│      YOU'RE NOT      │  small caps lead line
│    procrastinating   │  big serif italic key word
│ ╭─●────●────○──────╮ │  3-step progress card (optional)
└──────────────────────┘
 plate (1-3 s cut-away):  ribbed charcoal + one diagonal light band
   SUDDENLY / YOU'RE HUNGRY, tilted glass pills drift in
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
1. **Clip.** The user's 9:16 talking head, one person on a plain-ish background (the cutout needs it).
2. **Words.** `"$PY" "$KIT/reel.py" words <video>` prints one sentence per line with `[ends ...]`. Times are local to `--start` (default 0), so add the start back when you copy them. Pick 10 to 14 seconds of whole sentences that carry one idea. `start` is the first word's time, `end` is a sentence's `[ends ...]`.
3. **Head line.** `"$PY" "$KIT/reel.py" frame <video> <t> frame.jpg` and look. The behind-the-head word sits at `head_y` (250 by default: top of the forehead and hair). Move it so the word peeks out around the head. Captions sit at `cap_top` (1220), which must be under the chin.
4. **Spec.** Write `<clip>.steel.json` (below). Paths are relative to the spec file. A time is seconds from `start` or a spoken word (`"unique"`, `"unique#2"`, `"unique+0.2"`).
5. **Build.** `"$PY" "$SKILL_DIR/build.py" <spec.json>`. The cutout takes about 0.2 s per frame and the render several minutes: the blur transitions are heavy.
6. **Check.** Look at `<out>.sheet.jpg` and a few frames. The behind word is readable around the head, captions clear the mouth, plates and gauge are not stuck on, nothing sits in the red zones.
7. **Hand over** the mp4 path.

## Spec
```json
{
  "video": "my-clip.mp4", "start": 43.55, "end": 57.5, "out": "my-clip.steel.mp4",
  "tint": "silver",
  "keys": ["unique", "honesty"],
  "behind": [{"word": "UNIQUE", "at": "unique", "dur": 1.2}],
  "plates": [{"lead": "I BROKE ALL THEIR", "text": "SALES RECORDS", "at": "records", "dur": 1.7, "pills": ["Part time"]}],
  "gauge": {"at": "number", "dur": 1.4},
  "steps": {"labels": ["Honesty", "Transparency", "Good support"], "at": "formula", "times": ["honesty", "transparency", "good"]}
}
```
Only `video`, `start` and `end` are required. Left out, the skill picks the strongest word (longest content word, numbers first) for one behind-the-head word, the next strongest for one plate (lead = the three words before it) and three serif key words.
- `tint`: `silver` or `gold` (warm plates and gold metal).
- `keys`: caption words set in the serif italic under the lead line. Every time the word is said.
- `behind`: `word` is the text, `at` the time (default the word itself), `dur` seconds (1.3), `y` top in px, `globe` false to drop the dotted sphere.
- `plates`: `lead` small caps line, `text` the big word or phrase (two lines when long), `at`, `dur` (1.7), `text_at` (when the big text lands, `at`+0.3), `pills` up to 2 glass labels.
- `gauge`: `at`, `dur` (1.6), `y` the centre of the arc (720). Sweeps behind the head.
- `steps`: `labels` (up to 3), `at` the card appears, `times` when each node lights (default 0.7 s apart), `dur` (until the end). While the card shows, key words drop to plain lead captions so nothing overlaps.
- `head_y`, `cap_top`: framing.

## Taste
- Metal words are one or two words, and they must be words the speaker says. Plates echo the transcript too; never invent numbers or claims.
- 1 to 2 behind words, 1 to 2 plates, one gauge or steps card is plenty for 12 seconds. Space them out.
- Plates land on the word, not before. Keep each 1.4 to 2 s.
- Step labels and pill text come from what is said or from the user.

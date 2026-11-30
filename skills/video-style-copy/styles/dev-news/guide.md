# dev-news

Fast AI and dev news shorts (20 to 45 s) in the look of the buildarc news
shorts: near-white ground with drifting pastel blobs, big UPPERCASE captions with
solid blue keyword boxes, one picture at a time, counting numbers.

Settings: `shorts` 1080x1920, free voice `am_fenrir`, pace 1.12, music 0.3,
no watermark, `"captions": false`, `"camera": "still"`. Explainroo's own bold
captions can't draw boxes, so `captions(s)` draws them, from the *stars* in
`script.md`. Don't turn on `captions` in video.json.

## Write a short
1. `script.md`: hook scene first, `{lead=0}`. Say who did what in the first
   line. 3 to 5 scenes (hook, proof, catch, end), 6 to 14 words a sentence.
   Put `*stars*` on one or two keyword words a sentence: they get the blue
   box. Numbers turn blue by themselves. Spell hard names `{Name|say it}`.
2. `scenes.js`: every scene starts with `backdrop(s)`, ends with `captions(s)`.
   Something new at least every 1.5 s, on a `[#marker]` or word. A thing that
   stays into the next scene is drawn again with `at: -1`.
3. `voice`, `check` (no warnings), `still`, `sheet`, `render`, `verify`.

## Helpers (format.js, import what you use)
All take `s` first, `at`/`out` as words, markers or seconds, `y` as the
centre in pixels, `x` optional (default centred).
- `area(s)`: `{ top, bottom, h, cx, w, at(f) }`, the picture area above the
  captions. Place with `y: a.at(0.3)` (0 top, 1 bottom). Don't draw below it.
- `backdrop(s, { camera })`: the ground and blobs. Call first. `camera` is a
  key list, like `punch(s, '#num')`.
- `punch(s, at, { zoom })`: quick push-in and back. Join: `[...punch(s,'a'), ...punch(s,'b')]`, 1.5 s apart.
- `captions(s, { red: ['crashes'] })`: words in `red` get a red box (bad news),
  any other starred words blue. `red` lists words, not stars.
- `logo(s, name, { icon | image, color, size, label })`: white tile. `icon` is
  a Lucide name, `image` a brand file in `assets/`. No icon: wordmark.
- `kicker(s, 'Just open-sourced', {})`: blue mono pill with a dot.
- `label(s, 'Benchmark name', {})`: grey letter-spaced mono label.
- `bigNumber(s, 98, { suffix: '%', label, decimals, prefix, from, dur, color })`
- `screenCard(s, { title, subtitle, rows: [{ label, value, bar, check }], highlight: i, highlightAt, rowH, w })`
  or `screenCard(s, { image: 'assets/shot.png' })` for a screenshot.
- `leaderboard(s, { title, subtitle, rows: [{ name, value }], highlight: 0, unit })`
- `phone(s, { title, apps: [{ name, color, tag }], highlight, h })`
- `stamp(s, 'SELF-\nREPORTED', { x, y, rotate })`: red, slams down.
- `strike(s, 'MANUAL\nTESTING', { at, strikeAt })`: red line on `strikeAt`.
- `followCard(s, { name, handle, text, tapAt })`: closing card for the user's
  own channel. Leave `name` and `handle` empty unless the user gave them;
  never invent one. Default text "Follow for more AI dev news".
Each returns its box `{ x, y, w, h, left, right, top, bottom }`.

## Rules
- Captions sit at 62% of the height. Pictures stay in `area(s)`. Leave
  `s.safe` alone: its bottom is the caption zone.
- Never reuse another channel's logo, name, end card or pixels.
- One screen holds the card or the number or the phone, not all three,
  unless the first leaves room. Max 6 rows in a card.
- Colors: blue `#1b6fe7`, red `#e03131`, ink `#0e1220`; `colors` is exported.

# dev-editorial

Calm AI/dev-news short (20-60 s, `shorts` 1080x1920). Warm ground, serif
headlines, one UI object at a time, a blue arrow cursor, captions below. Red =
the problem, blue = the answer. Look: `dev-editorial-look.json` (extends
`editorial`). Never copy a real channel's logo, mascot or handle.

## Rules
- Frame 0 shows the hook headline and the main object: give them `at: -1`.
  First scene `{lead=0}`. Something changes at least every 2 s.
- Every scene starts with `ground(s)`: still camera, ground, captions.
  Captions are drawn by it (`captions` is `false` in video.json): Inter
  bold 56 px, word by word, upcoming words grey, `*stars*` and numbers blue.
  `ground(s, { captionSize })` changes the size.
- Headline changes: call `headline` again at the cue where the old one leaves
  (`out`). Cue on words or `#markers`, never fixed seconds.
- Script: short sentences, `*star*` one keyword each. Keep on-screen words
  short, the captions already carry the sentence.
- Keep the object in the middle zone (`lay(s).zoneTop`, about 410 px under
  the safe top, down to `s.safe.bottom`).

## Helpers (format.js)
- `headline(s, l1, l2, {tone:'bad'|'good', at, at2, out, out2, size})`: l1 roman,
  l2 italic red/blue, each blurs in on its own cue (`at2`).
- `kicker(s, 'BREAKING', {at, out, tone})`: red pill. Opening scene only.
- `chapters(s, n, labels, {at, out})`: row, chapter n black pill, others circles.
- `darkCard(s, {title, subtitle, icon, status, tone, chart:'flatline'|'rise',
  flatAt, chartAt, number:{from,to,label,at}, at, out, h})`: dark card, glowing
  line, counting serif number. Returns its box.
- `codeCard(s, {lines:[{text,at,tick}], label, highlight:{line,token,at},
  at, out})`: white card, mono lines typed on cue, ticks, blue token, tab.
- `nodes(s, [{id,label,icon,x,y,at}], [{from,to,at}], {out})`: white nodes,
  thin blue links. x,y are 0-1 fractions of the zone.
- `bigNumber(s, '2,500+', 'endpoints', {tone, at, at2, out})`: serif pair.
- `logoTiles(s, [{icon,label}], {at, stagger, out})`: tilted white tiles with
  a Lucide icon. Use `s.image` for real logos you may use.
- `cursor(s, [{at,x,y},{at,x,y,dur},{at,click:true}], {out})`: blue arrow,
  eased glides, click pulse and ripple. Call it last.
- `tag(s, '→ replacing it?', {x, y, at, out})`: blue pill, white mono text.
- `followCard(s, {name, handle, line1, line2, at, at2})`: closing card for
  YOUR channel, "Follow for more" / italic "AI dev news". Name and handle
  go in the call (video.json brand cannot hold them); empty means no row.
  `brand.logo` in video.json replaces the bell tile.
- `lay(s)`: positions (`left right cx zoneTop zoneH kickerY y1 y2 capY`).

## Check
`voice`, `check` (fix warnings; small-label hints are a deliberate style),
`still`, `sheet`, `render`, `verify`. Change the voice (`voice`, e.g.
`am_adam`) or music (`music.volume`) in video.json.

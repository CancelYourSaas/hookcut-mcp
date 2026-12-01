---
name: hookcut-effects
description: Add influencer-style video effects and sound design to hookcut-mcp clips - zooms, punch-ins, jump-cut zooms, flash and glitch on key words, color looks (cinematic, black and white, VHS, bloom), fades, split view, transitions between segments, sound effects (whoosh, hit, pop, record scratch) and a ducked music bed. Use when the user asks for effects, a more dynamic or "cool" edit, a look or vibe, zoom, glitch, split screen, transitions, sound effects, SFX, music, or says clips feel flat.
---

# Effects and transitions

Set `effects: [...]` (applied in order) and `transition` on a clip in `render_clips`. `styles()` lists every name.
Accents (`flash`, `rgb_split`, `glitch`, `punch_in`, `shake`) fire on the clip's `emphasis` words, so fill
`emphasis` with the 3-6 words that carry the point. Without emphasis they fire about every 4 s.

## Which effect for what

| Need | Effects |
|---|---|
| Color mood | `cinematic` (teal-orange), `bw`, `vintage`, `warm`, `cool`, `vhs`, `bloom` (soft glow) |
| Texture / frame | `vignette`, `grain`, `letterbox`, `light_leak`, `sharpen` (1080p sources) |
| Slow energy on a talking head | `slow_zoom`, `slow_pull`, `handheld` (never-still drift) |
| Jump cuts that look intended | `jump_zoom` (needs tighten on; toggles 1.0x/1.1x on each removed pause) |
| Strong opening | `zoom_intro`, `blur_in`, `fade_in` (fade_in/blur_in make frame 0 dark: bad thumbnail) |
| Punchy emphasis | `punch_in`, `shake`, `flash`, `rgb_split`, `glitch` |
| Subtle emphasis (pro look) | `pulse` (3% bump per key word) |
| Ending | `fade_out` |
| Wide shot plus close-up | `dual_view` (whole frame on top, close-up below) |
| Wow pack: speaker cut out | `portrait`, `color_pop`, `bg_swap`, `spotlight`, `sticker_outline`, `neon_outline`, `freeze_pop`, `text_behind`, `echo`, `subject_push` |
| Wow pack: stickers | `word_pop` |

## Recipes

- Hype: `["zoom_intro", "punch_in", "flash", "cinematic"]` + `sfx: true`
- Talking head, pro: `["jump_zoom", "pulse", "handheld"]` + `sfx: true` (or `["slow_zoom", "pulse"]` without cuts)
- Documentary: `["bw", "grain", "vignette", "fade_in", "fade_out"]`
- Retro: `["vhs", "vintage", "glitch"]`
- Insta pop: `["portrait", "word_pop", "zoom_intro"]`
- Sticker: `["color_pop", "sticker_outline", "freeze_pop"]`
- Title card: `["text_behind", "portrait", "fade_in"]`
- Neon stage: `["spotlight", "neon_outline", "subject_push"]`
- Podcast split: `["dual_view", "slow_zoom"]` (best on wide two-shot sources)
- Story supercut: `segments` plus `transition: "fadeblack"` (calm) or `"wipeleft"` / `"smoothleft"` (fast);
  add one look such as `cinematic`. With segments, `fade_in`/`zoom_intro`/`blur_in` apply to the first part
  only and `fade_out` to the last; looks and accents apply to every part.

## Sound

- `sfx: true` adds matched sounds automatically: one sound per key word (the strongest accent picks it: freeze_pop >
  glitch > flash > punch_in/shake > word_pop > rgb_split), whooshes on transitions and zoom_intro, a riser into
  white_flash, a downlifter on fade_out, a heavy whoosh on the opener join. Fades/fadeblack/dissolve stay silent.
- `sounds: [[name, when]]` for hand-placed cues: `["scratch", "wait"]` (a word: its first occurrence), `["ding", 12.5]`.
  Use one or two, on the line that earns it. `styles()` lists the 17 sounds.
- `music: "/path/track.mp3"` adds a bed under the speech (ducked automatically). Only use music the user has rights to.
- Taste: sound accents, not narration. About one sound per key word, never on every word, one riser/boom per clip.
  A sound on every cut gets annoying fast (29 whooshes in 84 s was the measured breaking point).

## All-Access features

Free: every effect except the cut-out wow pack, plus transitions, sfx, music, segments, variations. All-Access
(licence key): the cut-out effects (`portrait`, `color_pop`, `bg_swap`, `sticker_outline`, `freeze_pop`, `text_behind`,
`neon_outline`, `echo`, `spotlight`, `subject_push`), `motion` and `hf_captions`. Without a key the request fails
immediately with "<feature> is part of All-Access"; do not retry, offer the free effects or tell the user to get a key at
https://cancelyoursaas.com/#pricing and run `uvx hookcut-mcp login <key>` (or set `CANCELYOURSAAS_KEY`).
`uvx hookcut-mcp licence` shows the status.

## Wow pack

The cut-out effects (`portrait`, `color_pop`, `bg_swap`, `spotlight`, `sticker_outline`, `neon_outline`, `freeze_pop`,
`text_behind`, `echo`, `subject_push`) first cut the
speaker out with RobustVideoMatting (CPU, about 0.1 s per frame: a 30 s clip takes about 2 minutes the first time; the
matte is cached, so re-renders are fast). They are composed in one stage that runs before the other effects, in this
order: background look, frozen background, text behind, glow/shadow/outline, speaker, echo ghosts on top. They cannot be combined with
`dual_view`. The model (GPL-3.0) is downloaded on first use, not bundled; it needs `onnxruntime`.

- `text_behind`: the clip title in huge letters behind the speaker; it replaces the top title bar and stays about 3.5 s.
  Works best on medium shots; on a tight close-up only the edges of the letters peek out.
- `bg_swap`: animated gradient in the brand accent, or an image via the clip field `background` (path).
- `freeze_pop`: on each emphasis word the background freezes and darkens while the outlined speaker punches up 1.12x.
- `word_pop`: emphasis words as colored sticker pops (no cut-out needed). Needs `emphasis` filled.
- `neon_outline`: glowing outline in the brand accent; replaces the white `sticker_outline` color when both are on.
- `spotlight`: dark, desaturated, vignetted background so the speaker glows; pairs well with `neon_outline`.
- `echo`: two fading ghost copies 0.25 s and 0.5 s behind. Only shows on movement (hands, head turns); on a still
  talking head it does nothing, so skip it there.
- `subject_push`: speaker grows to 1.12x over the clip, background stays still. Don't combine with `slow_zoom`.
- Use one background treatment (`portrait`, `color_pop`, `spotlight` or `bg_swap`); `color_pop` + `portrait` also works.

Fast-edit transitions: `whip` (0.3 s whip pan with motion blur), `zoom_through` (0.35 s punch-in then zoom-out, no flash),
`glitch_cut` (0.25 s RGB shift, noise and sliced offsets). Use them with `segments`.

Transitions are 0.4 s each (`whip` 0.3, `zoom_through` 0.35, `glitch_cut` 0.25) and eat 0.4 s of the total per join; every segment must be at least 1 s.

## HyperFrames layer (`motion`, `hf_captions`)

Animated graphics rendered by HyperFrames (motion-fx) over the finished clip. 9:16 only (other aspects warn and keep
hookcut's own title and captions). Costs about 1-3 min extra per clip. Put the key phrases in `emphasis`, written as spoken.

| `motion` value | What it draws | Use when |
|---|---|---|
| `headline` | Title as a two-line serif headline for `title_seconds` (3.5 s default); replaces hookcut's title bar. `motion_tone` red = problem hook, blue = answer or win | almost always |
| `captions` | Word captions with emphasis words in boxes; replaces hookcut's captions | the clip has 2-4 strong phrases |
| `numbers` | Counting big number for each emphasis phrase with a digit, only digits really spoken | stats, money, counts |
| `stamps` | The last emphasis phrase stamped on screen (max 3 words) | a punchline or verdict |
| `all` | all four | one standout clip |

`hf_captions="<name>"` swaps hookcut's captions for a HyperFrames caption style (find names with
`hf_catalog(tag="caption-style")`); do not combine it with `motion` `captions`/`all`. Do not stack with `text_behind`
or other title effects. Check the warnings: an emphasis phrase that is not spoken is skipped, never invented.

## Motion-graphics layouts: hand off to the HyperFrames editing skills

hookcut's effects are ffmpeg filters on the clip. When the user wants designed layouts with animated panels,
pictures or a tier list, render the clip in hookcut first (no captions/title needed), then run the matching
editing skill on the output mp4 (`~/claude-editing-skills`, rendered by HyperFrames: HTML + GSAP to 1080x1920 mp4).

| User wants | Skill |
|---|---|
| 3 A/B looks of one clip for trial reels | `/trial-reels` |
| Graphics, chart or post grid behind the speaker | `/behind-the-person` |
| Speaker at the bottom, before/after or list on top | `/explainer` |
| Half visuals, half speaker, step tutorial | `/split-screen` |
| S-to-F tier list | `/ranking-list` |
| Three image cards plus a title, story/proof reel | `/storytelling` |
| Separate effects on any clip: serif headline, kicker/chapter pills, status card with heartbeat, code card, cursor, count-up number, boxed keyword captions, strike, stamp, editorial/blob grounds | `/motion-fx` |
| Photo styles (4.2 s templates): circle match cut, photo cluster, background swaps, zoom to detail, 3D orbit | `/shape-shift`, `/picture-stack`, `/scene-switch`, `/visual-notes`, `/orbit-reel` |

- The first six transcribe with Groq and need `GROQ_API_KEY`; the photo styles need none but want a 1080x1920 source
  and, except picture-stack, a cutout from `kit/cutout.py`.
- Output lands next to the input clip as `<clip>.<skill>.mp4`; copy it to the hookcut output folder when done.
- Follow that skill's SKILL.md for the spec; don't reproduce these layouts with hookcut effects.

## Taste rules

- At most one look plus 2-3 motion/accent effects. More reads as noise.
- Accents only on real hits. Do not stack `flash` and `glitch` on every word; pick one accent family per clip.
- `punch_in` and `slow_zoom` fight each other; use one.
- Pick one transition per clip and match it to the mood. `pixelize`, `radial` and `circleopen` are loud. `smash`
  suits a punchline cut, `blur_push` a calm topic change, `leak` a warm story.
- `punch_in`, `pulse` and `jump_zoom` all zoom; use one. On a 1080p source, `zoom_intro` upscales faces past 2.2x and
  renders warn about it.
- Read the render warnings: they flag a black first frame, strobing (more than 3 flashes in 1 s is a photosensitivity
  risk), frozen picture and loudness problems.
- Effects sit under the captions, so text stays readable. `dual_view` moves captions to the seam.
- Check the contact sheet; if the clip got harder to watch, remove the last effect you added.

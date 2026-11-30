---
name: hookcut-variations
description: Make an A/B test pack of one moment with hookcut-mcp - different hook titles, caption styles, lengths, cold open, title timing and aspect ratios - so the user can test what performs. Use when the user asks for variations, versions, A/B tests, alternatives, "try a few hooks", or more options for a clip.
---

# Variation pack for one moment

Same moment, different packaging. Change ONE thing per variant so results teach something.

## Steps

1. Get the moment: an existing clip from the manifest (`clips.json` next to the outputs), or pick one with the
   hookcut-clip skill. Note the `video_id`, `start`, `end`.
2. Build the pack (default 5 variants, ask nothing unless the moment is unclear):

| Variant | What changes | How |
|---|---|---|
| `A-control` | Your best title, brand style | the base clip |
| `B-hook2` | A different hook angle | new `title` (curiosity vs. outcome vs. authority) |
| `C-hook3` | A third angle, title only at the start | new `title`, `title_seconds: 4` |
| `D-coldopen` | Punchline first, then the setup | `segments: [[punch_start, punch_end], [start, end]]` |
| `E-short` | Tighter cut (15-25 s) | later `start` or earlier `end` on a sentence boundary |

   Optional extras when asked: another caption `style` (`bold`, `pop`, `pill`, `neon`, `karaoke`, `clean`, `soft`),
   another `aspect` (`4:5`, `1:1`, `16:9`), `show_title: false`.
3. Render everything in ONE `render_clips` call. Give every clip a `variant` tag (it goes into the filename)
   and the same `emphasis`. Set the field the table names for each variant (`title_seconds` on C, `segments`
   on D): a variant that only changes its title tests less than you think.
4. Check the contact sheet: titles must not cover faces, the cold-open punchline must be 1-3 s and land on a
   whole sentence (the "starts mid-sentence" warning on segment 1 is expected for a cold open).
5. Report a table: variant, what changed, duration, file. Suggest which two to test first and why.

## Hook angles to rotate through

- **Outcome:** "How he got Braintree's first customers"
- **Curiosity gap:** "Nobody answered. Here's why"
- **Contrarian:** "Cold emails don't work. Except this one"
- **Authority/number:** "3x world debate champ: stop trying to win"
- **Confession:** "I was broke, married, with a kid"

## Cold open rules

The cold-open segment is the single most surprising line, 1-3 seconds, usually from the END of the clip.
It must make sense with no context and create a question the rest of the clip answers.

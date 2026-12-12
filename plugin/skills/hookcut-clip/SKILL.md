---
name: hookcut-clip
description: Turn a long video (podcast, interview, talk, stream, webinar, demo) into the best short vertical clips with the hookcut-mcp tools. Use when the user asks to clip, cut, find highlights, make shorts/reels/TikToks, or "Opus Clip this" from a video file or URL.
---

# Clip a long video into shorts

You are the editor; hookcut-mcp does the cutting. Your value is picking moments a viewer will not scroll past.

## Steps

1. **Ingest.** Call `ingest(source)` with the path (Linux or `C:\...`) or URL. If it answers "Still working",
   call it again with the same source until you get the transcript. Pass `language` if you know it.
2. **Read everything.** Page with `transcript(video_id, start=...)` until you have seen the whole talk.
   Do not pick clips from the first page only.
3. **Shortlist 2x what you need.** For each candidate note the start of the hook line and the end of the payoff.
4. **Score** each 0-100 = hook (40) + standalone clarity (20) + payoff (25) + share/trend value (15).
   Keep the top N (default 5, or about 1 per 8-10 minutes of source).
5. **Check framing** with `preview(video_id, start, end)` on the first candidate (and any unusual one: more than
   2 people, screen share, stage wide shot). Fix with `layout` or `focus_x` on the clip. If the source already has
   burned-in subtitles, a watermark or lower thirds: `trim_bottom` (about 0.15-0.2) drops them when they sit at the
   bottom edge; `hide_box: [x, y, w, h]` paints over them anywhere else (read the box off the preview image).
6. **Render** all keepers in one `render_clips` call with the user's brand (`styles()` lists kits).
7. **Review the contact sheet and warnings.** Re-render any clip that:
   - starts or ends mid-sentence (warning), unless it is a deliberate cold open
   - frames the wrong person or cuts off a face
   - is under 12 s or over 90 s
8. **Report**: a table of file, duration, score and title, plus the Windows path. Keep the `description` for posting.
9. **Designed layouts** (split screen, tier list, graphics behind the speaker, image cards): render the clip here,
   then hand it to the HyperFrames editing skills. See "Motion-graphics layouts" in hookcut-effects.

## What makes a moment

- **Hook in the first 3 seconds.** A bold claim, a number, a confession, conflict, a question, or a "most people
  think X, but" line. Start ON that sentence, never on "so", "yeah", "I mean", or the host's preamble.
- **Standalone.** No "like I said", no unexplained "he/it/that" in the opening line. If it needs the question
  for context, start on the question.
- **Payoff.** End right after the punchline, number, lesson or twist. Never end on the setup.
- **One idea per clip.** If two good ideas sit back to back, make two clips.
- Best lengths: 20-45 s for TikTok/Reels/Shorts, up to 90 s for a strong story.

## Titles (on-screen hook)

Max ~7 words, concrete, says what the viewer gets, never promises what the clip doesn't deliver.
Patterns that work: `I [did surprising thing]`, `Why [common belief] is wrong`, `The [number] [thing] that [result]`,
`[Authority] on [topic]`, `Nobody tells you [truth]`. Use `emphasis` for the 1-3 words that carry the idea.

## Clip fields to fill

`start`, `end`, `title`, `emphasis`, `score`, `reason` (one line), `description` (post caption with 3-5 hashtags).

Only clip videos the user owns or may reuse. Never upload or post anything.

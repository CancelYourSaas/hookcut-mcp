---
name: hookcut-supercut
description: Build multi-moment shorts with hookcut-mcp - topic supercuts ("every time they talk about hiring"), "3 tips in 45 seconds" compilations, and cold opens that start on the punchline. Use when the user asks for a compilation, supercut, montage, best-of, recap, trailer, teaser, or to combine moments into one short.
---

# Supercuts and cold opens

`render_clips` accepts `segments: [[start, end], ...]` on a clip. Each segment is reframed and captioned on its
own, then joined in order with one title, brand layer and loudness pass.

## Topic supercut

1. Ingest, then `transcript(video_id, search="hiring")` (try 2-4 synonyms: "hire", "team", "recruit").
2. Read around each hit with `transcript(video_id, start=hit-30, end=hit+60)` and pick the self-contained lines.
3. Keep 2-4 segments, each 6-15 s, each a complete sentence. Total 25-55 s.
4. Order them as a mini story: problem -> insight -> result (or worst -> best). Not by timestamp.
5. Title states the theme: "3 hiring rules from a $800M founder".

## "N tips" compilation

Each segment is one tip, ideally starting with an enumerating word or a clear imperative. Put the strongest tip
first, not last: viewers leave early.

## Cold open

`segments: [[punchline_start, punchline_end], [setup_start, clip_end]]`. The punchline is 1-3 s and
creates a question. The "starts mid-sentence" warning on segment 1 is expected.

## Check

- Segments from different camera angles or people are fine (each gets its own layout).
- Watch for jump cuts that feel random: each segment must start on a fresh sentence.
- One `render_clips` call; tag with `variant` (`supercut`, `tips`, `coldopen`).
- Report the order of segments with one line each, so the user can reorder.

# Style reference: buildarcAi shorts (YouTube @buildarcAi)

Analysed 2026-11-30 from three shorts (frames sampled, colours measured from pixels):
- HMa86lQfQvc "MCP Is Dying. Here's What's Replacing It" (107 s, 978K views): editorial look
- c5eFdt216To "Vibe-Coded Your App? This Claude Plugin..." (38 s): editorial look with a mascot
- BXuz0aqWci0 "Google Just Gave Your AI a Real Android Phone" (59 s): news look

Both are narrated motion-graphics explainers, not footage: an AI voice, word-timed captions, UI cards and
diagrams that build on cue, no person on screen. 720x1280 source, 30 fps, -14.7 LUFS, LRA 4.3 LU.
There are no hard scene cuts (ffmpeg scene score never passes 0.3): everything moves within one canvas,
with elements entering, leaving and morphing. The picture changes every 1-2 s.

Do NOT copy their branding: no "BA" logo, no "FOLLOW THE ARC." end card, no mascot character, no
cursor with a face, no @buildarc handles. Copy the design language only.

## Look 1: editorial ("MCP is dying")

- Ground: warm off-white, #ede7e7 to #f3ede7, with a soft lighter glow in the middle. Ink #1b1b1b.
- Headline: top of the frame, centred (about 8-16% of the height). A tall, condensed, light serif
  (closest Google Font: Instrument Serif) at about 95 px on a 1080-wide frame. Two lines:
  line 1 roman in ink ("MCP is"), line 2 italic in a colour ("dying." in red #e75151; "shift." /
  "the wall." / "right?" / "real code." in blue #517bed). Red = problem/bad, blue = answer/good.
  The headline changes 10-20 times a video; line 1 lands first, the italic line blurs in on its word.
  Big numbers use the same pair: "2,500+" roman, "endpoints" italic blue; "~1,000 *tokens*".
- Above the headline: a tiny pill. Opening: red pill "● BREAKING" (white mono uppercase ~18 px).
  Later: a chapter row of small pills, "01  [02 · THE WALL]  03  04  05": the current chapter is a black
  pill with white mono text, the others are grey outlined circles with numbers. Chapters seen:
  THE PROBLEM, THE WALL, CODE MODE, WHY IT WORKS, RESULTS.
- Middle (35-75% of the height): one UI object at a time, centred, built on cue:
  - dark card (#1b1b1b, radius ~18, soft shadow): app icon tile + bold sans title + grey mono
    subtitle, an outlined status pill ("● CRITICAL", red), a glowing red line chart (heartbeat that
    flatlines), a big red serif counter bottom right counting down (128 -> 0) over a mono label
    "TOOL CALLS / SEC".
  - white cards (radius ~14, soft shadow) with mono code lines, typed line by line, ticks, a blue
    highlighted token, a small blue label tab on the top edge ("sandbox").
  - diagrams: small white rounded node boxes with icons/labels, thin blue (#517bed) connector lines.
  - logo tiles (white rounded squares with a brand icon), progress bars (blue gradient), token meters.
- A blue (#517bed) arrow cursor glides between targets with ease-in-out, clicks (small scale pulse),
  and drops small blue pills with white mono text ("→ replacing it?", "writes code").
- Captions: lower area, about 70% down, sentence case, bold geometric sans (Inter 700) about 44 px,
  ink colour, 2-5 words at a time, words revealed one by one as spoken; the keyword is blue #517bed.
  Upcoming words of the line can show in light grey before they are spoken.
- Motion: calm and precise. Spring ease-out arrivals, blur-to-sharp text, gentle camera push. Fades.
- Sound: calm male narration, a soft low music bed, quiet UI clicks and soft whooshes on entrances.
- Structure: hook headline + object on frame 0 ("MCP is dying." with the flatlining card), a twist
  line ("And here's what's replacing it"), 4-5 numbered chapters, results with numbers, a one-line
  reframe ("MCP isn't dead. The old way is."), then a follow card.

## Look 2: news ("Google just gave your AI a real Android phone")

- Ground: near-white #f3f3f9 with large, very blurred pastel blobs (blue ~#a9c8f5, green ~#b8e6c0,
  yellow ~#fbe8a6) that drift slowly. Ink near-black.
- Captions are the headline: big bold uppercase sans (Inter 800/900) about 64 px, centred about
  62% down, 2-4 words per chunk. The keyword phrase sits in a solid blue box (#1b6fe7, white text,
  square corners, tight padding); bad news in a red box (#e03131). Numbers in captions are blue.
- Above: one visual at a time: a big brand logo, a phone mockup, screenshots in white rounded cards
  with soft shadows, a leaderboard card with one row highlighted in a blue outline.
- Big numbers: heavy blue sans (#1b6fe7), very large ("98%", "12.7K"), with a small grey mono
  uppercase label under them ("GITHUB STARS", "TASK SUCCESS RATE"), counting up.
- Small mono kicker pills: "● JUST OPEN-SOURCED" (blue mono text on pale blue), and mono letter-spaced
  labels above cards ("ANDROIDWORLD BENCHMARK"). A red rotated stamp for caveats ("SELF-REPORTED").
- A red strike-through line across a phrase ("MANUAL TESTING") for "this is over".
- Pace: faster than editorial, a change every ~1.5 s, 40-60 s, energetic narration.

## Measured colours

| Role | Hex |
|---|---|
| editorial ground | #ede7e7 / #f3ede7 |
| ink | #1b1b1b |
| editorial red (problem) | #e75151 |
| editorial blue (answer, captions keyword, cursor) | #517bed |
| orange logo accent seen | #ff7515 |
| news ground | #f3f3f9 |
| news blue (boxes, big numbers) | #1b6fe7 |
| news green blob/accents | #33a551 |

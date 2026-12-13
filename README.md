# hookcut-mcp

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-cancelyoursaas-hookcut-mcp-3917c465/badge.svg)](https://www.tensorblock.co/mcp/servers/github-cancelyoursaas-hookcut-mcp-3917c465)

[![hookcut-mcp MCP server](https://glama.ai/mcp/servers/CancelYourSaas/hookcut-mcp/badges/score.svg)](https://glama.ai/mcp/servers/CancelYourSaas/hookcut-mcp)

**Your AI picks the moments. Hookcut cuts the shorts.**

hookcut-mcp is an MCP server that turns long videos (podcasts, interviews, talks, streams, product demos) into
captioned, branded vertical clips. Claude reads the transcript and chooses the moments. Hookcut does the
editing on your own machine: no credits, no per-minute billing, no upload, no watermark.

## What it does

- **Word-accurate cuts.** Clips snap to whole words. It warns when a clip starts or ends mid-sentence, the most
  common failure of AI clippers.
- **Tightening.** Pauses longer than 0.5 s and filler words (um, uh) are cut. Captions are re-timed to match.
- **Auto-reframe per shot.** Scene cuts are detected, and each shot gets its own layout:
  - `track`: a steady "virtual camera" follows the speaker. It holds inside a dead zone, pans smoothly, and
    hard-cuts on camera switches.
  - `split`: two people in a wide shot are stacked top and bottom, podcast style.
  - `fit`: screen recordings and B-roll are shown in full over a blurred fill.
- **7 animated caption styles,** listed below. The active word is highlighted, keywords can be colored, and
  captions move to the seam in split shots.
- **Brand kits:** accent color, logo badge, @handle watermark, custom font, title colors, progress bar.
- **Hook title** at the top of the frame, 4 aspect ratios (9:16, 4:5, 1:1, 16:9), loudness normalized to
  -14 LUFS, H.264 with faststart.
- **Review loop.** Every render returns a contact sheet so Claude can check its own work. `preview` shows the
  crop plan before rendering.
- **Variations in one call.** Each clip can override `style`, `aspect`, `title_seconds` and carry a `variant` tag,
  so a single `render_clips` call can produce a whole A/B pack.
- **Multi-segment clips.** `segments` joins several ranges into one short: cold opens (punchline first), topic
  supercuts and "3 tips" compilations. Each part keeps its own reframe and captions.
- **Source clean-up.** `trim_bottom` drops a band at the bottom of the source, and `hide_box` paints over a box
  anywhere in the frame. Both are for subtitles already burned into the source, watermarks and lower thirds,
  so they never clash with Hookcut's captions.
- **A clips.json manifest** stores the title, score, reason and post-ready description for each clip.

## Skills

The `skills/` folder ships six Claude Code skills that encode the editing playbooks:

| Skill | Use it for |
|---|---|
| `hookcut-clip` | Long video to the best shorts: hook, standalone, payoff, scoring, review loop |
| `hookcut-variations` | A/B pack of one moment: hook angles, cold open, short cut, title timing, styles |
| `hookcut-repurpose` | Platform pack: TikTok, Reels, Shorts, LinkedIn 4:5, X, plus copy for each |
| `hookcut-supercut` | Topic supercuts, "N tips" compilations, cold opens |
| `hookcut-effects` | Zooms, glitch/flash on key words, color looks, split view, segment transitions |
| `hookcut-brand` | Brand kit setup and a style sampler to pick a look |

Install them by linking them into your skills folder:
`for s in skills/*/; do ln -sfn "$PWD/$s" ~/.claude/skills/$(basename $s); done`

## Caption styles

| Style | Look | Font (bundled, OFL) |
|---|---|---|
| `bold` | Heavy white caps, yellow active word, thick outline (alias `hormozi`) | Montserrat Black |
| `pop` | Comic caps, 1-2 words, the active word grows (alias `beast`) | Bangers |
| `karaoke` | Two-line sentence case, lime highlight moves word by word | Poppins ExtraBold |
| `pill` | Caps with the active word on a colored pill | Montserrat ExtraBold |
| `neon` | Tall condensed caps with a colored glow | Bebas Neue |
| `clean` | Calm subtitles with no highlight | Montserrat ExtraBold |
| `soft` | No outline, soft shadow, warm highlight (alias `ali`) | Poppins ExtraBold |

## Effects

Set `effects` (a list, applied in order) and `transition` on a clip. Accent effects fire on the `emphasis` words
(or about every 4 s without any). All effects keep the frame size, fps and duration; captions are drawn on top.

- Looks: `cinematic`, `bw`, `vintage`, `warm`, `cool`, `vhs`, `vignette`, `grain`, `letterbox`, `light_leak`, `bloom`,
  `sharpen` (contrast-adaptive, for upscaled 1080p crops)
- Camera: `slow_zoom` / `slow_pull` (log-space, eased; with segments they alternate per part), `handheld` (idle drift
  on incommensurate sines, never still), `zoom_intro`, `jump_zoom` (1.0x/1.1x toggle on the tightening cuts, the classic
  talking-head jump-cut trick)
- Accents: `punch_in` (spring in/out), `pulse` (3% bump that decays), `shake` (impact shake with roll), `flash`,
  `rgb_split`, `glitch`. Accents are staggered a few frames apart so a hit doesn't fire everything at once.
- Intro/outro: `fade_in`, `fade_out`, `blur_in`
- Layout: `dual_view` (whole frame on top, close-up below)
- Wow pack, speaker cut out with RobustVideoMatting: `portrait`, `color_pop`, `bg_swap` (gradient, or the clip field
  `background` image), `sticker_outline`, `freeze_pop`, `text_behind`, `neon_outline`, `echo`, `spotlight`, `subject_push`. CPU matting, about 0.1 s/frame, cached per clip;
  not combinable with `dual_view`. Needs `onnxruntime`; the GPL-3.0 model is downloaded at runtime, not bundled.
- Stickers: `word_pop` (emphasis words pop up as animated colored stickers)
- Transitions between `segments` (0.4 s unless noted): `fade`, `fadeblack`, `fadewhite`, `wipeleft`, `slideup`,
  `circleopen`, `radial`, `pixelize`, `zoomin`, `dissolve`, `hblur`, `smoothleft`, `whip` (0.3), `zoom_through` (0.35),
  `glitch_cut` (0.25), `white_flash`, `leak` (0.5, warm light leak), `smash` (hard cut into a springy zoom with a white
  pop), `blur_push` (0.35, soft push)

## Sound

- `sfx: true` puts a sound on each accent (one per key word: `flash` gets a shutter, `glitch` a glitch, `punch_in`/`shake`
  a hit, `word_pop` alternating pops, `freeze_pop` an impact), whooshes on transitions and `zoom_intro`, a riser into
  `white_flash`, a downlifter under `fade_out` and a heavy whoosh on the opener join. Each sound lands with its loudest
  moment on the event; repeats step down in level.
- `sounds: [[name, when]]` adds cues by time or by spoken word, e.g. `["scratch", "wait"]`. 17 sounds: `whoosh`, `whip`,
  `zoom`, `swoosh_in`, `big_whoosh`, `glitch`, `hit`, `impact`, `boom`, `pop`, `pop2`, `shutter`, `click`, `riser`,
  `downlifter`, `ding`, `scratch`.
- `music: <path>` lays a bed under the clip: looped or trimmed, levelled 10 LU under the speech, ducked 8 dB more while
  words are spoken (ramps 0.2 s before a word, 0.5 s after), faded in and out.
- Cuts from tightening get 5 ms audio fades, so joins never click. The final mix goes through a -1.5 dBFS limiter.
- The sounds were rendered once with [earshot](https://github.com/Leonxlnx/earshot) (MIT; its renders are free for any
  use) and ship in `hookcut/sfx/`; see `hookcut/sfx/CREDITS.md`.

## Render checks

Every render is measured and problems come back as warnings: a black or flat first frame (the thumbnail), possible
photosensitivity risk (more than 3 flashes in 1 s), a frozen picture of 1 s or more, loudness more than 1.5 LU off -14,
true peak above -1 dBTP, and zoom effects that upscale a low-resolution source past 2.2x.

## Install

### From npm (recommended)

```bash
claude mcp add hookcut -- npx -y @cancelyoursaas/hookcut-mcp
```

Requirements:

- [uv](https://docs.astral.sh/uv/) must be installed: `curl -LsSf https://astral.sh/uv/install.sh | sh` on macOS and
  Linux, `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` on Windows. The npm
  package bundles the Python source and runs it with `uvx`; uv fetches Python 3.11 or newer if you do not have it.
- `ffmpeg` with libass on PATH. `yt-dlp` is optional and only used for URLs.

The first start installs the Python dependencies (faster-whisper, OpenCV and others), which can take a minute or two,
longer than an MCP client may wait. Run `npx -y @cancelyoursaas/hookcut-mcp` once in a terminal first, wait until it
sits idle waiting for input, then press Ctrl+C. After that it starts quickly.

The six skills are in the package too. After `npm i -g @cancelyoursaas/hookcut-mcp` they are in
`$(npm root -g)/@cancelyoursaas/hookcut-mcp/skills/`; link them as described under Skills.

### From a git checkout

Needs `ffmpeg` with libass on PATH and uv. `yt-dlp` is optional and only used for URLs.

```bash
git clone <this repo> && cd hookcut && uv sync
claude mcp add hookcut-mcp -s user -e HOOKCUT_OUTPUT_DIR=~/Videos/Hookcut -- uv run --directory "$PWD" hookcut-mcp
```

Tests need the dev group: `uv sync --group dev`, then `uv run pytest -q`.

Environment variables:
- `HOOKCUT_OUTPUT_DIR`: where clips go. Default `~/hookcut`.
- `HOOKCUT_HOME`: cache, brand kits and downloads. Default `~/.hookcut`.

On WSL, `C:\...` paths are accepted as input, and results include a Windows path.

## Tools

| Tool | Purpose |
|---|---|
| `ingest(source, model="small", language=None)` | Load a file or URL and transcribe it with word timings (cached). Returns `video_id` and the transcript. For long videos, call it again until it finishes. |
| `transcript(video_id, start, end, search)` | Page through the transcript, or find lines about a topic. |
| `preview(video_id, start, end, layout, focus_x, trim_bottom, hide_box)` | Source frames with the planned crop and detected faces. |
| `render_clips(video_id, clips, style, brand, aspect, tighten, remove_fillers)` | Render clips. Returns paths, warnings and a contact sheet. |
| `generate_shot(video_id, t, preset, duration, focus_x, prompt)` | AI wow shot (orbit, push in, effects) from the source frame at `t` via fal.ai. Costs money (about $0.20-0.40 per 5 s shot) and takes 1-5 minutes. Pass the result as a clip's `opener`. |
| `hf_catalog(query, tag, limit)` | Search the HyperFrames registry of blocks and components, for example caption styles for `hf_captions`. |
| `styles()` | List caption presets and brand kits. |
| `save_brand(name, accent, style, handle, logo, font, font_file, ...)` | Save a reusable brand kit. |

## Example prompt

> Ingest ~/Videos/podcast-ep12.mp4, find the 5 best moments for TikTok, and render them with my "studio" brand
> in the bold style. Write a post description for each.

## Speed (20-core CPU, no GPU)

- Transcription with `small`: about 4x realtime. A 10-minute video takes about 2.5 minutes, and the result is
  cached.
- Rendering: a 40 s clip takes about 15-20 s, and 3 clips render in parallel.

## Limits

These are known shortcuts, each marked with a `ponytail:` comment in the code:

- Choosing which of two far-apart people to frame uses a mouth-motion heuristic. Wide two-person shots use
  `split` instead, which sidesteps the problem. Use `focus_x` or `layout` to override.
- Dissolves are not detected as cuts, only hard cuts are.
- Color emoji are not supported by libass.
- No publishing or scheduling. Outputs are local files.

## Install as a Claude plugin

The `plugin/` folder is a Claude plugin bundle (`plugin/.claude-plugin/plugin.json` and `plugin/.mcp.json`). Installing it registers this server as `hookcut`, started with `npx -y @cancelyoursaas/hookcut-mcp@0.1.3`. The version is pinned to the release the plugin was published with. It needs uv and ffmpeg with libass on PATH (see Install). It also adds the six `hookcut-*` skills, copied into `plugin/skills/`; `skills/` above stays the source for the npm package and for symlinking.

The plugin folder is not part of the npm package and adds no hooks, commands or settings of its own.

What it runs and contacts. The plugin runs the npm package above; on first start uv installs the Python dependencies from PyPI, and faster-whisper downloads its Whisper model from Hugging Face on first use. Ingest, transcription, reframing and rendering are local, and transcripts, source copies and brand kits are kept under `~/.hookcut` (`HOOKCUT_HOME`), with clips written to `~/hookcut` (`HOOKCUT_OUTPUT_DIR`). Network use beyond that is triggered by a tool call: `ingest` with a URL runs your local `yt-dlp` against that URL; `generate_shot` (paid, needs `FAL_KEY` in your environment) sends one frame of your video and a prompt to fal.ai; cut-out effects download the Robust Video Matting model from GitHub the first time; `hf_catalog` runs `npx hyperframes@0.8.34`. The motion-graphics layer runs scripts from `~/claude-editing-skills` when that folder exists. Nothing is published and the server has no telemetry.

## Try it on Glama

[hookcut-mcp on Glama](https://glama.ai/mcp/servers/CancelYourSaas/hookcut-mcp) lists every tool this server exposes with its quality score, and you can test it online in the [MCP Inspector](https://glama.ai/mcp/inspector) before installing.

## License

[MIT](LICENSE). Free to use, change and share.

The bundled fonts in `hookcut/fonts/` are under the SIL Open Font License 1.1; their copyright notices are in the OFL files next to them.

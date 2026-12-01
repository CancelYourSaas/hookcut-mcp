"""Hookcut MCP server: long video in, branded vertical shorts out. Claude picks the moments."""

import asyncio
import hashlib
import json
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Literal

import functools
import inspect
import subprocess
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field, model_validator

from . import audio, captions, effects, genshot, hyper, licence, media, reframe, render

INSTRUCTIONS = """Hookcut turns long videos (podcasts, interviews, talks, streams, demos) into short vertical clips.

Workflow:
1. ingest(source) with a file path (Linux or C:\\ Windows path) or URL. Long videos take a few minutes;
   if it says "still working", call ingest again with the same source. You get a video_id and the transcript.
2. Read the transcript (transcript(video_id, ...) for more pages, or search="topic" to find a subject).
3. Pick moments like a top short-form editor:
   - Hook in the first 3 seconds: a bold claim, a number, a question, conflict, or a surprising line.
     Start ON the hook, never on throat-clearing ("so", "yeah", "I think").
   - Stands alone: no "as I said", no unexplained "he/that/it" at the start.
   - Has a payoff: ends right after the punchline, lesson or answer (end of a sentence), never before it.
   - 20-60 s is the sweet spot; up to 90 s for a great story.
   - Score each 0-100 on hook, flow, value and trend, and keep the best (usually 3-8 per hour of video).
   - Write a punchy on-screen title (max ~7 words, no clickbait the clip does not deliver) and a post description.
4. Optional: preview(video_id, start, end) to check the auto-reframe before rendering.
5. Optional polish: clip.effects (zooms, color looks, flash/glitch on key words, split view, and the "wow pack":
   portrait, color_pop, bg_swap, sticker_outline, freeze_pop, text_behind with a speaker cut-out, word_pop stickers)
   and clip.transition between segments (incl. whip, zoom_through, glitch_cut, smash, blur_push); see styles() and the
   hookcut-effects skill. Less is more: 1 look + 2-3 motion/accents. Sound: clip.sfx=true puts matched sound effects
   on the accents and transitions; clip.sounds adds cues by word ("scratch" on "wait"); clip.music adds a bed that
   ducks under speech.
6. render_clips(video_id, clips, style, brand). Look at the returned contact sheet and warnings; fix and re-render
   any clip that starts/ends mid-sentence, frames the wrong person, or has captions covering faces.
Only download from URLs the user has the right to use. Never publish anything; outputs are local files."""

mcp = MCPServer("hookcut-mcp", instructions=INSTRUCTIONS)
JOBS: dict[str, tuple[Future, dict]] = {}
USER_ERRORS = (ValueError, OSError, RuntimeError, subprocess.CalledProcessError)


def tool(fn):
    """Register a tool whose expected failures reach Claude with their message (mcp hides plain exceptions)."""
    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def wrapped(*a, **kw):
            try:
                return await fn(*a, **kw)
            except USER_ERRORS as e:
                raise ToolError(str(e)) from e
    else:
        @functools.wraps(fn)
        def wrapped(*a, **kw):
            try:
                return fn(*a, **kw)
            except USER_ERRORS as e:
                raise ToolError(str(e)) from e
    return mcp.tool()(wrapped)
INGEST = ThreadPoolExecutor(1)
RENDER = ThreadPoolExecutor(3)
PAGE_CHARS = 30000
Aspect = Literal["9:16", "4:5", "1:1", "16:9"]


def _need(video_id: str) -> tuple[dict, list]:
    got = media.load(video_id)
    if not got:
        raise ValueError(f"Unknown video_id {video_id!r}; call ingest first")
    return got


def _page(words: list, start: float = 0, end: float | None = None, search: str | None = None) -> str:
    rows, more = [], None
    for ln in media.lines(words):
        if ln[-1]["e"] <= start or (end is not None and ln[0]["s"] > end):
            continue
        text = " ".join(w["w"] for w in ln)
        if search and search.lower() not in text.lower():
            continue
        row = f"[{ln[0]['s']:.1f}-{ln[-1]['e']:.1f}] {text}"
        if sum(len(r) + 1 for r in rows) + len(row) > PAGE_CHARS:
            more = ln[0]["s"]
            break
        rows.append(row)
    if more is not None:
        rows.append(f"... truncated; call transcript(start={more:.3f}) for the rest")
    return "\n".join(rows) or "(no matching speech)"


@tool
async def ingest(source: str, model: str = "small", language: str | None = None) -> str:
    """Load a video (file path, Windows C:\\ path, or URL) and transcribe it with word timings. Cached, so safe
    to call again. model: faster-whisper size (tiny/base/small/medium/large-v3-turbo); small is a good CPU
    default. language: ISO code like 'en' to skip detection. Returns video_id, info and the first transcript page."""
    vid = media.source_id(source, model, language)
    if not media.load(vid):
        job = JOBS.get(vid)
        if not job or (job[0].done() and job[0].exception()):
            state = {"stage": "queued", "progress": 0.0}
            job = JOBS[vid] = (INGEST.submit(media.ingest, source, vid, model, language, state), state)
        try:
            await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(job[0])), 50)
        except TimeoutError:
            st = job[1]
            return (f"Still working on video_id {vid}: {st['stage']} {st['progress']:.0%}. "
                    "Call ingest again with the same source to keep waiting.")
        job[0].result()
    meta, words = _need(vid)
    info = {k: meta[k] for k in ("id", "title", "duration", "width", "height", "fps", "language")}
    return (json.dumps({**info, "words": len(words)}) +
            "\n\nTranscript ([start-end] seconds):\n" + _page(words))


@tool
def transcript(video_id: str, start: float = 0, end: float | None = None, search: str | None = None) -> str:
    """Transcript lines with [start-end] seconds. Use start/end to page, search to find lines containing a phrase."""
    return _page(_need(video_id)[1], start, end, search)


@tool
async def preview(video_id: str, start: float, end: float,
                  layout: Literal["auto", "track", "split", "fit"] = "auto",
                  focus_x: float | None = None, aspect: Aspect = "9:16", trim_bottom: float | None = None,
                  hide_box: tuple[float, float, float, float] | None = None) -> list:
    """Show 6 source frames from a range with the planned crop (green) and detected faces (yellow).
    Use to sanity-check reframing; set focus_x (0-1) to pin the crop when detection picks the wrong spot.
    If the source has burned-in subtitles, a watermark or lower thirds: trim_bottom (e.g. 0.18) drops the bottom
    edge, hide_box=[x, y, w, h] (fractions of the source frame) paints over a box. Pass the same values on the clip."""
    meta, _ = _need(video_id)
    start, end = max(start, 0.0), min(end, meta["duration"])
    if end - start < 0.5:
        raise ValueError(f"Range is outside the video (0-{meta['duration']:.0f}s)")
    OW, OH = render.ASPECTS[aspect]

    def run():
        m = render.prepped(meta, trim_bottom, hide_box)
        samples, frames = reframe.sample_faces(m["path"], start, end - start, m["width"], m["height"], keep=6, pre=m["pre"])
        cuts = reframe.scene_cuts(meta["path"], start, end - start)
        pl = reframe.plan(samples, cuts, end - start, m["width"], m["height"], OW, OH, layout, focus_x)
        return pl, reframe.draw_plan(frames, pl, samples)

    pl, jpg = await asyncio.to_thread(run)
    shots = ", ".join(f"{s['a']:.1f}s {s['kind']}" for s in pl["shots"]) or "whole clip"
    return [f"layout: {pl['layout']} ({pl.get('why')}); shots: {shots}", Image(data=jpg, format="jpeg")]


class Clip(BaseModel):
    start: float | None = Field(None, description="Start, seconds in the source. Snapped to the first whole word.")
    end: float | None = Field(None, description="End, seconds in the source. Snapped to the last whole word.")
    segments: list[tuple[float, float]] | None = Field(
        None, description="Instead of start/end: several [start, end] source ranges joined in order. Use for a "
                          "cold open (punchline first, then the setup) or a supercut of related moments.")
    title: str = Field(description="Short hook headline shown at the top (max ~7 words). Also names the file.")
    show_title: bool = True
    title_seconds: float | None = Field(None, gt=0, description="Show the title only for the first N seconds (None = whole clip)")
    style: str | None = Field(None, description="Caption preset for this clip (overrides the batch style)")
    aspect: Aspect | None = Field(None, description="Aspect ratio for this clip (overrides the batch aspect)")
    variant: str | None = Field(None, description="Variant tag added to the filename, e.g. 'A', 'hook2', '15s'")
    layout: Literal["auto", "track", "split", "fit"] = Field(
        "auto", description="track: follow the speaker; split: two people stacked; fit: whole frame on blurred bg")
    focus_x: float | None = Field(None, description="0-1: pin a fixed crop center instead of face tracking")
    trim_bottom: float | None = Field(
        None, description="0-0.45: drop this fraction of the source's bottom edge first, to hide burned-in "
                          "subtitles or lower thirds (pair with captions_on=false only if you want theirs)")
    hide_box: tuple[float, float, float, float] | None = Field(
        None, description="[x, y, w, h] fractions of the source frame to paint over (burned-in subtitles anywhere "
                          "in frame, a watermark, a channel logo). Find the box with preview first.")
    emphasis: list[str] = Field(default_factory=list, description="Key words to color in the captions")
    effects: list[str] = Field(
        default_factory=list, description="Video effects applied in order (see styles() for names): looks "
        "(cinematic, bw, vintage, warm, cool, vhs, vignette, grain, letterbox, light_leak, bloom, sharpen), camera "
        "(slow_zoom, slow_pull, handheld, zoom_intro, jump_zoom on the tightening cuts), accents on the emphasis words "
        "(punch_in, pulse, shake, flash, rgb_split, glitch), intro/outro "
        "(fade_in, fade_out, blur_in), layout (dual_view), and the wow pack: speaker cut-out effects (All-Access: portrait, "
        "color_pop, bg_swap, sticker_outline, freeze_pop, text_behind, neon_outline, echo, spotlight, subject_push; slower, ~0.1 s/frame the first time, not "
        "with dual_view) and word_pop (emphasis words as animated stickers). Keep it to one look plus 2-3 "
        "motion/accents. With segments, applied to every segment.")
    background: str | None = Field(None, description="bg_swap only: path of an image to use as the new background "
                                                     "instead of the animated brand-colored gradient")
    transition: str | None = Field(
        None, description="Segments only: transition between segments instead of a hard cut (fade, fadeblack, "
                          "fadewhite, wipeleft, slideup, circleopen, radial, pixelize, zoomin, dissolve, hblur, "
                          "smoothleft, whip, zoom_through, glitch_cut, smash, blur_push, white_flash, leak), 0.1-0.5 s each.")
    sfx: bool = Field(False, description="Sound effects matched to the effects and transitions: a hit or pop on each "
                      "accent (one per key word), whooshes on transitions and zoom_intro, a downlifter on fade_out, a heavy "
                      "whoosh on the opener join. Levels sit under the speech; repeats get quieter.")
    sounds: list[tuple[str, float | str]] = Field(
        default_factory=list, description="Extra sound cues [name, when]: when is seconds in the output, or a word/phrase "
        "spoken in the clip (its first occurrence), e.g. [\"scratch\", \"wait\"], [\"ding\", 12.5]. riser and "
        "downlifter end on the cue; the rest peak on it. Names: see styles().")
    music: str | None = Field(None, description="Path of a music file for a bed under the clip: looped/trimmed to length, "
                              "levelled 10 LU under the speech, ducked a further 8 dB while words are spoken, faded in and out. "
                              "Use music you have the rights to.")
    motion: list[Literal["headline", "captions", "numbers", "stamps", "all"]] = Field(
        default_factory=list, description="(All-Access) HyperFrames motion-graphics layer (9:16 only, +1-3 min render): headline = the "
        "title as an animated two-line serif headline over the first seconds (replaces hookcut's title bar); captions = "
        "word captions with the emphasis words in blue boxes (replaces hookcut's captions); numbers = a counting big "
        "number for each emphasis phrase that contains a digit (only digits really spoken); stamps = the last "
        "emphasis phrase stamped on screen. 'all' = all four. Put the key phrases in `emphasis`, written as spoken.")
    motion_tone: Literal["blue", "red"] = Field(
        "blue", description="Headline accent colour: red for problem / bad-news hooks, blue for answers and wins")
    hf_captions: str | None = Field(
        None, description="(All-Access) Name of a HyperFrames caption-style component (hf_catalog(tag='caption-style')) used "
        "instead of hookcut's captions. 9:16 only. Cannot be combined with motion 'captions'/'all'.")
    opener: str | None = Field(None, description="Path of a shot to put before the clip, e.g. the file from "
                               "generate_shot (an AI orbit / effect shot made from the clip's first frame)")
    opener_transition: str = Field("whip", description="Transition from the opener into the clip (any transition name)")
    score: int | None = Field(None, description="Your 0-100 virality score (saved to the manifest)")
    reason: str | None = Field(None, description="Why this clip works (saved to the manifest)")
    description: str | None = Field(None, description="Ready-to-post caption with hashtags (saved to the manifest)")

    @model_validator(mode="after")
    def _range(self):
        if self.motion:
            licence.require("Clip.motion")
        if self.hf_captions:
            licence.require("Clip.hf_captions")
        for e in self.effects:
            if e in effects.CUTOUT:
                licence.require(f"effect {e!r}")
        if self.hf_captions and {"captions", "all"} & set(self.motion):
            raise ValueError("hf_captions and motion 'captions'/'all' both draw captions; use one")
        effects.check(self.effects, self.transition)
        audio.check([n for n, _ in self.sounds])
        if self.music and not media.local_path(self.music).is_file():
            raise ValueError(f"music {self.music!r} is not a file")
        effects.check([], self.opener_transition)
        if self.opener and not media.local_path(self.opener).is_file():
            raise ValueError(f"opener {self.opener!r} is not a file")
        if "dual_view" in self.effects and any(e in effects.CUTOUT for e in self.effects):
            raise ValueError("dual_view cannot be combined with the speaker cut-out effects "
                             f"({', '.join(effects.CUTOUT)})")
        if self.transition and not self.segments:
            raise ValueError("transition needs segments (it joins them)")
        if self.segments:
            if self.start is not None or self.end is not None:
                raise ValueError("give either segments or start/end, not both")
            if any(b - a < 0.5 for a, b in self.segments):
                raise ValueError("every segment needs end > start + 0.5")
        elif self.start is None or self.end is None or self.end - self.start < 0.5:
            raise ValueError("give start and end (end > start + 0.5), or segments")
        return self


def _kinds(c) -> set:
    return set(hyper.KINDS) if "all" in c.motion else set(c.motion)


def _with_opener(fn, c, meta, words, clip, out, *rest) -> dict:
    kinds = _kinds(c)
    plain_clip, plain_rest = clip, rest
    on = bool(kinds or c.hf_captions) and rest[2] == "9:16"  # motion is 9:16 only; other aspects keep hookcut's own title/captions
    if on and "headline" in kinds:
        clip = {**clip, "show_title": False}  # the HyperFrames headline replaces hookcut's title bar
    if on and ("captions" in kinds or c.hf_captions):
        rest = (*rest[:-1], False)  # last arg is show_captions
    r = fn(meta, words, clip, out, *rest)
    cw = r.pop("_words", None) or []
    if kinds or c.hf_captions:
        try:
            r["warnings"] = [*r.get("warnings", []), *hyper.apply(out, {**clip, "motion": sorted(kinds)}, cw, render._dur(out), rest[2])]
        except Exception as e:  # never ship a clip whose title/captions were switched off for a layer that failed
            if (clip, rest) != (plain_clip, plain_rest):
                r = fn(meta, words, plain_clip, out, *plain_rest)
                r.pop("_words", None)
            r["warnings"] = [*r.get("warnings", []), f"motion graphics not added ({str(e)[-300:]}); "
                             "rendered with hookcut's own title and captions instead"]
    if c.opener:
        body = out.with_name(out.stem + "-body.mp4")
        out.rename(body)
        try:
            r["duration"] = render.prepend(media.local_path(c.opener), body, out, c.opener_transition, c.sfx)
        except Exception as e:  # keep the finished clip; report the opener failure instead of losing the render
            body.replace(out)
            r["warnings"] = [*r.get("warnings", []), f"opener not added: {e}"]
            return r
        except BaseException:
            body.replace(out)
            raise
        body.unlink()
        r["opener"] = c.opener
    return r


@tool
async def generate_shot(video_id: str, t: float, preset: str, duration: int = 5, focus_x: float = 0.5,
                        prompt: str | None = None) -> str:
    """AI wow shot (Higgsfield-style) from the source frame at t seconds, via fal.ai: camera moves (orbit_right,
    orbit_left, spiral_in, push_in, pull_out, reveal_orbit) or effects (thunder_god, holy_wings, figurine, ...; see
    styles). Costs money (~$0.20-0.40 per 5 s shot) and takes 1-5 minutes. focus_x (0-1) picks the 9:16 crop center.
    Returns a 1080x1920 mp4; pass its path as a clip's `opener` in render_clips (use t = the clip's start)."""
    meta, _ = _need(video_id)
    if preset not in genshot.PRESETS:  # before preset goes into a file name
        raise ValueError(f"unknown preset {preset!r}; valid: {', '.join(genshot.PRESETS)}")
    d = render.out_dir(meta) / "shots"
    d.mkdir(parents=True, exist_ok=True)
    tag = hashlib.sha1(json.dumps([t, focus_x, duration, prompt]).encode()).hexdigest()[:6]
    stem = f"{preset}-{t:.1f}s-{tag}"  # same inputs -> same file (resumes/reuses a paid shot); new inputs never overwrite
    jpg = await asyncio.to_thread(genshot.frame_from_video, meta["path"], t, d / f"{stem}.jpg", focus_x=focus_x)
    r = await asyncio.to_thread(genshot.generate, str(jpg), preset, d / f"{stem}.mp4", prompt, duration)
    return json.dumps({**r, "windows_path": media.win_path(Path(r["file"]))}, indent=1)


@tool
async def render_clips(video_id: str, clips: list[Clip], style: str = "", brand: str | None = None,
                       aspect: Aspect = "9:16", tighten: bool = True,
                       remove_fillers: bool = True, captions_on: bool = True) -> list:
    """Render clips to MP4 (H.264, -14 LUFS, faststart). style: caption preset (see styles); default is the
    brand's style or 'bold'. brand: a saved brand kit name (All-Access). Each clip may override style/aspect and carry a
    variant tag, so one call can render a whole A/B pack. tighten: cut pauses over 0.5 s. remove_fillers: cut
    um/uh. Returns file paths, warnings and a contact sheet (one column per clip) to review."""
    if brand:
        licence.require("brand kits")
    meta, words = _need(video_id)
    kit = _brand(brand) if brand else {}
    plans = []
    for c in clips:
        name = c.style or style or kit.get("style") or "bold"
        plans.append((c, name, captions.get_style(name), c.aspect or aspect))  # validates styles up front
    d = render.out_dir(meta)
    outs = render.reserve(d, [(c.title, c.variant) for c in clips])
    jobs = []
    for (c, _, st, asp), out in zip(plans, outs):
        fn = render.render_multi if c.segments else render.render
        jobs.append(asyncio.wrap_future(RENDER.submit(
            _with_opener, fn, c, meta, words, c.model_dump(), out, st, kit, asp, tighten, remove_fillers, captions_on)))
    done = []
    try:
        done = await asyncio.gather(*jobs, return_exceptions=True)
    finally:  # failed or cancelled: drop partial files and release the reserved index
        for i, out in enumerate(outs):
            if i >= len(done) or isinstance(done[i], BaseException):
                out.unlink(missing_ok=True)
                out.with_suffix(".jpg").unlink(missing_ok=True)
    results, ok = [], []
    for (c, name, _, asp), out, r in zip(plans, outs, done):
        if isinstance(r, BaseException):
            results.append({"title": c.title, "variant": c.variant, "error": str(r) or type(r).__name__})
        else:
            r = {"title": c.title, "variant": c.variant, "style": name, "aspect": asp,
                 "effects": c.effects, "transition": c.transition, **r}
            results.append(r)
            ok.append((c, r))
    if ok:
        render.write_manifest(d, [{**c.model_dump(exclude_none=True), **r, "video": meta["title"], "brand": brand}
                                  for c, r in ok])
    out = [json.dumps({"output_dir": str(d), "windows_dir": media.win_path(d), "clips": results}, indent=1)]
    if ok:
        try:
            out.append(Image(data=await asyncio.to_thread(render.sheet, [r for _, r in ok]), format="jpeg"))
        except Exception as e:  # the clips exist; never lose the paths over a preview image
            out.append(f"(contact sheet unavailable: {e})")
    return out


@tool
async def hf_catalog(query: str = "", tag: str | None = None, limit: int = 30) -> str:
    """Search the HyperFrames registry (blocks and components). Use it to pick a caption style for a clip's
    hf_captions (tag='caption-style') or to find animated blocks. Returns name, type, tags, size, description."""
    return json.dumps(await asyncio.to_thread(hyper.catalog, query, tag, limit), indent=1)


@tool
def styles() -> str:
    """List caption presets, video effects, transitions and saved brand kits."""
    rows = [f"- {k}: {v['desc']} (font {v['font']})" for k, v in captions.STYLES.items()]
    kits = sorted(p.stem for p in (media.HOME / "brands").glob("*.json"))
    return ("Caption styles:\n" + "\n".join(rows) + "\nAliases: " +
            ", ".join(f"{a}->{b}" for a, b in captions.ALIASES.items()) +
            "\n\nEffects (clip.effects, applied in order):\n" +
            "\n".join(f"- {k}: {v[0]}" + (" (All-Access)" if k in effects.CUTOUT else "")
                       for k, v in effects.EFFECTS.items()) +
            "\n\nTransitions (clip.transition, 0.25-0.4 s, segments only):\n" +
            "\n".join(f"- {k}: {v}" for k, v in effects.TRANSITIONS.items()) +
            "\n\nSounds (clip.sfx=true places them automatically; clip.sounds adds [name, seconds or word]):\n" +
            "\n".join(f"- {k}: {v}" for k, v in audio.SOUNDS.items()) +
            "\n\nAI shots (generate_shot, fal.ai, paid; use as a clip's opener):\n" +
            "\n".join(f"- {k}: {v['description']} (~${v['est_cost_usd']:.2f} per 5 s)" for k, v in genshot.PRESETS.items()) +
            "\n\nHyperFrames motion layer (All-Access; 9:16, +1-3 min per clip): clip.motion = headline | captions | numbers | stamps "
            "| all (motion_tone blue/red), or clip.hf_captions = a caption-style name from hf_catalog(tag='caption-style')"
            "\n\nBrand kits (All-Access): " + (", ".join(kits) or "none yet (save_brand)"))


def _brand(name: str) -> dict:
    p = media.HOME / "brands" / f"{media.slug(name)}.json"
    if not p.exists():
        raise ValueError(f"No brand kit {name!r}; create it with save_brand")
    return json.loads(p.read_text())


@tool
def save_brand(name: str, accent: str | None = None, style: str | None = None, handle: str | None = None,
               logo: str | None = None, font: str | None = None, font_file: str | None = None,
               emphasis_color: str | None = None, title_bg: str | None = None, title_fg: str | None = None,
               progress_bar: bool | None = None) -> str:
    """(All-Access) Save (or update) a reusable brand kit. accent: #RRGGBB for the active word, pill and progress bar.
    style: default caption preset. handle: e.g. '@yourname' watermark. logo: PNG path (top-right).
    font + font_file: font family name and its .ttf path to override the caption font.
    title_bg / title_fg: hook title box and text colors."""
    licence.require("brand kits")
    kit = {}
    try:
        kit = _brand(name)
    except ValueError:
        pass
    for k, v in {"accent": accent, "emphasis_color": emphasis_color, "title_bg": title_bg, "title_fg": title_fg}.items():
        if v:
            captions.color(v)  # validates
            kit[k] = v.lstrip("#").upper()
    if style:
        captions.get_style(style)
        kit["style"] = style
    if logo:
        p = media.local_path(logo)
        if not p.is_file():
            raise FileNotFoundError(p)
        kit["logo"] = render.copy_logo(str(p), name)
    if font_file:
        p = media.local_path(font_file)
        if not p.is_file() or p.suffix.lower() not in (".ttf", ".otf"):
            raise ValueError("font_file must be an existing .ttf or .otf")
        kit["font_file"] = str(p)
    kit.update({k: v for k, v in {"handle": handle, "font": font}.items() if v})
    if progress_bar is not None:
        kit["progress_bar"] = progress_bar
    p = media.HOME / "brands" / f"{media.slug(name)}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(kit, indent=1))
    return f"Saved brand kit {name!r}: {json.dumps(kit)}"


def main():
    a = sys.argv[1:]
    if a[:1] == ["login"]:
        if len(a) != 2:
            sys.exit("usage: hookcut-mcp login <key>")
        try:
            licence.login(a[1])
        except ValueError as e:
            sys.exit(f"Licence key rejected: {e}")
        print(licence.status())
        return
    if a[:1] == ["licence"]:
        print(licence.status())
        return
    media.HOME.mkdir(parents=True, exist_ok=True)
    mcp.run()


if __name__ == "__main__":
    main()

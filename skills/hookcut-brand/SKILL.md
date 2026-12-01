---
name: hookcut-brand
description: Set up or change a hookcut-mcp brand kit (accent color, logo, @handle, font, title colors, default caption style) and render a style sampler so the user can pick a look. Use when the user wants their clips branded, mentions logo/colors/handle/watermark/font for clips, or asks which caption style to use.
---

# Brand kit + style sampler

Brand kits (`save_brand`, `render_clips(brand=...)`) are All-Access. Without a licence key they fail with "brand kits is
part of All-Access": tell the user to get a key at https://cancelyoursaas.com/#pricing and run
`uvx hookcut-mcp login <key>` (or set `CANCELYOURSAAS_KEY`); the 7 caption styles stay free without a brand.

## Steps

1. Ask only for what is missing (one question, all at once): brand name, accent color (#hex), @handle,
   logo PNG path (transparent background works best), and the vibe (business, entertainment, educational,
   gaming). Fonts are optional: a family name plus its .ttf path.
2. `save_brand(name, accent, handle, logo, style, ...)`. Notes:
   - A dark accent (purple, navy, deep red) is fine: Hookcut keeps it on the pill, glow, logo badge and
     progress bar and keeps highlight text bright for readability.
   - `emphasis_color` colors keywords; pick one that contrasts with the accent.
   - `title_bg` / `title_fg` set the hook title box (white box + dark text is the safest).
   - Turn off the bar with `progress_bar: false`.
3. **Sampler.** Take one 8-12 s moment from a video the user already ingested and render it once per candidate
   style in ONE `render_clips` call (`variant` = style name, same `title`, `brand` = the new kit):
   - business/podcast: `bold`, `pill`, `clean`
   - entertainment: `pop`, `bold`, `neon`
   - educational: `soft`, `karaoke`, `clean`
4. Show the contact sheet, recommend one with a reason, and save it as the kit's default: `save_brand(name, style=...)`.

## Style cheat sheet

| Style | Use for |
|---|---|
| `bold` | Business podcasts, founder interviews, the safe default |
| `pop` | Comedy, reactions, high energy |
| `pill` | Brands that want their color on screen |
| `neon` | Gaming, music, nightlife, dark footage |
| `karaoke` | Educational, longer sentences, language learning |
| `clean` | LinkedIn, B2B, documentary, serious topics |
| `soft` | Lifestyle, wellness, calm talking heads |

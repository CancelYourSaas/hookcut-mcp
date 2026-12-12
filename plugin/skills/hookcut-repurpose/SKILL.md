---
name: hookcut-repurpose
description: Repurpose a clip or a video into a per-platform pack with hookcut-mcp - TikTok, Instagram Reels, YouTube Shorts, LinkedIn and X - with the right aspect ratio, caption style, length and post copy for each. Use when the user asks to repurpose content, make versions for each platform, or post to multiple channels.
---

# Platform pack

One moment, packaged per platform. hookcut-mcp renders; you adapt length, framing, style and copy.

## Defaults per platform

| Platform | Aspect | Style | Sweet spot | Title | Copy |
|---|---|---|---|---|---|
| TikTok | 9:16 | `bold` or `pop` | 20-35 s | full clip | short, curiosity, 3-5 hashtags |
| Reels | 9:16 | `bold` or brand style | 15-30 s | full clip | 1-2 lines + 3-5 hashtags |
| YouTube Shorts | 9:16 | `bold` | 30-55 s | full clip | title-like first line, 2-3 hashtags incl. #shorts |
| LinkedIn | 4:5 | `clean` | 30-90 s | first 5 s (`title_seconds: 5`) | 3-5 line insight post, no hashtag spam, a question at the end |
| X | 16:9 or 1:1 | `clean` or `karaoke` | 20-45 s | full clip | one punchy line |

These are starting points, not platform limits. If the user has a brand kit, keep its style for TikTok/Reels/Shorts
and only switch to `clean` where the audience is professional.

## Steps

1. Get the moment (`video_id`, `start`, `end`) from the manifest or the hookcut-clip skill.
2. Trim per platform on sentence boundaries: the LinkedIn cut may run longer to include context, the TikTok cut
   starts on the hook line.
3. ONE `render_clips` call, one clip per platform, `variant` = platform name (`tiktok`, `reels`, `shorts`,
   `linkedin`, `x`), per-clip `aspect`, `style`, `title_seconds`. Put the platform copy in `description`.
4. Check the contact sheet: in 16:9 and 1:1 the whole frame is shown, so check nothing important is cropped;
   in 4:5 check the title does not cover the face.
5. Report a table: platform, file, duration, and the ready-to-paste post text per platform.

Never post or schedule anything yourself; the user uploads.

# Sound effects

Rendered once with [earshot](https://github.com/Leonxlnx/earshot) (MIT). Per its README, everything earshot renders
"belongs to whoever rendered it: free for any use, commercial too, without credit". The learned designs come from
CC0 / public-domain recordings (credited in earshot's `earshot/data/*/CREDITS.md`); no recording is redistributed here.

| file | earshot id | render args (48 kHz, peak -1 dBFS) | level |
|---|---|---|---|
| whoosh.flac | `whoosh_fast/crisp` | dur=0.6, apex=0.22 | -21 LUFS M-max |
| whip.flac | `whoosh_fast/whip` | defaults | -20 LUFS M-max |
| zoom.flac | `whoosh_fast/reverse` | defaults | -21 LUFS M-max |
| swoosh_in.flac | `swoosh/in` | defaults | -22 LUFS M-max |
| big_whoosh.flac | `whoosh_big/thump` | defaults | -20 LUFS M-max |
| glitch.flac | `glitch/hit` | defaults | -22 LUFS M-max |
| hit.flac | `cut_hit/punch` | defaults | -19 LUFS M-max |
| impact.flac | `pro_impact/short` | defaults | -17 LUFS M-max |
| boom.flac | `pro_sub_drop/quick` | defaults | -18 LUFS M-max |
| pop.flac | `ui_pop/soft` | defaults | -21 LUFS M-max |
| pop2.flac | `pro_pop/thup` | defaults | -21 LUFS M-max |
| shutter.flac | `shutter/dslr` | defaults | peak -3 dBFS |
| riser.flac | `riser/dark` | defaults | -21 LUFS M-max |
| downlifter.flac | `downlifter/tape` | defaults | -24 LUFS M-max |
| ding.flac | `pro_notify/ding_2045` | defaults | -24 LUFS M-max |
| scratch.flac | `record/scratch` | defaults | -18 LUFS M-max |
| click.flac | `pro_click/snap` | defaults | peak -3 dBFS |

Bank ids render with `earshot.forge.bank.render(id, ...)` (seed None: the delivered take), catalogue ids (`swoosh/in`, `record/scratch`) with `earshot.sounds.registry.render(id, seed=0)`. Each file was then gained to its level (ebur128 momentary max), except the two transients, which were set by peak.

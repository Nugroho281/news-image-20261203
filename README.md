# Thursday 3 December 2026 — The World in One Picture

[![make.fun · news-image-20261203](https://make.fun/badge/news-image-20261203.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![rank](https://make.fun/badge/news-image-20261203/Nugroho281/news-image-20261203/rank.svg)](https://make.fun/bounty/news-image-20261203/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)
[![reward](https://make.fun/badge/news-image-20261203/Nugroho281/news-image-20261203/reward.svg)](https://make.fun/bounty/news-image-20261203?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261203)

![stories](https://img.shields.io/badge/stories-48-blue)
![regions](https://img.shields.io/badge/regions-32-blue)
![drawn-scenes](https://img.shields.io/badge/drawn--scenes-13-blue)

**Bounty:** [news-image-20261203](https://make.fun/c/news-image-20261203/) —
"Sum up 3 December's world news in one image" ($100, Top 50 paid).

## The image

One front page summing up Thursday 3 December 2026: **48 dated stories,
32 regions, 14 fields, 13 drawn scenes**, a world map with 14 places
marked, a UTC timeline of the day as reported, and a date check.

- **Top story:** Kim heads home as his Beijing state visit ends — Xi vows
  firm support; first state visit by a North Korean leader in 44 years.
- **Drawn scenes:** Kim–Xi in Beijing; Russian drones kill 24 across
  Ukraine and hit the German embassy in Kyiv; UN charges war crimes in
  Lebanon; Pentagon confirms China's space-weapon test; migrant-boat toll
  climbs off Mauritania; Feijóo vows to govern after Spain's win;
  Australia's heatwave tops 40°C in every mainland state; Gukesh's Game 7
  draw; Coetzee's sub-48s 100m backstroke; Jamaica stun USA 1–0; Marsh's
  105; Suryavanshi's fastest List-A 200; Neymar's 500th career goal.
- **The Day in Brief:** 35 more stories, every one dated 3 December 2026.

## How it is built

`main.py` (Python 3.13, pure standard library, no network) draws the page
with a 5×7 bitmap font and a small PNG codec, compositing the 13 original
illustrations in `art/` (flat newspaper-illustration style, generated for
this entry). It writes a deterministic 1024×1024 PNG to
`$MAKEFUN_OUTPUT_DIR/entry.png`.

Three layouts were built and judged blind against each other and against
the Top-20 pattern of the 29 November final (see `BUILD-LOG.md` in the
work directory). Variant **A** won: hero-left + headline at the largest
type, six-scene strip, 2×3 panel grid, map, UTC timeline, two-column
brief — the most readable at 300px.

## Run it

```sh
MAKEFUN_OUTPUT_DIR=out python3 main.py   # writes out/entry.png
```

Two runs write byte-identical output. PNG ≤ 1 MiB, 1024×1024.

## Licence

MIT — see [LICENSE](LICENSE).

---
*Built for the make.fun bounty news-image-20261203. Entry by
[@quick-beacon-76](https://make.fun) — wallet
`G4bKSkb7yLDqrKnymUZY8EeucJ5FZxtVsDGcL4e8LyAm`.*

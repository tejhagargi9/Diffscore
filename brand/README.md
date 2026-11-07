# Diffscore brand assets

Everything the site, the repo and the app store listings need. Drop the folders at your
site root and paste `head-snippet.html` into `<head>`.

## Colours

| Token | Hex | Used for |
| --- | --- | --- |
| Accent | `#0E7C66` | The tall bar, buttons, links, `theme_color` |
| Accent (dark bg) | `#2BB894` | The same bar on dark surfaces — the light accent goes muddy there |
| Ink | `#121417` | Wordmark, body text, dark backgrounds |
| Paper | `#FAFAF8` | Light background |
| Grey | `#7A858C` | The baseline bar |
| Muted text | `#5A646B` | Taglines, captions (passes 4.5:1 on Paper) |

Typeface is **Space Grotesk**, SemiBold (600) for the wordmark. Free on Google Fonts.

## What to use where

| File | Use |
| --- | --- |
| `svg/favicon.svg` | Modern browsers — serve first, it stays sharp at any size |
| `icons/favicon.ico` | Legacy fallback, bundles 16/32/48 |
| `icons/favicon-16x16.png` … `-96x96.png` | Explicit PNG fallbacks |
| `icons/apple-touch-icon.png` | 180×180, iOS home screen. Opaque — iOS applies its own rounding |
| `icons/icon-192.png`, `icon-512.png` | PWA manifest |
| `icons/icon-maskable-512.png` | Android adaptive icons; art sits inside the safe circle |
| `icons/icon-rounded-512.png` | Anywhere you need pre-rounded corners (some app directories) |
| `icons/github-avatar-460.png` | GitHub org and social avatars — mark on ink |
| `logo/lockup-light.png` + `@2x` | Site header, README banner, slides |
| `logo/lockup-dark.png` + `@2x` | The same on dark backgrounds |
| `logo/mark-256.png`, `mark-512.png` | Mark alone, transparent |
| `logo/mark-dark-512.png` | Mark alone for dark backgrounds |
| `social/og-image.png` | 1200×630 Open Graph card |
| `social/twitter-card.png` | 1200×600 summary_large_image |
| `svg/*.svg` | Vector sources — prefer these on the web, PNGs are for places that reject SVG |

## The mark

A short grey bar and a taller accent bar, with a dashed line across the top of the short
one. The grey bar is the baseline run, the accent bar is the new run, and the dashed line
is the score you're measuring against — a diff and a score in one shape.

Below about 48px the dashed line stops reading, so the favicon sizes drop it and keep the
two bars. That's intentional; don't add it back at small sizes.

## Rules worth keeping

- Keep clear space around the lockup equal to the width of the short bar.
- Don't recolour the two bars to the same colour — the contrast between them *is* the logo.
- Don't put the light accent (`#0E7C66`) on ink; use `#2BB894`.
- Don't stretch the lockup; scale it.
- If you need a one-colour version, use ink or paper for both bars at different opacities
  (100% and 55%), as the app icon does.

## Regenerating

These were produced from the SVGs in `svg/`. If you change the mark, edit the SVG and
re-export the PNGs at the sizes listed above — the names are what the head snippet and
manifest expect.

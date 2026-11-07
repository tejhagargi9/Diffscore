# Diffscore — UI Design Language

Reference extracted from the live stylesheets of **brainstack.space** and **vercel.com/home** on Nov 7, 2026.
All values below are real, pulled from the shipped CSS — not estimates.

---

## 1. What each site actually does

**brainstack.space** — Next.js + Tailwind v4. Warm paper light theme, indigo accent, Inter + JetBrains Mono.
Marketing site for a RAG company-brain product. Default light, no dark mode shipped.
Its character comes from three things: a warm-tinted neutral ramp, hairline borders instead of shadows,
and per-word blur-in text reveals.

**vercel.com/home** — Geist design system. Hue-less pure grays on a 100–1000 scale, `.dark` class
toggle, GeistSans + Geist Mono (plus five pixel display faces). Default light.
Its character: 1px rings drawn as `box-shadow` rather than `border`, 6px radii, 960px content column,
and near-total absence of color until a status needs it.

Both are restrained. Neither uses glassmorphism, neon glow, or heavy gradients.

---

## 2. Color

### brainstack — warm neutrals (`#faf9f7` family)

The neutrals are *not* gray. They carry a yellow-brown cast, which is what makes the page read
as paper rather than as a dashboard.

```css
--tone-canvas:  #faf9f7;   /* page background */
--tone-raised:  #f4f2ee;   /* recessed/alt band */
--tone-surface: #ffffff;   /* cards */

--ink-900: #1b1b1a;        /* headings            (text-primary) */
--ink-800: #2e2d2a;        /* body                               */
--ink-500: #6b6862;        /* secondary           (text-muted)   */
--ink-400: #9a958c;        /* labels, eyebrows    (text-subtle)  */

--line-soft:   #e6e2d9;    /* default border      (border-border) */
--line-strong: #d3cec2;    /* emphasis border                     */
```

Accent is stock Tailwind indigo, `--color-accent: var(--accent-600)` = `#4f46e5`:

```
50 #eef0ff · 100 #e0e3ff · 200 #c6ccff · 300 #a3abff · 400 #7f86f8
500 #5b60e8 · 600 #4f46e5 · 700 #4338ca · 800 #3730a3 · 900 #312e81
```

Semantics, one value each — no scales:

```css
--ok-500:   #16a34a
--err-500:  #dc2626
--warn-500: #d97706
--info-500: #2563eb
```

### Vercel — hue-less, 100→1000, dual-value

Every token is stored as a bare HSL triplet in a `*-value` variable, then composed.
That is what lets them do alpha variants without a second palette:

```css
--ds-gray-100: hsla(var(--ds-gray-100-value), 1);
```

Light / dark pairs for gray (L% only — hue and saturation are always 0):

| Token | Light | Dark |
|---|---|---|
| gray-100 | 95% | 10% |
| gray-200 | 92% | 12% |
| gray-300 | 90% | 16% |
| gray-400 | 92% | 18% |
| gray-500 | 79% | 27% |
| gray-600 | 66% | 53% |
| gray-700 | 56% | 56% |
| gray-800 | 49% | 49% |
| gray-900 | 30% | 63% |
| gray-1000 | 9% | 93% |

Two details in that ramp are deliberate. `gray-700` and `gray-800` hold the **same** lightness in both
themes — they are the theme-invariant mid greys, safe for a border or an icon that must not shift.
And the ramp is monotonic except `300 → 400` (90% → 92%), which exists so a hover border can be
*lighter* than the resting one in light mode.

Backgrounds are separate from grays:

```css
--ds-background-100-value: 0,0%,100%;  /* light */  /* dark: 0,0%,4% */
--ds-background-200-value: 0,0%,98%;   /* light */  /* dark: 0,0%,0% */
```

Seven accent hues (`blue amber red pink purple green teal`), each with the full
100–1000 ramp in both themes — roughly 70 declarations per hue. Blue 100 is `#f0f7ff` light,
`#06193a` dark.

### Theming mechanism — copy Vercel's, not brainstack's

```css
:root, :host, .light-theme, .dark .invert-theme { /* light values */ }
.dark, .dark-theme, .invert-theme              { /* dark values  */ }
```

`.invert-theme` is the clever part: it flips a subtree relative to its parent, so a dark
callout inside a light page needs one class, not a duplicated token set. **Use this.** Diffscore has
an obvious need for it — a dark code/output panel inside a light run-detail page.

---

## 3. Typography

| | brainstack | Vercel |
|---|---|---|
| Sans | Inter (variable) | GeistSans (variable) |
| Mono | JetBrains Mono | Geist Mono |
| Weights in use | 500 / 600 / 700 | 400–600 |
| Heading weight | `600` — never 700 on headings | 500–600 |
| Heading tracking | `-0.025em` (`tracking-tight`) | tight on display sizes |
| Eyebrow tracking | `0.1em` (`tracking-widest`) | — |

brainstack's type scale is Tailwind's default with explicit ratio line-heights:

```
xs .75rem/1       sm .875rem/1.43   base 1rem/1.5     lg 1.125rem/1.56
xl 1.25rem/1.4    2xl 1.5rem/1.33   3xl 1.875rem/1.2  4xl 2.25rem/1.11
5xl 3rem/1        6xl 3.75rem/1     7xl 4.5rem/1
```

**The two typography moves worth stealing:**

1. **Hero gets a custom size, not a scale step.**
   `text-[2.6rem] leading-[1.08] font-semibold tracking-tight` then `sm:text-5xl lg:text-6xl`.
   Line-height 1.08 is tighter than any scale default, and it is why the hero looks composed.

2. **The eyebrow label.**
   `text-[10px] font-semibold tracking-widest uppercase text-subtle` — or `text-[11px]`.
   Ten-pixel type works *only* at weight 600 with 0.1em tracking. This single pattern does
   most of the work of making a page look designed.

Headlines end in a period. `Your company's second brain.` · `A demo is a claim. A number is proof.`

---

## 4. Layout

```
brainstack: max-w-6xl (72rem / 1152px), px-6 gutter, header h-16
Vercel:     960px primary column, 600px prose column, --header-height: 64px
```

Container ramp (brainstack, Tailwind v4 defaults):
`xs 20rem · sm 24rem · md 28rem · lg 32rem · xl 36rem · 2xl 42rem · 3xl 48rem · 4xl 56rem · 5xl 64rem · 6xl 72rem`

**Prose stays at 600–624px even when the page is 960–1152px.** Vercel has 66 separate
`max-width:600px` rules. Wide shell, narrow text.

### The sticky header, exactly

```html
<header class="sticky top-0 z-40 border-b backdrop-blur transition-all duration-300
               border-transparent bg-surface/60">
  <div class="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-6">
```

The border starts `transparent` and the class list is built dynamically — it becomes visible on
scroll. `bg-surface/60` plus `backdrop-blur` with no border is what makes the top of the page
feel open instead of boxed.

### Section rhythm

`mt-3` headline after eyebrow · `mt-5` after hero eyebrow · `mt-8` / `mt-14` between blocks.
Sections are numbered `01 / 02 / 03` in mono.

---

## 5. Components

### Radii — pick a scale and hold it

| | Value | Used for |
|---|---|---|
| Vercel `--geist-radius` | **6px** | buttons, inputs, everything interactive |
| Vercel `--geist-marketing-radius` | **8px** | marketing surfaces |
| brainstack | **0.75rem (12px)** | icon tiles, inputs |
| brainstack | **1rem (16px) / 2xl** | cards — the dominant value |
| brainstack | **1.5rem (24px) / 3xl** | one feature panel |
| both | **9999px** | pills, badges, progress bars |

Vercel radii frequency: `6px` ×12, `12px` ×12, `8px` ×6, `.375rem` ×9, `.25rem` ×14.
Product chrome is 6px. Marketing is 8–12px.

### Borders — Vercel's signature trick

Borders are **box-shadow rings**, not `border`. They cost no layout space and compose with elevation:

```css
--ds-shadow-border-base:   0 0 0 1px #00000014;   /* light: 8% black */
--ds-shadow-border-base:   0 0 0 1px #ffffff25;   /* dark: 14% white */
--ds-shadow-border-inset:  inset 0 0 0 1px #00000014;
--ds-shadow-small:  var(--ds-shadow-border-base), 0 1px 2px #0000000a;
--ds-shadow-medium: 0 2px 2px #0000000a, 0 8px 8px -8px #0000000a;
--ds-shadow-large:  0 2px 2px #0000000a, 0 8px 16px -4px #0000000a;
--ds-shadow-fullscreen: var(--ds-shadow-border-base), 0 1px 1px #00000005,
                        0 8px 16px -4px #0000000a, 0 24px 32px -8px #0000000f;
```

Note the alphas: `0a` is **4%**. Every shadow is almost invisible individually.

brainstack's shadows, tinted with the ink color rather than pure black:

```css
xs: 0 1px 2px   #1b1b1a0d                         /* 5%  */
sm: 0 1px 3px   #1b1b1a12, 0 1px 2px #1b1b1a0a
md: 0 4px 16px  #1b1b1a12                         /* 7%  */
lg: 0 12px 32px #1b1b1a1a                         /* 10% */
xl: 0 20px 48px #1b1b1a24                         /* 14% */
```

**Shadow color = your darkest ink, never `#000`.** That one substitution is most of the warmth.

### Card — the actual shipped class lists

```html
<!-- default card -->
<div class="relative h-full overflow-hidden rounded-2xl border border-border
            bg-surface p-6 shadow-xs">

<!-- recessed card on white -->
<div class="flex items-start gap-4 rounded-2xl border border-border bg-canvas p-5 shadow-xs">

<!-- highlighted / selected card -->
<div class="rounded-2xl border border-accent-200 bg-surface p-4 shadow-md">

<!-- inverted CTA panel -->
<div class="overflow-hidden rounded-3xl border border-border bg-primary
            text-on-primary shadow-xl">
```

Selection is signalled by **border color plus one shadow step**, never by a ring or a glow.

### The hairline grid (for stat rows)

```html
<div class="grid gap-px overflow-hidden rounded-2xl border border-white/10
            bg-white/10 sm:grid-cols-2 lg:grid-cols-4">
```

`gap-px` over a background color gives 1px dividers with zero border math. Ideal for Diffscore's
pass / fail / regressed / p-value tile row.

### Badge / pill

```html
<span class="inline-flex items-center gap-2 rounded-full border border-accent-200
             bg-accent-soft px-3 py-1 text-xs font-medium text-accent-700">
```

Three-part formula: tinted background, one-step-darker border, two-steps-darker text. Use it for
grader verdicts.

### Icon tile

`h-9 w-9` / `h-10 w-10` / `h-11 w-11` / `h-12 w-12`, `rounded-xl`, centered, three variants:
`bg-accent-soft text-accent` (quiet) · `bg-primary text-on-primary` (strong) ·
`border-border bg-surface text-subtle` (neutral).

### Control heights

Vercel: `32px` (sm) · `36px` · `40px` (default) · `48px` (lg), at 26 / 17 / 22 / 15 occurrences
respectively. Use 32 / 40 / 48 and skip 36.

### Nav link with underline wipe

```html
<a class="group relative flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm
          font-medium text-muted transition hover:text-primary">
  Features
  <span class="absolute inset-x-3 -bottom-px h-px origin-left scale-x-0 bg-accent
               transition-transform duration-300 group-hover:scale-x-100"></span>
</a>
```

`inset-x-3` matches `px-3` so the rule spans the text, not the hit area.

---

## 6. Depth and texture

Both sites separate surfaces with **1px lines and 4–10% shadows**. No glass, no neon.

Three decorative effects, all optional:

**Aurora blobs** (brainstack) — large blurred accent circles behind the hero, drifting slowly:

```html
<div class="bs-aurora absolute -top-32 -left-24 h-96 w-96 rounded-full
            bg-accent-100 opacity-50 blur-3xl"></div>
<div class="bs-aurora absolute top-1/3 -right-32 h-[28rem] w-[28rem] rounded-full
            bg-accent-50 opacity-70 blur-3xl [animation-delay:-9s]"></div>
```

```css
.bs-aurora { animation: 18s ease-in-out infinite bs-aurora; }
```

An 18s period with a negative delay to desynchronise. `blur-3xl` is 64px, `blur-2xl` is 40px.

**Cursor-tracking card glow** (brainstack):

```css
.bs-glow-card { position: relative; overflow: hidden; }
.bs-glow-card::before {
  content: ""; position: absolute; inset: 0;
  border-radius: inherit; opacity: 0; transition: opacity .4s;
  background: radial-gradient(380px circle at var(--glow-x,50%) var(--glow-y,50%),
    color-mix(in srgb, var(--accent-400) 14%, transparent), transparent 65%);
}
```

JS sets `--glow-x` / `--glow-y` from pointer position. 14% accent — subtle.

**Dot grid** (Vercel):

```css
background-image: radial-gradient(var(--accents-2) 1px, transparent 1px),
                  radial-gradient(var(--accents-2) 1px, transparent 1px);
```

Two offset layers. `--accents-2` is `#eaeaea` light / `#333` dark.

---

## 7. Motion

```css
--default-transition-duration: .15s;
--default-transition-timing-function: cubic-bezier(.4, 0, .2, 1);
```

| Duration | Use |
|---|---|
| **150ms** | color, background, opacity on hover — the default |
| **300ms** | transforms, underline wipes, header state change |
| **400ms** | card glow fade in and out |
| **500–700ms** | entrance reveals, panel slides |
| **18s** | ambient aurora drift |

Vercel's easing set, by frequency: `cubic-bezier(.4,0,.2,1)` ×8 (standard),
`(.32,.72,0,1)` ×4 (decisive slide), `(.16,1,.3,1)` ×3 (expo-out entrance),
`(.455,.03,.515,.955)` ×4 (in-out).

### Per-word blur reveal — brainstack's distinguishing effect

Every headline is split into words, each wrapped and animated from:

```html
<h1 class="mt-5 text-[2.6rem] leading-[1.08] font-semibold tracking-tight text-primary
           sm:text-5xl lg:text-6xl" aria-label="Your company's second brain.">
  <span aria-hidden="true" class="inline-block whitespace-pre"
        style="opacity:0; filter:blur(6px); transform:translateY(18px)">Your </span>
  ...
</h1>
```

Initial state: `opacity 0`, `blur(6px)`, `translateY(18px)`, staggered per word.

**The accessibility handling is the part to copy:** `aria-label` carries the full sentence on
the `<h1>`, and every word span is `aria-hidden="true"`, so screen readers get one clean string.
`whitespace-pre` preserves the inter-word space that `inline-block` would otherwise collapse.

---

## 8. Copy and information density

- Eyebrow, then headline ending in a period, then 1–2 short paragraphs. Repeated every section.
- Headlines assert a position: `A demo is a claim. A number is proof.`
  `An AI workspace, not a chat box.` `Watch it think.`
- Numbers are stated bare, one per claim: "serves over 100 million monthly website visits".
- Trust microcopy sits directly under the CTA pair, dot-separated:
  `No credit card · Isolated per company · Your data never trains a model`
- CTA pairing is always one filled plus one outline: `Start free` / `Book a demo`.
- Metrics render as named scores with three decimals — `Faithfulness 1.000` — which reads as
  measured rather than marketed.

---

## 9. Applying this to Diffscore

Diffscore is a measurement tool whose whole pitch is that its numbers are trustworthy. The UI has
to look careful. Decisions:

**Take from Vercel:**

- 6px radius for all product chrome (buttons, inputs, selects, table cells). Keep 12px for cards.
- Box-shadow rings instead of borders, so a table row can gain a ring on hover without reflowing.
- The `*-value` HSL token pattern, and the `.dark` / `.invert-theme` selector set. The run-detail
  view needs a dark output panel inside a light page — that is exactly what `.invert-theme` is for.
- Hue-less grays for all chrome, so the only saturated pixels on screen are verdicts.
- 960px shell, 600px for any prose (the kappa explainer, the significance tooltip).

**Take from brainstack:**

- Warm ink-tinted shadows (`#1b1b1a0d`), not black.
- The `text-[10px] font-semibold tracking-widest uppercase` eyebrow, for column headers and
  grader labels.
- `grid gap-px` hairline tile row for the run summary strip.
- The badge formula for verdicts.
- Per-word blur reveal on the landing hero only. Never inside the app.

**Do not take:**

- Aurora blobs and cursor glow anywhere past the landing page. A tool that claims statistical
  rigour should not have animated gradients behind its numbers.
- Indigo `#4f46e5` as the accent — brainstack already owns it.

### Diffscore's own palette

> **Superseded, 2026-11-07.** This section originally proposed a cool blue `#2563eb` accent on
> hue-less greys, reasoning that the brand colour must not also be a semantic colour. The actual
> brand kit (`diffscore-brand/README.md`) then settled it differently, and the brand wins. What
> is below is what shipped in `web/src/app/globals.css`.

```css
--brand:  #0e7c66;  /* accent on light ground          */
--brand:  #2bb894;  /* accent on ink — #0e7c66 goes muddy there */
--canvas: #fafaf8;  /* Paper — faintly warm             */
--fg:     #121417;  /* Ink — faintly cool               */
```

The accent is a teal-green, which collides with "improved" if both appear. The resolution is to
**have exactly one green and let it be the brand's**: `improved` *is* `--brand`. That is faithful
to the mark, which already means "the taller teal bar is the new run, and it is better". So:

```css
--improved:  var(--brand);  /* the only green in the system */
--regressed: #dc2626;
--unchanged: #7a858c;       /* brand Grey */
--untrusted: #d97706;       /* kappa < 0.6 */
```

Primary buttons stay Ink rather than brand, so the accent is not diluted by appearing on every
control. Verdicts are also encoded in form — a 3px bar in the leading cell, an arrow glyph, a
badge — so colour is never the only channel.

**One correction the brand kit needs.** It lists Grey `#7a858c` and Muted `#5a646b` side by side
under colours, which reads as though both are text colours. `#7a858c` reaches only **3.6:1** on
Paper and fails AA for anything at body size or below; `#5a646b` passes at **5.8:1**, as the kit
claims. So `#7a858c` is a graphic colour — the mark's baseline bar, dividers, the `unchanged`
verdict swatch — and never small text. The shipped ramp is:

| Role | Light | On Paper | Dark | On Ink |
| --- | --- | --- | --- | --- |
| Body | `#121417` | 17.7:1 | `#f0f3f4` | 16.6:1 |
| Secondary | `#454f57` | 8.0:1 | `#b7c0c6` | 10.0:1 |
| Labels, eyebrows, captions | `#5a646b` | 5.8:1 | `#949ea5` | 6.8:1 |
| Graphic only, never text | `#7a858c` | 3.6:1 | — | — |

Typeface is three faces: **Space Grotesk** (the brand's wordmark face) for display sizes and the
wordmark, **Inter** for body, **JetBrains Mono** for every number and identifier.

### The two screens that carry the product

1. **Run diff.** Hairline `gap-px` tile strip across the top: improved / regressed / unchanged /
   p-value / cost / latency. Then a table, 32px rows, mono for scores, and a 4px verdict bar in
   the leading cell instead of a colored row background. The p-value sentence gets prose width
   and full body size — it is the headline finding, not a footnote.

2. **Grader trust card.** Kappa as a large mono number, bias indicators as badges, and the
   `warn-500` state when kappa is below 0.6. Per the build spec this must sit beside every
   judge-based grader. Give it the `shadow-md` plus `border-accent-200` highlighted-card
   treatment — it is the thing no competitor ships, so it should be the most visually prominent
   card in the app.

---

*Raw stylesheets this was extracted from live in the session scratchpad. Re-fetch with*
*`curl -sL https://brainstack.space/_next/static/chunks/269sa0e20jjro.css` — the hash will rotate.*

# Design: Vanity Compact
**Date:** 2026-11-17 · **Status:** confirmed — locked by the user 2026-11-17
**Archetype:** Innocent (primary), inflected by Ruler/Lover on one dimension only: the reserved metal as reward · **Register:** calm structure · expressive at: Home (the bleed), the PSA 10 verdict (rose gold + sparkle)
**Grounding:** a 1950s Stratton powder compact's rose-gold lid with a mirror inside + a Ladurée macaron box's pastel ground with a single gilt line
**DNA:** Art Deco / Luxury + type voice from Playful Geometric · **Dominant axis:** colour strategy (rose gold is an event, never a default)
**Composition:** Poster Bleed (dealer hand 2 of 5: family `art-deco-luxury`, discipline `poster-bleed`, variance 8, hue 336, signature `footnote-apparatus`; seed `centering-bench|2026-11-17|0|pin:chroma=muted,hue=pink`, `scripts/dealer.mjs`)
**Pins:** hue = pink band, chroma = muted (dealer pins). Plus the research doc's settled visual decisions (user law): blush & cream light, deep plum dark, rounded bubbly shapes, a playful rounded heading face, softness from roundness and gentle shadow (no gloss or chrome), a bubbly shell around a crisp core, rose gold reserved for the moved guide and a PSA 10, the guide spec, sparkle on PSA 10 only, a miss in berry with no sparkle, no red anywhere, tabular figures, plain-spoken labels. One flagged deviation: berry *text and deep* steps use palette.mjs `balanced`, not `muted` (see Colour).

## Direction

A rose-gold compact: a soft blush-and-cream case you're happy to open, and inside it a mirror that tells the truth to 0.02 mm. The shell (Home, Scan, Unfinished, Library, Phone connect) is round, sweet and roomy. The core (the card, the eight guides, the numbers) is crisp and still. Rose gold is the clasp: it appears only when something matters now, so the user learns to trust it. Deep plum carries the same character into the dark, never matte black.

## Brand: Cheppy (added 2026-12-01)

The app is called **Cheppy**. The mark is a penguin in a pink hard hat holding a yellow ruler, on a plum rounded-square tile with a faint measuring grid. The wordmark is set live in Fredoka 700 (`--font-display`), which matches the logo's rounded letters, so no wordmark image is needed. The brand's plum, pink and cream are already the Vanity Compact tokens; the mark adds **no new colour tokens** (the ruler's yellow lives only inside the artwork).

Assets: `static/brand/cheppy-icon.png` (lockup, 56px), `cheppy-icon-small.png` (the 24–28px Home link), `favicon-64.png`, `cheppy-mascot.png` (transparent cut-out). Source: the user's brand sheet (mascot) and their finer-grid icon of 2026-12-01 (icons), all cut to transparent backgrounds.

Where it appears, and nowhere else:
- **Home:** the lockup (icon + "Cheppy") above "Will this 10?", with the mascot standing on the doors' top edge.
- **Every other page:** the small icon is the link to Home, at the start of the page head (and at the top of the measuring screen's rail).
- **Reading a sheet / Re-detect:** the mascot holds the empty stage with a gentle bob (none under reduced motion), "Cheppy’s taking a peek…" in Fredoka (stage labels translated to Cheppy’s voice by `cuteStage`), and the live stage and timer under it.
- **Empty states** (nothing waiting, no confirmed cards, no cards with that grade): the mascot at 72px beside one short line.
- Never on the measuring core (card, guides, loupe, verdict): the mirror stays plain.

## Navigation, progress and messages (revised 2026-12-01)

There is **no top bar and no tools strip** (the user: "we don't need a top bar and a bottom bar"). Home is the hub.
- **Way back:** each page head starts with the Cheppy icon (Home); "Not scanned yet" adds a quiet ← to Scan. The measuring screen's rail head holds the icon, "← Scan" or "← Library" (naming the real origin), the file name, "N cards · 600 dpi" and a tertiary **Re-detect**.
- **Card tools** (Rotate 90°, Reset guides, Straighten stepper, Flaw overlay, e-Reader card, and the keyboard hint) sit in an **Adjust** group in the readout panel, under Confirm card. Nothing covers the card.
- **Progress:** while a sheet is read, under the mascot in the stage. Other work in flight (rotate, export, upload) shows as a pill at the bottom centre, styled as a toast with the spinner dot.
- **Messages** that used to sit in the header's status line ("Wrote 9 rows…", save failures, a restored guide that no longer fits) are toasts, 5 s, paused on hover or focus.
- **At about 800px** the rail becomes a strip across the top (rail head, then tiles scrolling sideways), with the stage and a 280px panel side by side below it.
- **Under 640px (phone, built 2026-12-01 to JOURNEY 4b):** the rail and panel hide. Top to bottom: header (‹ Scan/Library · "Card N of M · status" · file name · ⋯ More), a 2-line verdict that taps open to both axes and the other graders, the stage (84px loupe in the corner away from the active guide, hidden until a guide is picked; a chip naming the guide), the card strip (done count, then one 44 × 52 button per card with its status shape), the dock [Fine | Coarse] ◀ ⇄ ▶ (▲ ▼ for a horizontal guide; ⇄ switches to the other guide on that side), a 16px gap, then Confirm card. More is a bottom sheet with This card / View / This scan / Reset guides. Straighten turns the dock into 0.05°/0.5° ↺ Done ↻. Guide grab bands are 24px with a mouse and 40px with a finger. Grids show two tiles per row.
- **Remembered in the browser** also covers the dock's Fine/Coarse and "Controls on the left".
- **In-app camera (mock approved 2026-12-01, not built yet; PLAN-public.md 3c).** On a phone, Scan's primary door is **Take photo**, with Choose from gallery and Not scanned yet under it. A permission screen asks for camera and motion in one tap ("Allow camera", gallery beside it); refused explains Settings › Safari › Camera. The live view dims everything outside a 63:88 frame at 60% of the view height; a 1×/2× lens pill (no 0.5×); a bubble-level pill under the frame; the shutter is grey (still pressable) when tilted and turns `--success-9` green, with the frame corners, within 2°. The tips sheet shows once (flat card, no curved toploaders, no glare, 1×/2× never 0.5×, the iPhone lower-resolution note) and again from **?**.
- **Photo-quality warning (approved mock, not built).** A non-blocking note in the warning tone (never berry, which means a miss): on desktop under the margin line with Retake and "Keep this reading"; on the phone one line inside the verdict with Retake; in the Library a ⚠ mark on the photo plus one line ("0.5× lens · may be off").
- **Remembered in the browser** (`localStorage` key `cheppy.prefs`): Library filter and sort, Flaw overlay, Show dismissed. Nothing else; sheets, guides and confirmations stay on the server in `results/`.

## Signature move

**The footnote apparatus.** Secondary detail is set as real footnotes, never as tooltips or a second line of chrome:
- The other-companies line under the PSA verdict reads like a certificate: each company's figure that is unverified carries a superscript mark (¹), and the footnote under the line says those thresholds are approximate.
- The Home learning note ("Tuned from N confirmed cards") is a quiet sidenote under the doors; its numbers are in its title (a **Details** disclosure is still to come).
- Library sort/filter notes ("sorted by worse axis") sit as one footnote under the ledger header.

How it is set:
- Markers are Figtree 600 at `--text-xs`, raised 0.4em, in `--accent-text`.
- Footnote text is `--text-xs` or `--text-sm`, `--text-secondary`, after a 24 px hairline rule in `--border`.
- Markers are never rose gold, and a footnote is never a hover-only reveal.

## Expressive moments

Everything not listed here holds the calm structure register.

1. **Home: the bleed (dial up to the family's committed end).**
   - The newest confirmed PSA 10 scan bleeds as the ground of the top half of Home. On phone, the doors are pinned to the lower edge in the thumb zone; on desktop, to the lower-left.
   - The scan sits under a `--background` → transparent scrim from the doors' edge, so door text never sits on the image.
   - First run, or no 10 yet: the bleed is an oversized Fredoka "10" letterform in `--border-subtle` on `--background`, cropped by the viewport edge. It is not a metric hero: it carries no label, number row or stats.
2. **The PSA 10 verdict (dial up, briefly).**
   - The grade sits on a rose-gold pill: `--verdict-10-fill`, with a soft sheen from `--verdict-10-sheen` (top-left) to `--verdict-10-fill` (bottom-right), and `--verdict-10-text` ink.
   - One brief sparkle plays around the pill (see Motion).
   - This is the only gradient in the product, and it is a *background*, never text.
3. **The guide being moved (functional, not celebratory).** The active guide's core turns `--guide-active` (rose gold) and keeps its berry outline. Nothing else on the stage changes colour.

**A miss** (PSA 9 and below) is set in `--verdict-miss` (berry) on the same pill shape, with an outline in place of the fill: no fill, no sparkle, no rose gold.

## Type

- **Display:** Fredoka, variable (`wght` 500–600, `wdth` 100). Stack: `"Fredoka", ui-rounded, "Arial Rounded MT Bold", sans-serif`. Used for headings, door labels, the grade word ("PSA 10") and the first-run "10".
  - Fredoka has **proportional** figures (verified), so it never sets a number that changes.
- **Body:** Figtree, variable (`wght` 400–700). Stack: `"Figtree", "Segoe UI", -apple-system, sans-serif`. Used for all UI text, labels, footnotes and **every number**.
  - Live numbers use `font-variant-numeric: tabular-nums lining-nums`. Tabular figures were verified in Chrome: "1111" and "0000" both set at 99.7 px.
  - The verdict ratio ("51.9 / 48.1"), both axes, mm margins, counts and the Library columns are all Figtree with `tabular-nums`, so no width ever jumps.
- **Pairing logic:** Fredoka's geometric-rounded skeleton over Figtree's geometric-humanist skeleton is a harmony pairing (matched structure, appendix A), not the uncanny middle. Figtree is not Inter/Roboto/Open Sans/system-ui.
- **Source:** Google Fonts. Self-host both in `static/fonts/` (woff2) for the offline local app; Google's CDN is acceptable in mocks only.
- **Deco touch:** small section labels (e.g. "Centering") are Figtree 600, uppercase, `letter-spacing: 0.08em`, `--text-xs`/`--text-sm`, `--text-secondary`.

**Scale:** base 16 px, major third (1.25) upward; two practical steps below base.

| Token | rem | px | Use |
|---|---|---|---|
| `--text-xs` | 0.75 | 12 | footnotes, footnote markers, caps labels (never body) |
| `--text-sm` | 0.875 | 14 | secondary labels, phone strip status, captions |
| `--text-base` | 1 | 16 | body, controls (phone minimum for body) |
| `--text-lg` | 1.25 | 20 | margin line, both axes, sheet titles |
| `--text-xl` | 1.5625 | 25 | page titles (phone), door labels |
| `--text-2xl` | 1.953 | 31.25 | page titles (desktop) |
| `--text-3xl` | 2.441 | 39.06 | verdict ratio (phone) |
| `--text-4xl` | 3.052 | 48.83 | verdict ratio (desktop), first-run "10" scales from here with `clamp()` |

**Leading:** display 1.1 · UI labels 1.3 · body 1.5.
**Weights:** Fredoka 500 (headings) and 600 (grade word, doors). Figtree 400 (body), 500 (controls), 600 (labels, footnote marks), 700 (the verdict ratio only).

## Colour tokens

**How these were made.** Every value is a `palette.mjs` ramp step. No hex was hand-picked. Six runs, one per pinned colour family, are composed by role. The arc is analogous: plum 336 → berry 354 → blush 12 → rose gold 30 → cream 75, one warm turn of the wheel.

| Run | Command | Exit | Report |
|---|---|---|---|
| plum (dealt hue) | `node palette.mjs --seed 336 --chroma muted --harmony mono` | 0 | 12/12 PASS |
| berry (text, deep) | `node palette.mjs --seed 354 --chroma balanced --harmony mono` | 0 | 12/12 PASS |
| berry (solid) | `node palette.mjs --seed 354 --chroma muted --harmony mono` | 0 | 12/12 PASS |
| blush | `node palette.mjs --seed 12 --chroma muted --harmony mono` | 0 | 12/12 PASS |
| rose gold | `node palette.mjs --seed 30 --chroma muted --harmony mono` | 0 | 12/12 PASS |
| cream + functional | `node palette.mjs --seed 75 --chroma muted --harmony mono` | 0 | 12/12 PASS |

**Not adopted from palette.mjs:**
- Its `--error-*` ramp (hue 25, a muted red). Errors are berry.
- Its neutral grounds (`#fdfcfd` / `#131213`). They are neither blush/cream nor plum, and `#131213` is the matte-black look the user rejected.

**Why berry is `balanced`.** Muted berry-11 (`#845266`) rendered grey-mauve, indistinguishable from secondary text, so a miss would read as a quiet label rather than a verdict. Balanced berry-9 (`#e15397`) is hot pink, which is ruled out, so the berry *solid* stays muted (`#c76e94`). Only the berry text and deep steps use balanced.

**Composition and verification:** `.design-foundations/build/2026-11-17-centering-bench-phase-3-tokens.mjs` loads palette.mjs's own `ramp()` and `contrast()` and emits this block.

```css
/* Light (default). Constants (no mode change) first, then the light ramps, then aliases. */
:root {
  /* constants: the same in both modes */
  --cream-1: #fffcf9;      /* 75 muted light 1 */
  --cream-2: #fcf8f3;      /* 75 muted light 2 */
  --cream-12: #f3e6d5;     /* 75 muted dark 12 */
  --blush-2: #fff6f7;      /* 12 muted light 2 */
  --blush-3: #ffebec;      /* 12 muted light 3 */
  --blush-4: #ffdfe1;      /* 12 muted light 4 */
  --blush-6: #f9c2c7;      /* 12 muted light 6 */
  --blush-10: #b05d69;     /* 12 muted light 10 */
  --rose-gold-6: #f9c3ba;  /* 30 muted light 6  - sheen highlight, active guide core */
  --rose-gold-7: #f1b1a6;  /* 30 muted light 7  - sparkle glints */
  --rose-gold-8: #df9588;  /* 30 muted light 8  - PSA 10 fill */
  --rose-gold-ink: #3d2437;/* 336 muted light 12 - ink on rose gold, both modes */
  --berry-12: #461e30;     /* 354 balanced light 12 - light accent hover */
  --berry-ink: #311923;    /* 354 balanced dark 3 - guide outline, both modes */

  /* light ramps */
  --plum-12: #3d2437;      /* 336 muted light 12 - plum ink */
  --mist-11: #676166;      /* 336 muted neutral light 11 */
  --berry-3: #ffeaf1;      /* 354 balanced light 3 */
  --berry-9: #c76e94;      /* 354 muted light 9 */
  --berry-10: #b15e82;     /* 354 muted light 10 */
  --berry-11: #934568;     /* 354 balanced light 11 */
  --berry-on-solid: #140a0e; /* 354 muted light on-solid */
  --success-3: #e6f6e6;  --success-9: #84cc86;  --success-11: #486e49;  /* FUNCTIONAL 145 muted */
  --warning-3: #f6f0e4;  --warning-9: #ceb47e;  --warning-11: #6f6144;  /* FUNCTIONAL 85 muted */
  --info-3: #e7f2fa;     --info-9: #7aabce;     --info-11: #4c677a;     /* FUNCTIONAL 240 muted */

  /* semantic aliases */
  --background: var(--blush-3);
  --surface: var(--cream-1);
  --surface-raised: var(--cream-1);
  --surface-hover: var(--blush-2);
  --stage: var(--cream-2);
  --border-subtle: var(--blush-4);
  --border: var(--blush-6);
  --border-strong: var(--blush-10);
  --text: var(--plum-12);
  --text-secondary: var(--mist-11);
  --accent-bg-subtle: var(--blush-4);
  --accent-solid: var(--berry-11);
  --accent-solid-hover: var(--berry-12);
  --accent-on-solid: var(--cream-1);
  --accent-text: var(--berry-11);
  --error-3: var(--berry-3);
  --error-9: var(--berry-9);
  --error-11: var(--berry-11);
  --verdict-miss: var(--berry-11);
  --verdict-10-fill: var(--rose-gold-8);
  --verdict-10-sheen: var(--rose-gold-6);
  --verdict-10-text: var(--rose-gold-ink);
  --guide-core: var(--cream-1);
  --guide-outline: var(--berry-ink);
  --guide-active: var(--rose-gold-6);
}

/* Dark: only what changes. Apply under :root[data-theme="dark"] AND
   @media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { ... } } */
:root[data-theme="dark"] {
  --plum-2: #1e171c;       /* 336 muted dark 2 - stage */
  --plum-3: #2b1d28;       /* 336 muted dark 3 - background */
  --plum-4: #382232;       /* 336 muted dark 4 - surface */
  --plum-5: #45263e;       /* 336 muted dark 5 - raised / hover */
  --plum-6: #542b4b;       /* 336 muted dark 6 - border */
  --plum-9: #cb76b8;       /* 336 muted dark 9 - control outline */
  --mist-11: #bcb5ba;      /* 336 muted neutral dark 11 */
  --berry-3: #311923;      /* 354 balanced dark 3 */
  --berry-9: #c76e94;      /* 354 muted dark 9 */
  --berry-10: #d982a6;     /* 354 muted dark 10 */
  --berry-11: #f099bc;     /* 354 balanced dark 11 */
  --berry-on-solid: #140a0e; /* 354 muted dark on-solid */
  --success-3: #1a261a;  --success-9: #84cc86;  --success-11: #9bc49b;
  --warning-3: #262219;  --warning-9: #ceb47e;  --warning-11: #c5b696;
  --info-3: #1b2329;     --info-9: #7aabce;     --info-11: #9fbcd1;

  --background: var(--plum-3);
  --surface: var(--plum-4);
  --surface-raised: var(--plum-5);
  --surface-hover: var(--plum-5);
  --stage: var(--plum-2);
  --border-subtle: var(--plum-5);
  --border: var(--plum-6);
  --border-strong: var(--plum-9);
  --text: var(--cream-12);
  --text-secondary: var(--mist-11);
  --accent-bg-subtle: var(--plum-5);
  --accent-solid: var(--berry-9);
  --accent-solid-hover: var(--berry-10);
  --accent-on-solid: var(--berry-on-solid);
  --accent-text: var(--berry-11);
  /* --error-*, --verdict-*, --guide-* aliases resolve exactly as in light. That works because
     this block sits on :root itself. If a theme is ever scoped to a sub-element (as in
     mocks/dna-preview.html), re-declare every alias inside that scope. */
}
```

**Colour roles (the rules the tokens encode):**
- **Everyday accents are blush and berry.** Blush is fills and selection (`--accent-bg-subtle`). Berry is the one primary pill per screen (`--accent-solid`), links and the miss (`--accent-text`, `--verdict-miss`).
- **Rose gold appears in exactly two places:** the active guide (`--guide-active`) and the PSA 10 verdict (`--verdict-10-*`). Nowhere else: not buttons, not nav, not the 10 count on Home, not the Library filter.
- **Rose gold is never text.** On cream it would fail AA. It is a fill carrying plum ink (5.84:1), or a line.
- **No traffic lights.** Success, warning and info exist for system states only: Saved, Changed (since confirmed), and the connection banner. They never encode a verdict or a grade. The verdict speaks only rose gold (10) or berry (everything else).
- **Errors are berry,** with plain words and an icon. There is no red anywhere: the banned band (OKLCH hue 15–40 with chroma > 0.12) holds 0 of the 51 colour tokens.

### Contrast (DW-3.2)

Run with `node .design-foundations/build/2026-11-17-centering-bench-phase-3-tokens.mjs`. It exits 0: ALL PASS, 86 text/non-text pairs, 64 guide summary rows, 4 analytic guide floors, 18,320 per-block guide checks, 51 band checks.

| Pair | Kind | Target | Light | Dark |
|---|---|---|---|---|
| `--text` on `--background` | text | 4.5:1 | 12.18:1 PASS | 13.06:1 PASS |
| `--text-secondary` on `--background` | text | 4.5:1 | 5.27:1 PASS | 7.99:1 PASS |
| `--accent-text` on `--background` | text | 4.5:1 | 5.57:1 PASS | 7.63:1 PASS |
| `--text` on `--surface` | text | 4.5:1 | 13.64:1 PASS | 11.84:1 PASS |
| `--text-secondary` on `--surface` | text | 4.5:1 | 5.91:1 PASS | 7.25:1 PASS |
| `--accent-text` on `--surface` | text | 4.5:1 | 6.24:1 PASS | 6.92:1 PASS |
| `--text` on `--surface-raised` | text | 4.5:1 | 13.64:1 PASS | 10.68:1 PASS |
| `--text-secondary` on `--surface-raised` | text | 4.5:1 | 5.91:1 PASS | 6.54:1 PASS |
| `--accent-text` on `--surface-raised` | text | 4.5:1 | 6.24:1 PASS | 6.24:1 PASS |
| `--text` on `--surface-hover` | text | 4.5:1 | 13.13:1 PASS | 10.68:1 PASS |
| `--text-secondary` on `--surface-hover` | text | 4.5:1 | 5.69:1 PASS | 6.54:1 PASS |
| `--accent-text` on `--surface-hover` | text | 4.5:1 | 6.01:1 PASS | 6.24:1 PASS |
| `--text` on `--stage` | text | 4.5:1 | 13.19:1 PASS | 14.31:1 PASS |
| `--text-secondary` on `--stage` | text | 4.5:1 | 5.71:1 PASS | 8.75:1 PASS |
| `--accent-text` on `--stage` | text | 4.5:1 | 6.03:1 PASS | 8.36:1 PASS |
| `--text` on `--accent-bg-subtle` | text | 4.5:1 | 11.22:1 PASS | 10.68:1 PASS |
| `--text-secondary` on `--accent-bg-subtle` | text | 4.5:1 | 4.86:1 PASS | 6.54:1 PASS |
| `--accent-text` on `--accent-bg-subtle` | text | 4.5:1 | 5.13:1 PASS | 6.24:1 PASS |
| `--accent-on-solid` on `--accent-solid` | text | 4.5:1 | 6.24:1 PASS | 5.64:1 PASS |
| `--accent-on-solid` on `--accent-solid-hover` | text | 4.5:1 | 13.8:1 PASS | 7.13:1 PASS |
| `--verdict-miss` on `--surface` | text | 4.5:1 | 6.24:1 PASS | 6.92:1 PASS |
| `--verdict-miss` on `--stage` | text | 4.5:1 | 6.03:1 PASS | 8.36:1 PASS |
| `--verdict-10-text` on `--verdict-10-fill` | text | 4.5:1 | 5.84:1 PASS | 5.84:1 PASS |
| `--verdict-10-text` on `--verdict-10-sheen` | text | 4.5:1 | 8.99:1 PASS | 8.99:1 PASS |
| `--verdict-10-text` on `--guide-active` | text | 4.5:1 | 8.99:1 PASS | 8.99:1 PASS |
| `--error-11` on `--error-3` | text | 4.5:1 | 5.56:1 PASS | 7.72:1 PASS |
| `--error-11` on `--surface` | text | 4.5:1 | 6.24:1 PASS | 6.92:1 PASS |
| `--error-11` on `--background` | text | 4.5:1 | 5.57:1 PASS | 7.63:1 PASS |
| `--success-11` on `--success-3` | text | 4.5:1 | 5.19:1 PASS | 8.06:1 PASS |
| `--success-11` on `--surface` | text | 4.5:1 | 5.7:1 PASS | 7.46:1 PASS |
| `--success-11` on `--background` | text | 4.5:1 | 5.09:1 PASS | 8.22:1 PASS |
| `--warning-11` on `--warning-3` | text | 4.5:1 | 5.33:1 PASS | 7.93:1 PASS |
| `--warning-11` on `--surface` | text | 4.5:1 | 5.92:1 PASS | 7.28:1 PASS |
| `--warning-11` on `--background` | text | 4.5:1 | 5.29:1 PASS | 8.03:1 PASS |
| `--info-11` on `--info-3` | text | 4.5:1 | 5.24:1 PASS | 8.03:1 PASS |
| `--info-11` on `--surface` | text | 4.5:1 | 5.82:1 PASS | 7.34:1 PASS |
| `--info-11` on `--background` | text | 4.5:1 | 5.2:1 PASS | 8.09:1 PASS |
| `--border-strong` on `--surface` | non-text | 3:1 | 4.45:1 PASS | 4.73:1 PASS |
| `--accent-solid` on `--surface` | non-text | 3:1 | 6.24:1 PASS | 4.22:1 PASS |
| `--error-9` on `--surface` | non-text | 3:1 | 3.38:1 PASS | 4.22:1 PASS |
| `--border-strong` on `--background` | non-text | 3:1 | 3.97:1 PASS | 5.21:1 PASS |
| `--accent-solid` on `--background` | non-text | 3:1 | 5.57:1 PASS | 4.65:1 PASS |
| `--error-9` on `--background` | non-text | 3:1 | 3.01:1 PASS | 4.65:1 PASS |

Every pair is held to the body-text target (4.5:1), including the ones that will only ever be large. The phone strip's small status labels (carried from the mock review) are `--text-secondary` or `--accent-text` at `--text-sm`; they clear 4.5:1 on every ground in both modes, at worst 4.86:1 on `--accent-bg-subtle`.
`--error-9` on `--background` (light) is 3.01:1, so it passes with no headroom. Use `--error-9` for icon fills on `--surface` (3.38:1), not on the blush ground.

## Guides (DW-3.3)

The guides sit on the scan, so they are mode-independent tokens. Only the stage around the card changes with the mode.

| Token | Value | Spec |
|---|---|---|
| `--guide-core` | `--cream-1` `#fffcf9` | the white line |
| `--guide-outline` | `--berry-ink` `#311923` | thin deep-berry outline, kept in every state |
| `--guide-active` | `--rose-gold-6` `#f9c3ba` | the core of the guide being dragged or nudged |
| `--guide-core-width` | 1.5px | the core, at the displayed scale |
| `--guide-outline-width` | 1px | each side, so 3.5px total |
| `--guide-dash` | `6px 4px` | dashed = print frame; solid = cut edge |

- Line caps are `butt`, never round: a rounded end would blur where the line stops.
- The guides never animate.

**Card-border samples, from the user's own scans.** Each region is cut into blocks of about 0.25 mm (12 px at 1200 dpi, 6 px at 600 dpi), so halftone dots blend as the eye sees them. Every block is kept and checked, not only the summary values. Sampler: `.design-foundations/build/2026-11-17-centering-bench-phase-3-border-blocks.py`. Every block's colour is in `…-border-blocks.json`.

| Border | Card and file | Region (px) | Blocks | Median | p5 | p95 | Darkest … lightest block |
|---|---|---|---|---|---|---|---|
| Yellow | Kyogre, top border. `samples/sheet-4-cards.jpg` | x 800–3400, y 4420–4516 | 1728 | `#d8b633` | `#d2b433` | `#dbbb36` | `#d1b22e` … `#ddc33c` |
| Silver | Jolteon (Prismatic Evolutions), left border; the printed silver runs light-to-dark. `C:\Users\gavin\Pictures\Cards\img20260913_17245949.png` (copy in `uploads/`) | x 330–402, y 4700–8550 | 1920 | `#7f8376` | `#5b5f51` | `#b4baad` | `#565448` … `#bec3b5` |
| Dark | Mega Rayquaza ex, left border. `uploads/img20261113_17453839.png` | x 503–527, y 4250–5650 | 932 | `#23252b` | `#060608` | `#433d4b` | `#020306` … `#b0b2b5` |

A real silver border exists in the scans, so no stand-in was needed. Team Rocket's Moltres ex in `samples/sheet-4-cards.jpg` is a second silver-bordered card.

**Pass rule.** WCAG 1.4.11 non-text, for a two-ink line:
- The core and the outline must be at least 3:1 apart.
- Against the ground, the better of the two inks must reach at least 3:1.

When one ink is lost, the other carries the line. On the dark border the berry outline is only 1.06:1, but the white core is 14.99:1.

**Why no border colour can fail (analytic floor).** A two-ink line has one worst possible ground luminance, Yg\*:
- Yg\* = √((Yc + 0.05)(Yo + 0.05)) − 0.05, where Yc and Yo are the core and outline luminances.
- At Yg\*, both inks contrast equally with the ground, at √(core : outline).
- So when core : outline is 9:1 or more, the floor is at least 3:1 against **any** colour.

Both guides clear that bar, so no border on any card can hide them.

| Guide | Core / outline | Core : outline | Worst possible ground (analytic) | Contrast there | Result |
|---|---|---|---|---|---|
| idle (white core) | `#fffcf9` / `#311923` | 15.88:1 | `#7e7e7e` (Y 0.2078) | 3.985:1 | PASS |
| active (rose gold core) | `#f9c3ba` / `#311923` | 10.47:1 | `#6f6f6f` (Y 0.1593) | 3.235:1 | PASS |

**Every block of the user's borders** (identical in light and dark: the scan does not change with the theme):

| Guide | Border | Blocks | Below 3:1 | Weakest block | Weakest contrast | Result |
|---|---|---|---|---|---|---|
| idle (white core) | yellow | 1728 | 0 | `#d3b130` | 7.81:1 | PASS |
| idle (white core) | silver | 1920 | 0 | `#7a8071` | 3.99:1 | PASS |
| idle (white core) | dark | 932 | 0 | `#807e83` | 4.04:1 | PASS |
| active (rose gold core) | yellow | 1728 | 0 | `#d3b130` | 7.81:1 | PASS |
| active (rose gold core) | silver | 1920 | 0 | `#6c7164` | 3.24:1 | PASS |
| active (rose gold core) | dark | 932 | 0 | `#6e6f70` | 3.25:1 | PASS |

**Summary grounds and the stage** (for reading at a glance):

| Guide | Ground (hex) | Core vs ground | Outline vs ground | Core vs outline | Result |
|---|---|---|---|---|---|
| idle (white core) | yellow median `#d8b633` | 1.93:1 | 8.24:1 | 15.88:1 | PASS |
| idle (white core) | yellow p5 `#d2b433` | 1.99:1 | 7.97:1 | 15.88:1 | PASS |
| idle (white core) | yellow p95 `#dbbb36` | 1.84:1 | 8.64:1 | 15.88:1 | PASS |
| idle (white core) | yellow darkest `#d1b22e` | 2.03:1 | 7.82:1 | 15.88:1 | PASS |
| idle (white core) | yellow lightest `#ddc33c` | 1.72:1 | 9.23:1 | 15.88:1 | PASS |
| idle (white core) | silver median `#7f8376` | 3.8:1 | 4.18:1 | 15.88:1 | PASS |
| idle (white core) | silver p5 `#5b5f51` | 6.42:1 | 2.47:1 | 15.88:1 | PASS |
| idle (white core) | silver p95 `#b4baad` | 1.94:1 | 8.17:1 | 15.88:1 | PASS |
| idle (white core) | silver darkest `#565448` | 7.45:1 | 2.13:1 | 15.88:1 | PASS |
| idle (white core) | silver lightest `#bec3b5` | 1.76:1 | 9.01:1 | 15.88:1 | PASS |
| idle (white core) | dark median `#23252b` | 14.99:1 | 1.06:1 | 15.88:1 | PASS |
| idle (white core) | dark p5 `#060608` | 19.81:1 | 1.25:1 | 15.88:1 | PASS |
| idle (white core) | dark p95 `#433d4b` | 10.23:1 | 1.55:1 | 15.88:1 | PASS |
| idle (white core) | dark darkest `#020306` | 20.18:1 | 1.27:1 | 15.88:1 | PASS |
| idle (white core) | dark lightest `#b0b2b5` | 2.08:1 | 7.64:1 | 15.88:1 | PASS |
| idle (white core) | stage (light) `#fcf8f3` | 1.03:1 | 15.35:1 | 15.88:1 | PASS |
| active (rose gold core) | yellow median `#d8b633` | 1.27:1 | 8.24:1 | 10.47:1 | PASS |
| active (rose gold core) | yellow p5 `#d2b433` | 1.31:1 | 7.97:1 | 10.47:1 | PASS |
| active (rose gold core) | yellow p95 `#dbbb36` | 1.21:1 | 8.64:1 | 10.47:1 | PASS |
| active (rose gold core) | yellow darkest `#d1b22e` | 1.34:1 | 7.82:1 | 10.47:1 | PASS |
| active (rose gold core) | yellow lightest `#ddc33c` | 1.13:1 | 9.23:1 | 10.47:1 | PASS |
| active (rose gold core) | silver median `#7f8376` | 2.5:1 | 4.18:1 | 10.47:1 | PASS |
| active (rose gold core) | silver p5 `#5b5f51` | 4.23:1 | 2.47:1 | 10.47:1 | PASS |
| active (rose gold core) | silver p95 `#b4baad` | 1.28:1 | 8.17:1 | 10.47:1 | PASS |
| active (rose gold core) | silver darkest `#565448` | 4.91:1 | 2.13:1 | 10.47:1 | PASS |
| active (rose gold core) | silver lightest `#bec3b5` | 1.16:1 | 9.01:1 | 10.47:1 | PASS |
| active (rose gold core) | dark median `#23252b` | 9.88:1 | 1.06:1 | 10.47:1 | PASS |
| active (rose gold core) | dark p5 `#060608` | 13.06:1 | 1.25:1 | 10.47:1 | PASS |
| active (rose gold core) | dark p95 `#433d4b` | 6.75:1 | 1.55:1 | 10.47:1 | PASS |
| active (rose gold core) | dark darkest `#020306` | 13.3:1 | 1.27:1 | 10.47:1 | PASS |
| active (rose gold core) | dark lightest `#b0b2b5` | 1.37:1 | 7.64:1 | 10.47:1 | PASS |
| active (rose gold core) | stage (light) `#fcf8f3` | 1.47:1 | 15.35:1 | 10.47:1 | PASS |
| idle (white core) | stage (dark) `#1e171c` | 17.2:1 | 1.08:1 | 15.88:1 | PASS |
| active (rose gold core) | stage (dark) `#1e171c` | 11.34:1 | 1.08:1 | 10.47:1 | PASS |

The verification script runs every check in both modes and exits 0:
- 4 analytic floors.
- 18,320 block checks.
- 64 summary rows.

**Review fix (2026-11-17, after lock).** The first version used a `--rose-gold-7` core (`#f1b1a6`) on a `--berry-12` outline (`#461e30`). That pair is only 7.78:1, so its floor was 2.79:1. Mid-grey grounds around `#636363`–`#6e6e6e` defeated both inks. That was 10.8% of the Jolteon silver blocks and 0.4% of the Rayquaza blocks; median, p5 and p95 hid it.

The fix stays inside the locked families:
- The active core moves one step lighter within rose gold, to `--rose-gold-6`. This is the PSA 10 sheen tone.
- The outline moves to a deeper berry, `--berry-ink` `#311923`. It is palette.mjs 354 balanced, dark step 3: still hue 354, now L 0.25 instead of L 0.30.

The pair is now 10.47:1, with a floor of 3.235:1. This combination keeps the most margin while keeping both inks recognisably rose gold and berry.
- Darkening only the outline would have needed a near-black (C ≈ 0.02), which is no longer berry.
- Lightening only the core gave a floor of just 3.016:1.

**For Phase 4.** Idle white against active rose gold is 1.52:1, so colour alone cannot say "this guide is active" (WCAG 1.4.1). The active state needs a second cue that keeps precision intact, such as a handle on the guide or a label in the loupe. Do not use a wider core: that blurs the edge being measured.

## Space, shape, depth

```css
:root {
  /* type */
  --font-display: "Fredoka", ui-rounded, "Arial Rounded MT Bold", sans-serif;
  --font-body: "Figtree", "Segoe UI", -apple-system, sans-serif;
  --text-xs: 0.75rem; --text-sm: 0.875rem; --text-base: 1rem; --text-lg: 1.25rem;
  --text-xl: 1.5625rem; --text-2xl: 1.953rem; --text-3xl: 2.441rem; --text-4xl: 3.052rem;
  --leading-display: 1.1; --leading-ui: 1.3; --leading-body: 1.5;

  /* space: 4px base */
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px; --space-5: 24px;
  --space-6: 32px; --space-7: 48px; --space-8: 64px; --space-9: 96px;

  /* shape: varies by role, never one radius for everything */
  --radius-pill: 999px;   /* buttons, chips, segmented controls, toasts, the verdict pill */
  --radius-door: 32px;    /* Home doors and Scan's drop zone: the big bubbly capsules */
  --radius-sheet: 28px;   /* bottom sheets (top corners), panels, the connection banner */
  --radius-tile: 18px;    /* Unfinished sheet tiles, Library rows on phone */
  --radius-card: 4.76% / 3.41%; /* card-shaped scan tiles: a real card's 3 mm corner on 63 × 88 mm, so the tile IS the card */
  --radius-field: 12px;   /* inputs, the phone arrow pad's keys */
  --radius-loupe: 50%;

  /* depth: plum-tinted, three distinct levels, never pure black */
  --shadow-1: 0 1px 2px rgb(61 36 55 / 0.08), 0 2px 8px rgb(61 36 55 / 0.06);    /* tiles, chips at rest */
  --shadow-2: 0 2px 6px rgb(61 36 55 / 0.08), 0 10px 28px rgb(61 36 55 / 0.12);  /* doors, panels, pills */
  --shadow-3: 0 8px 20px rgb(61 36 55 / 0.14), 0 28px 64px rgb(61 36 55 / 0.20); /* sheets, loupe, toast */

  /* motion */
  --dur-micro: 100ms; --dur-standard: 300ms; --dur-large: 500ms;
  --ease-out: cubic-bezier(0.22, 0.61, 0.36, 1);   /* no overshoot */
  --ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);   /* sheets entering and leaving */
}
:root[data-theme="dark"] {
  --shadow-1: 0 1px 2px rgb(20 10 14 / 0.40), 0 2px 8px rgb(20 10 14 / 0.30);
  --shadow-2: 0 2px 6px rgb(20 10 14 / 0.40), 0 10px 28px rgb(20 10 14 / 0.45);
  --shadow-3: 0 8px 20px rgb(20 10 14 / 0.50), 0 28px 64px rgb(20 10 14 / 0.60);
}
```

- **Shell is bubbly.**
  - Generous padding: `--space-5`/`--space-6` inside doors and panels, `--space-7` between groups, `--space-3` within a group. Spacing groups content; it is not one uniform gap.
  - Every button is a pill.
  - Softness comes from radius and `--shadow-*` only: no inner highlights, no glossy top-gradient, no glass blur, no glow.
- **Core is crisp.**
  - The stage has no radius and no shadow. The card scan carries only its own physical corners.
  - Guides are butt-capped.
  - The loupe gets `--shadow-3` because it floats, but its contents are unfiltered.
  - Nothing soft sits on, blurs, or tints the line being nudged.
- **Dark elevation is lightness first.** Surfaces step up `--plum-3` → `--plum-4` → `--plum-5`, and shadows add only a little.
- **No card inside a card.** A container never holds another bordered or shadowed container. Group inside a surface with spacing and a hairline `--border-subtle` rule instead.

**Surface deltas** (surfaces.md: phone and desktop)

| | Phone | Desktop |
|---|---|---|
| Base text | 16 px | 16 px (UI labels may use `--text-sm`) |
| Scale in use | up to `--text-3xl` | up to `--text-4xl` |
| Min target | 44 × 44 pt, 8 pt apart (JOURNEY.md) | 24 px min, 32–40 px typical |
| Density | low–medium: shell padding `--space-5` | higher: shell padding `--space-6`, stage gets the width |
| Motion | full, same budget | full + hover previews (`hover: hover` only) |

## Motion

**Timing:**
- `--dur-micro` 100 ms: press, toggle, chip select.
- `--dur-standard` 300 ms: sheets, toasts, banners, panel changes.
- `--dur-large` 500 ms: the Home bleed fading in, and each sparkle glint.

**Easing:**
- `--ease-out` for entrances and state changes.
- `--ease-in-out` for sheets.
- Deco discipline: deliberate, never springy. No curve overshoots 1.

**Allowed to move:** `transform` and `opacity` only.
- Sheets rise and fall.
- Toasts fade in with a 4 px rise.
- A pressed pill scales to 0.97.
- The Home bleed fades in once.
- The sparkle.

**The PSA 10 sparkle (the only celebration):**
- Five four-point glints in `--rose-gold-6` and `--rose-gold-7` sit around the verdict pill, never over the card, the guides or the loupe.
- The glints are **decorative**: `aria-hidden`, and never the only signal. The pill's text "PSA 10" carries the verdict at 5.84:1. On cream the glints are only about 1.5–1.8:1, which is fine for decoration (WCAG 1.4.11 does not apply) but means they must never be the cue.
- Each glint scales 0 → 1 → 0 with opacity over 500 ms, staggered 60 ms, so the whole effect lasts under 800 ms.
- It plays **once**, when a card's verdict *settles* at 10: on Confirm, or on opening a card already at 10, not on every nudge.
- A verdict that flips 10 ↔ 9 while the user is nudging must not re-trigger it. Phase 4 owns the settle rule.
- On repeat views the pill and sheen show with no sparkle.

**Never moves:**
- Numbers: no count-ups and no rolling digits. Values swap in place.
- Guides and the loupe's contents.
- The verdict text while a guide is being adjusted.
- The miss: no shake, no flash.
- No ambient or looping motion, and no scroll-triggered reveals.

**`prefers-reduced-motion: reduce`:**
- Every transition becomes an opacity change of 100 ms or less, or happens instantly.
- The sparkle is replaced by a static ✦ (U+2726) beside the pill in `--rose-gold-8`, with the same sheen. It is decorative, like the glints: `aria-hidden`, never the only signal. It is 2.34:1 on cream and 6.09:1 on plum.
- The Home bleed appears without fading.

## Never (this project's tells at risk)

- **Identical rounded cards everywhere.**
  - Radius follows role (pill, door, sheet, tile, the card's own corner, field).
  - Library tiles are the scans themselves, not white cards holding scans.
  - No grid of icon + heading + blurb.
- **Nested cards** (the measured #1 Fable default). No bordered or shadowed container inside another.
- **Bounce, elastic or spring overshoot easing.** Nothing everywhere fading in from below on the same timing. No hover effects on everything.
- **Gradient text,** including the rose-gold sheen. The sheen is a background on the PSA 10 pill only.
- **Rose gold anywhere but the moved guide and the PSA 10 verdict.** Not buttons, nav, counts, filters, borders or focus rings. No second metallic.
- **Gloss, chrome, glass or glow.** No glassmorphism, `backdrop-filter` blur panels, inner highlights, neon, Y2K bubbles or chrome type. Softness is radius and shadow only.
- **Hot pink.** No vivid berry (balanced berry-9 `#e15397` and anything at that chroma). No Barbie pink fields.
- **Red, anywhere.** No colour token with OKLCH hue 15–40 and chroma > 0.12. Errors are berry, and palette.mjs's hue-25 error ramp is not used.
- **Traffic lights.** Success, warning and info never encode a verdict or a grade.
- **Matte black or neutral grey darks.** No `#131213`-style dark grounds. Dark mode is plum. No pure `#000` or `#fff` grounds (the guide core is `#fffcf9`).
- **Inter, Roboto, Open Sans, Arial, system-ui or Space Grotesk as the body font.** System fonts are fallbacks only.
- **A monospace font as "precision" shorthand.** Precision is Figtree with tabular figures.
- **Proportional figures on any live number.** Fredoka never sets a number that changes.
- **A uniform shadow on everything.** Three distinct, plum-tinted levels; never one 0.08–0.12-alpha black shadow repeated.
- **The purple-indigo triplet** (`#6366F1`, `#8B5CF6`, `#A855F7`), or a purple-to-blue gradient.
- **All-centred layouts.**
  - Home's bleed is edge-anchored and the doors are pinned to an edge.
  - Body text is left-aligned.
  - Centring is reserved for the Phone connect QR and the first-run "10".
- **A metric-dashboard hero.** No big number + small label + stat row on Home. The first-run "10" is a letterform, not a KPI.
- **Hover-only reveals and tooltips.** Footnotes and disclosures instead.
- **Em-dash-heavy, aphoristic or buzzword copy** (Phase 5). Keep the Bench's plain voice.

## Components (Phase 4)

Added 2026-11-17 on top of the lock. Nothing above this section changed: no global value, no alias value, no direction. Component sheet: `mocks/components.html` (light: `mocks/components-light.png`, dark: `mocks/components-dark.png`). Verification: `node .design-foundations/build/2026-11-17-centering-bench-phase-4-components.mjs` (exits 0 on pass).

### Token tiers

Three tiers (Frost 2013; W3C DTCG naming by role):
1. **Global** — the palette.mjs ramp steps and the type/space/shape/depth/motion scales above. Never consumed by a component directly, except the role-named scales (`--space-*`, `--radius-*`, `--text-*`, `--shadow-*`, `--dur-*`, `--ease-*`, `--guide-*-width`), which already carry intent.
2. **Alias** — the semantic aliases in the Colour block above, plus the additions below. Each maps a global to an intent. No hex.
3. **Component** — one prefix per component. **Colour component tokens reference alias tokens only**, never a global and never another component's token. Dimensions reference the scales through `var()`/`calc()`; the only literal is JOURNEY.md's iOS tab-bar height (49pt).

To restyle a component, change its component token; to re-theme, change the global tier (a new palette.mjs run). Light/dark ride on the globals, so only the two aliases that need a different global in dark are re-declared.

```css
/* ---- Alias tier additions (Phase 4). Each resolves to a global. ---- */
:root {
  --focus-ring: var(--berry-11);                  /* keyboard focus on every control, both modes */
  --stroke-hairline: calc(var(--space-1) / 4);    /* 1px */
  --stroke-control: calc(var(--space-1) / 2);     /* 2px: focus ring, miss pill, selected chip */
  --status-neutral: var(--mist-11);               /* Not checked, Analysing, Rebuilt edge, Can't be scored */
  --status-attention: var(--berry-11);            /* Needs guides */
  --status-changed: var(--warning-11);            /* Changed since confirmed */
  --status-changed-bg: var(--warning-3);
  --status-saved: var(--success-11);              /* Saved stamp, Back online, phone connected */
  --status-saved-bg: var(--success-3);
  --status-connection: var(--info-11);            /* connection banner, first-arrival notice */
  --status-connection-bg: var(--info-3);
  --celebrate-glint: var(--rose-gold-6);          /* PSA 10 sparkle only */
  --celebrate-glint-deep: var(--rose-gold-7);
  --celebrate-star: var(--rose-gold-8);           /* reduced-motion static star */
  --qr-module: var(--plum-12);                    /* both modes: a QR stays dark-on-light for cameras */
  --qr-quiet: var(--cream-1);
  --skeleton: var(--blush-4);
  --scrim: color-mix(in srgb, var(--plum-12) 40%, transparent);
  /* report card image (Save report card): always light whatever the theme, so the literals are the light ramp's values */
  --report-paper: var(--cream-2); --report-surface: var(--cream-1); --report-edge: var(--blush-4);
  --report-band: var(--plum-12); --report-band-fg: var(--cream-1); --report-band-meta: var(--blush-6);
  --report-ink: var(--plum-12); --report-ink-2: #676166; --report-lr: var(--rose-gold-8); --report-tb: var(--info-9);
  --report-guide-core: var(--cream-1); --report-guide-edge: var(--berry-ink);
  --report-10-bg: var(--rose-gold-8); --report-10-fg: var(--rose-gold-ink);
  --report-9-bg: #f6f0e4; --report-9-fg: #6f6144; --report-miss: #934568;
}
:root[data-theme="dark"] {
  --skeleton: var(--plum-5);
  --scrim: color-mix(in srgb, var(--berry-on-solid) 64%, transparent);
}

/* ---- Component tier (Phase 4). Colours reference aliases only. ---- */
:root {
  /* focus ring: every focusable component */
  --ring-color: var(--focus-ring);
  --ring-width: var(--stroke-control);            /* 2px */
  --ring-offset: var(--stroke-control);           /* 2px gap: the ring's neighbours are always the ground */

  /* pill button */
  --btn-radius: var(--radius-pill);
  --btn-h: calc(var(--space-6) + var(--space-2));            /* 40px desktop */
  --btn-h-touch: calc(var(--space-7) - var(--space-1));      /* 44pt minimum */
  --btn-h-primary-touch: calc(var(--space-7) + var(--space-1)); /* 52pt phone primary */
  --btn-pad-x: var(--space-5);
  --btn-press-scale: 0.97;
  --btn-primary-bg: var(--accent-solid);
  --btn-primary-bg-hover: var(--accent-solid-hover);
  --btn-primary-fg: var(--accent-on-solid);
  --btn-secondary-bg: var(--surface);
  --btn-secondary-bg-hover: var(--surface-hover);
  --btn-secondary-edge: var(--border-strong);
  --btn-secondary-fg: var(--text);
  --btn-quiet-fg: var(--accent-text);
  --btn-tertiary-fg: var(--text-secondary);
  --btn-disabled-bg: var(--accent-bg-subtle);
  --btn-disabled-fg: var(--text-secondary);
  --btn-settled-bg: var(--surface);               /* Confirm's non-pressable Confirmed state */
  --btn-settled-edge: var(--border);
  --btn-settled-fg: var(--text);
  --btn-reason-fg: var(--text-secondary);
  --btn-error-fg: var(--error-11);
  --icon-error-on-surface: var(--error-9);        /* ONLY on --surface (3.38:1 light); elsewhere use --btn-error-fg */

  /* nav: desktop top bar + phone tab bar */
  --nav-bg: var(--surface);
  --nav-edge: var(--border-subtle);
  --nav-fg: var(--text-secondary);
  --nav-fg-current: var(--text);
  --nav-current-bg: var(--accent-bg-subtle);
  --nav-current-mark: var(--accent-solid);        /* 3px bar: the non-colour cue is its presence */
  --nav-hover-bg: var(--surface-hover);
  --tabbar-h: 49px;                               /* JOURNEY.md, iOS tab bar */

  /* status glyph (rail, strip, tiles, header) */
  --status-glyph-size: var(--space-3);            /* 12px */
  --status-glyph-neutral: var(--status-neutral);
  --status-glyph-attention: var(--status-attention);
  --status-glyph-changed: var(--status-changed);
  --status-glyph-done: var(--text);
  --status-chip-changed-bg: var(--status-changed-bg);
  --status-chip-changed-fg: var(--status-changed);

  /* rail item (desktop) + strip item (phone) */
  --rail-bg: var(--surface);
  --rail-bg-hover: var(--surface-hover);
  --rail-current-bg: var(--accent-bg-subtle);
  --rail-current-mark: var(--accent-solid);
  --rail-fg: var(--text);
  --rail-meta: var(--text-secondary);

  /* sheet tile (Unfinished scans) */
  --tile-bg: var(--surface);
  --tile-radius: var(--radius-tile);
  --tile-shadow: var(--shadow-1);
  --tile-shadow-hover: var(--shadow-2);
  --tile-name: var(--text);
  --tile-meta: var(--text-secondary);
  --tile-skeleton: var(--skeleton);
  --tile-new-bg: var(--accent-bg-subtle);
  --tile-new-fg: var(--accent-text);
  --tile-lift: calc(var(--space-1) / -2);         /* -2px hover lift */

  /* Library card tile: the scan IS the tile */
  --card-tile-radius: var(--radius-card);
  --card-tile-shadow: var(--shadow-1);
  --card-tile-shadow-hover: var(--shadow-2);
  --card-tile-missing-bg: var(--stage);
  --card-tile-missing-edge: var(--border-strong);
  --card-tile-fg: var(--text);
  --card-tile-meta: var(--text-secondary);

  /* filter chip + segmented control (Library filters, dock Fine/Coarse) */
  --chip-h: calc(var(--space-7) - var(--space-1)); /* 44 */
  --chip-bg: var(--surface);
  --chip-bg-hover: var(--surface-hover);
  --chip-edge: var(--border);
  --chip-fg: var(--text);
  --chip-selected-bg: var(--accent-bg-subtle);
  --chip-selected-edge: var(--border-strong);
  --chip-count: var(--text-secondary);

  /* door (Home) + drop zone (Scan) */
  --door-radius: var(--radius-door);
  --door-bg: var(--surface);
  --door-bg-hover: var(--surface-hover);
  --door-primary-bg: var(--accent-solid);
  --door-primary-bg-hover: var(--accent-solid-hover);
  --door-primary-fg: var(--accent-on-solid);
  --door-fg: var(--text);
  --door-meta: var(--text-secondary);
  --door-shadow: var(--shadow-2);
  --drop-edge: var(--border-strong);
  --drop-over-bg: var(--accent-bg-subtle);
  --drop-progress: var(--accent-solid);

  /* verdict block */
  --verdict-label: var(--text-secondary);
  --verdict-ratio-fg: var(--text);
  --verdict-ratio-size: var(--text-4xl);          /* phone: --text-3xl */
  --verdict-pill-10-bg: var(--verdict-10-fill);
  --verdict-pill-10-sheen: var(--verdict-10-sheen);
  --verdict-pill-10-fg: var(--verdict-10-text);
  --verdict-pill-miss-fg: var(--verdict-miss);
  --verdict-pill-miss-edge: var(--verdict-miss);
  --verdict-margin-fg: var(--text);
  --verdict-margin-miss-fg: var(--verdict-miss);
  --verdict-others-fg: var(--text-secondary);
  --verdict-mark-fg: var(--accent-text);          /* footnote ¹ */
  --verdict-axes-fg: var(--text-secondary);
  --verdict-axes-worse-fg: var(--text);
  --verdict-rule: var(--border);                  /* the 24px footnote hairline */
  --verdict-placeholder: var(--skeleton);

  /* PSA 10 sparkle */
  --sparkle-glint: var(--celebrate-glint);
  --sparkle-glint-deep: var(--celebrate-glint-deep);
  --sparkle-star: var(--celebrate-star);

  /* guide handle (the active guide's non-colour cue) */
  --handle-fill: var(--guide-active);
  --handle-edge: var(--guide-outline);
  --handle-grip: var(--guide-outline);
  --handle-hover-fill: var(--guide-core);
  --handle-length: var(--space-5);                /* 24px along the guide */
  --handle-thickness: var(--space-2);             /* 8px across it */

  /* loupe */
  --loupe-size: calc(var(--space-9) + var(--space-8)); /* 160px desktop */
  --loupe-size-touch: calc(var(--space-8) + var(--space-6)); /* 128pt phone */
  --loupe-size-min: var(--space-9);               /* 96pt (JOURNEY L2) */
  --loupe-rim: var(--surface);
  --loupe-rim-width: var(--space-1);
  --loupe-edge: var(--border-strong);             /* outer hairline: 3:1 against the stage */
  --loupe-shadow: var(--shadow-3);
  --loupe-caption-bg: var(--surface);
  --loupe-caption-fg: var(--text);
  --loupe-leader: var(--border-strong);
  --loupe-tick-core: var(--guide-core);
  --loupe-tick-edge: var(--guide-outline);

  /* phone dock keys + desktop nudge buttons */
  --key-radius: var(--radius-field);
  --key-h: calc(var(--space-7) + var(--space-1)); /* 52pt */
  --key-bg: var(--surface-raised);
  --key-bg-hover: var(--surface-hover);
  --key-edge: var(--border);
  --key-fg: var(--text);
  --key-pressed-bg: var(--accent-bg-subtle);
  --key-disabled-fg: var(--text-secondary);
  --key-cue: var(--accent-solid);                 /* first-use hint marks the switch key */

  /* QR panel (desktop) */
  --qr-panel-bg: var(--surface-raised);
  --qr-panel-module: var(--qr-module);
  --qr-panel-quiet: var(--qr-quiet);
  --qr-panel-ok: var(--status-saved);

  /* banners and notes */
  --banner-radius: var(--radius-sheet);
  --banner-conn-bg: var(--status-connection-bg);
  --banner-conn-fg: var(--status-connection);
  --banner-ok-bg: var(--status-saved-bg);
  --banner-ok-fg: var(--status-saved);
  --banner-error-bg: var(--error-3);
  --banner-error-fg: var(--error-11);             /* text AND icon on --error-3 */
  --banner-done-bg: var(--surface-raised);        /* sheet-complete */
  --banner-done-shadow: var(--shadow-2);
  --note-fg: var(--text-secondary);

  /* toast */
  --toast-bg: var(--surface-raised);
  --toast-fg: var(--text);
  --toast-action: var(--accent-text);
  --toast-radius: var(--radius-pill);
  --toast-shadow: var(--shadow-3);
  --toast-rise: var(--space-1);                   /* 4px rise on entry */

  /* bottom sheet + dialog */
  --sheet-bg: var(--surface-raised);
  --sheet-radius: var(--radius-sheet);
  --sheet-shadow: var(--shadow-3);
  --sheet-scrim: var(--scrim);
  --sheet-rule: var(--border-subtle);
  --sheet-row-hover: var(--surface-hover);
  --switch-on: var(--accent-solid);
  --switch-off-edge: var(--border-strong);
  --switch-knob-on: var(--accent-on-solid);
  --switch-knob-off: var(--border-strong);
}
```

### Focus ring (DW-4.6)

- **Spec:** `outline: var(--ring-width) solid var(--ring-color); outline-offset: var(--ring-offset);` on `:focus-visible` only. 2px solid berry (`--berry-11` via `--focus-ring`), 2px offset, following the control's own radius.
- **Why the offset matters:** the 2px gap shows the ground, so the ring's neighbours on *both* sides are the ground, never the control's fill (the light primary pill is the same berry as the ring). The ring only has to clear the ground.
- **Every ground a focusable control sits on clears 3:1** (palette.mjs `contrast()`):

| Ground | Light | Dark |
|---|---|---|
| `--background` | 5.57:1 | 7.63:1 |
| `--surface` | 6.24:1 | 6.92:1 |
| `--surface-raised` (sheets, dialogs, toast, dock keys) | 6.24:1 | 6.24:1 |
| `--surface-hover` | 6.01:1 | 6.24:1 |
| `--stage` (guide handles) | 6.03:1 | 8.36:1 |
| `--accent-bg-subtle` (current nav, selected chip) | 5.13:1 | 6.24:1 |
| `--error-3` (error banner Retry) | 5.56:1 | 7.72:1 |
| `--warning-3` | 5.62:1 | 7.54:1 |
| `--info-3` (connection banner Try again) | 5.61:1 | 7.57:1 |
| `--success-3` | 5.68:1 | 7.48:1 |

- Never rose gold, never removed without a replacement, no glow or blur. On the stage the ring wraps the guide's handles (which sit on the stage margin, never on the scan). In a bottom sheet, rows take an inset ring (`outline-offset: calc(var(--ring-width) * -2)`) so the sheet's scroll container can't clip it; the ground is still `--surface-raised`.

### Inventory (atoms → organisms)

| Level | Parts |
|---|---|
| Atoms | Focus ring · status glyph (7 shapes) · mini verdict pill (Library tile only) · footnote marker · caps label · tabular number · guide line (solid / dashed) · guide handle · switch · icon (inline SVG: ⇄, arrows, home/scan/library, star, check, Δ) |
| Molecules | Pill button (primary, secondary, quiet, tertiary) · Confirm card · filter chip / segment · nav link / tab item · rail item / strip item / strip count / "+N" chip · dock key · Saved stamp · toast · other-companies line |
| Organisms | Top bar · tab bar · door · drop zone · sheet tile · Library card tile · verdict block · loupe · phone dock · QR panel · connection / error / sheet-complete banners · bottom sheet · dialog (Leave step, Changed-card step, Compare graders) |
| Templates | The six page specs in JOURNEY.md |

All icons are inline SVG (`currentColor`), never font glyphs, so nothing depends on Fredoka's or Figtree's character coverage.

### Statuses (Open question 3)

Shape plus text everywhere; colour is the third, redundant channel. **No status uses rose gold.** The rail and strip give a confirmed card's grade as plain text ("Confirmed · Centering PSA 10"); rose gold stays on the verdict block's pill and the Library tile's PSA 10 stamp, which are that card's verdict, not a status.

| Status | Glyph (12px SVG) | Colour token | Where the words show |
|---|---|---|---|
| Not checked | ring (hollow circle) | `--status-glyph-neutral` | rail text; strip accessible name; strip sheet row |
| Analysing / Measuring | dotted ring (static) | `--status-glyph-neutral` | same, plus the stage's progress text |
| Needs guides | hollow diamond | `--status-glyph-attention` (berry) | same; phone header in text |
| Rebuilt edge | half-filled disc | `--status-glyph-neutral` | same; the note sits on that axis in the verdict |
| Confirmed | filled disc with check | `--status-glyph-done`; the grade as text in `--rail-fg` | rail "Confirmed · Centering PSA 9"; strip accessible name and strip sheet row |
| Changed | Δ triangle | `--status-glyph-changed` (warning-11); labelled chip `--status-chip-changed-bg` / `-fg` | rail, strip, Library tile corner chip, verdict status |
| Can't be scored | slashed circle | `--status-glyph-neutral` | same; the verdict is replaced by the reason |
| Current | 3px bar on the leading edge (rail) or under the item (strip) + `--rail-current-bg` | `--rail-current-mark` | `aria-current="true"` |

Info (`--status-connection*`) is only the connection banner and the first-arrival notice; success (`--status-saved*`) is only Saved, Back online and phone connected. Neither is ever a verdict.

### Component specs

State cells name what is visible and which tokens draw it. Hover applies only under `@media (hover: hover)`; on touch every hover cell is "N/A: touch has no hover". Measuring-screen behaviour rows in JOURNEY.md 4d stay the behaviour contract; these rows are the visual contract they render with. Press scale and every other movement is in the Motion catalogue.

**1. Pill button** (`--btn-*`). Figtree 500 `--text-base`, `--btn-h` (desktop) / `--btn-h-touch` (phone; primaries `--btn-h-primary-touch`), `--btn-pad-x`, `--btn-radius`. Variants: **primary** (one per screen), **secondary** (1px `--btn-secondary-edge` inset), **quiet** (text only, `--btn-quiet-fg`), **tertiary** (`--btn-tertiary-fg` with a leading glyph; Reset guides, set ≥48px apart).

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Primary `--btn-primary-bg`/`-fg` + `--shadow-1`; secondary `--btn-secondary-bg` + edge; quiet/tertiary no fill. | Primary `--btn-primary-bg-hover`; secondary `--btn-secondary-bg-hover`; quiet/tertiary underline. Colour swaps are instant. | Ring (2px, 2px offset). | `scale(var(--btn-press-scale))`; primary keeps its hover fill. | `--btn-disabled-bg` + `--btn-disabled-fg`, no shadow, `aria-disabled`, and the reason in `--btn-reason-fg` `--text-sm` beside or under it (`aria-describedby`). Never opacity alone. | Label becomes the verb ("Saving…"), width locked to the default width, `aria-busy`, not pressable. No spinner (no looping motion); after 3 s the label reads "Still saving…". | Control returns to default (pressable, often as Retry); a message under it in `--btn-error-fg` with an icon (`--icon-error-on-surface` only on `--surface`). No red, no shake. | N/A for the atom: the result shows in what changed, and a toast confirms it for ≥2 s. Confirm card has its own success (row 2). |

**2. Confirm card** (primary pill, full width on the phone). Behaviour: JOURNEY 4.0 and 4d.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Primary pill "Confirm card"; on a Changed card the same pill reads "Re-confirm". | `--btn-primary-bg-hover` (desktop). | Ring; Ctrl+Enter from anywhere. | Press scale. | Primary-disabled look + reason: "Opening card 4" (auto-advance guard), "Can't be scored: …", busy reason. | "Saving…", same width, not pressable. | Shows the Confirmed state (the card is confirmed locally) + under it "Not saved yet · Retry" in `--btn-error-fg`; the Saved stamp says the same. | **Settled:** `--btn-settled-bg`, 1px `--btn-settled-edge`, `--btn-settled-fg`, check icon + "Confirmed 14:02"; not pressable (`aria-disabled`, reason = its own text); no hover, no press. Withdraw lives in More / the sheet menu. |

**3. Nav link (desktop top bar) and tab item (phone tab bar)** (`--nav-*`). *Superseded on desktop 2026-12-01: there is no top bar; see "Navigation, progress and messages". The phone tab bar spec stands for the phone build.* Bar: `--nav-bg`, hairline `--nav-edge`. Items: Figtree 500, `--nav-fg`. Tab item: icon over label, ⅓ width × `--tabbar-h` + safe area.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Outline icon (tab) / text (top bar) in `--nav-fg`. **Current:** `--nav-fg-current`, weight 600, `--nav-current-bg` pill, a 3px `--nav-current-mark` bar (under the label on desktop, over the icon on the phone), filled icon, `aria-current="page"`. | `--nav-hover-bg` pill (desktop); N/A on phone. | Ring around the pill. | Press scale. | N/A: navigation is always allowed (Nielsen #3). | N/A: navigation is instant; the destination shows its own loading. | N/A: a link can't fail; failures belong to the destination. | N/A: arriving is the outcome; the current marker moves. |

**4. Rail item (desktop) / strip item, strip count and "+N" chip (phone)** (`--rail-*`, `--status-glyph-*`). Rail item: thumbnail 40px wide, "Card N" `--text-sm` 600, status glyph + words `--text-xs` (a confirmed card adds its grade as text: "Confirmed · Centering PSA 10"). Strip item 44 × 52pt: number `--text-sm` tabular + status glyph; its accessible name holds the status in words.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| `--rail-bg`, status glyph + words. **Current:** `--rail-current-bg` + 3px `--rail-current-mark` bar + `aria-current`. | `--rail-bg-hover` (desktop). | Ring; roving focus (Up/Down). | Press scale; opens the card. | N/A: every card opens, Can't be scored included. | `--tile-skeleton` block in the item's shape, static. | Thumbnail failed: number + status words only, never a broken image. | Confirmed: filled check glyph + "Confirmed · PSA 10" in text, kept while confirmed. |

Strip count "N of M done" and "+N" chip follow the pill-button rows (secondary look, `--btn-h-touch`); their N/A cells are JOURNEY 4d's. Counts are tabular with `min-width: 4ch`, so "0 of 9" and "1,248" don't shift the strip.

**5. Sheet tile** (Unfinished scans; `--tile-*`). Surface `--tile-bg`, `--tile-radius`, `--tile-shadow`, `--space-3` padding. Thumbnail, then the name (`--text-base` 600, **middle-truncated**: a flexible head span with `text-overflow: ellipsis` + a fixed tail span keeping the last ~12 characters, so "…_2026-11-13_0042.png" survives; full name in `title` and on focus), state chip, meta line (Saved hh:mm · source) `--tile-meta` `--text-sm`, Dismiss (quiet, ≥44pt). The name is the link, stretched over the tile; Dismiss sits above it, so there is no nested interactive. No container inside the tile: the chip is a fill, not a bordered card.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| As above; state chip New / Analysing / Started / "2 of 4 done" / Sample. | `--tile-shadow-hover` + lift `--tile-lift` (desktop). | Ring around the whole tile (on the link's stretched area); Dismiss has its own ring. | Press scale (0.98). | N/A: every sheet can be opened (an Analysing sheet opens into its analysing state). | Static skeleton in the tile's shape (`--tile-skeleton`), no shimmer. | "Can't load": the thumbnail slot shows a note in `--btn-error-fg` with Retry (quiet); other tiles unaffected. | Just uploaded: "New" chip `--tile-new-bg`/`--tile-new-fg`, sorted first; a toast says how many were added. |

**6. Library card tile** (`--card-tile-*`). The scan is the tile: `--card-tile-radius` (the card's own 3mm corner) + `--card-tile-shadow`, no white card around it. Under it, on the page ground: ratio (`--text-lg` 700 tabular) + worse-axis tag + mini verdict pill; margin line `--text-sm`; both axes `--text-xs` `--card-tile-meta`; confirmed date · sheet · card `--text-xs`. A Changed card shows the Changed chip (Δ + "Changed") in the scan's top-left corner, and still filters under its confirmed grade. A PSA 10 shows the rose-gold mini pill and **no sparkle** in the grid.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| As above. | `--card-tile-shadow-hover` + lift (desktop). | Ring around picture and text (the tile is one link). | Press scale (0.98). | Scan not on this machine: `--card-tile-missing-bg` placeholder with a dashed `--card-tile-missing-edge` card outline, the note "Scan not on this PC" `--text-sm`, `aria-disabled`, no hover lift. | Static skeleton picture + three text bars. | Picture failed: the placeholder with card number and status in words, never a broken image. | N/A: a tile shows a stored record; confirming happens on the measuring screen. |

**7. Filter chip and segmented control** (`--chip-*`). Pill, `--chip-h`, `--chip-bg`, 1px `--chip-edge` (decorative; the label identifies it), label + count (`--chip-count`, tabular, `min-width: 2ch`, thousands separators: "All · 1,248", "PSA 10 · 0"). **Selected:** `--chip-selected-bg`, 2px `--chip-selected-edge` inset, weight 600, leading check icon, `aria-pressed`/`aria-checked`. On the phone Library the PSA 10 chip is the screen's one primary: it takes the primary pill colours (`--btn-primary-*`), and keeps them plus the check when selected. Never rose gold (Never list). The dock's Fine/Coarse is the same component as a two-segment radio group (`role="radiogroup"`), `--key-h` tall.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| As above. | `--chip-bg-hover` (desktop). | Ring. | Press scale; selection moves at once. | While the Library is still loading, chips show but are inert with "Loading cards" as the reason (dock segments: no active guide, or busy). | Count shows a fixed-width placeholder (`--verdict-placeholder` bar, 2ch). | N/A: filtering is local and can't fail. | N/A: the filtered grid and "12 of 42" are the feedback. |

**8. Door (Home) and drop zone (Scan)** (`--door-*`, `--drop-*`). Door: `--door-radius` capsule, `--space-5`/`--space-6` padding, `--door-shadow`; label Fredoka 600 `--text-xl`, purpose `--door-meta`, count Figtree 600 tabular. The Scan door is the primary: `--door-primary-bg`/`-fg`. Drop zone: `--door-radius`, dashed 2px `--drop-edge`.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| As above. Counts read "0", never blank; "1,248 cards · 312 PSA 10 on centering" fits (it wraps to two lines in the door on a phone). | Door: `-bg-hover` + lift. Drop zone: drag-over (desktop only) → `--drop-over-bg`, solid edge, "Drop to add 3 scans". | Ring (offset on `--background`). | Press scale (0.98). | Unfinished door with nothing waiting (desktop Scan): flat `--door-bg`, no shadow, label `--door-meta`, reason "Nothing waiting". | Count placeholder (fixed width). Drop zone uploading: "Copying 2 of 5" + a determinate bar in `--drop-progress` that grows by `scaleX`. | Counts unknown (server stopped): "Count unavailable" in `--door-meta`; the door stays usable. Drop zone: "2 files skipped: not images" note; upload failed: note + Retry. | N/A: a door navigates. Drop zone: lands on Unfinished scans with a toast. |

**9. Verdict block** (`--verdict-*`; display, with two interactive parts). Visual priority follows JOURNEY 4.0 exactly (DW-4.5): the most important signal is the most prominent (Few 2006), and 10-vs-miss is carried by one preattentive attribute, the pill's fill, doubled by its words (Knaflic 2015). No bar, gauge or ornament (Tufte's data-ink).

| Rank | Line | Type | Colour |
|---|---|---|---|
| — | "CENTERING" caps label | Figtree 600 `--text-xs` caps, 0.08em | `--verdict-label` |
| 1 | Ratio + worse-axis tag + grade pill | Ratio Figtree 700 `--verdict-ratio-size` (desktop `--text-4xl`, phone `--text-3xl`), tabular; tag caps `--text-xs`; pill Fredoka 600 `--text-xl` | ratio `--verdict-ratio-fg`; 10 pill `--verdict-pill-10-*` with the sheen gradient (135°, sheen → fill); miss pill transparent with a 2px `--verdict-pill-miss-edge` inset and `--verdict-pill-miss-fg` |
| 2 | Margin line ("0.42 mm inside the 10 line") | Figtree 500 `--text-lg`, tabular | `--verdict-margin-fg`; past the line `--verdict-margin-miss-fg` |
| 3 | Other companies (opens Compare graders) | Figtree 400 `--text-sm`, tabular; markers ¹ Figtree 600 `--text-xs` raised 0.4em | `--verdict-others-fg`; markers `--verdict-mark-fg`; footnote `--text-xs` after a 24px `--verdict-rule` hairline |
| 4 | Both axes | `--text-sm`, tabular; the worse axis first, weight 600, with a ▸ marker | `--verdict-axes-worse-fg`; the other `--verdict-axes-fg` |
| 5 | Status (Live / Confirmed hh:mm / Changed since confirmed) | caps `--text-xs` | `--verdict-label`; Changed uses the Changed chip |

- **Variable wording (Phase 5 writes it):** each company item is `white-space: nowrap` and the line is `flex-wrap: wrap` with a `--space-3` gap, so a long item ("SGC 10 (approx.)") wraps as a unit and never splits a figure from its company. The line has no fixed height; on the phone it is a ≥44pt target in its own row.
- **Row 1 wrapping:** ratio and tag always share a line. On the phone the pill shares it too (`nowrap`, `--space-2` gaps: about 336pt of the 358pt row on a 390pt phone). In the narrower desktop panel the pill may drop directly beneath the ratio; it stays in the rank-1 group, above the margin line.
- **Phone:** at rest rows 1–2, with the expand chevron at the end of the margin row (disclosure); rows 3–4 appear in place. At these sizes the at-rest block is about 69pt tall, 9pt over JOURNEY 4b's 60pt budget (the stage loses about 1% of the height); see the Phase 4 build notes.
- **Numbers never animate.** Values swap in place; widths hold (tabular). A 10 ↔ 9 flip swaps the pill's fill and words instantly, with no transition and no cross-fade, so there is nothing to flicker.

| Display state | What shows |
|---|---|
| Analysing | Every number slot is a static `--verdict-placeholder` bar at its final width; no pill. |
| Live (10 / miss) | Values update with the guides; status "Live". |
| Confirmed | Status "Confirmed hh:mm"; the sparkle may play once (settle rule). |
| Changed since confirmed | Live values + the Changed chip; a footnote line: "Library still shows PSA 10 on centering (confirmed 14:02)". |
| Can't be scored | Rows 1–4 replaced by the reason and what to do, `--text-base`; no pill. |

Interactive parts — **other-companies line** and **phone expand**:

| | Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|---|
| Other companies | Line + trailing "›"; ≥44pt tall on phone. | Underline (desktop). | Ring. | Press scale; opens Compare graders (dialog / sheet). | Busy or Can't be scored: the line is absent; the reason is in the verdict. | N/A: computed locally from the guides. | N/A: thresholds are local data. | N/A: the opened detail is the feedback. |
| Expand (phone) | Chevron down beside rows 1–2; the whole two-row area is the target. | N/A: touch has no hover. | Ring around rows 1–2. | Chevron flips (instant); rows 3–4 fade in (Motion). | Busy: no numbers yet; Can't be scored: nothing more to show. | N/A: rows already computed. | N/A: local data. | N/A: the expanded rows are the feedback. |

**10. Guide and handle** (`--guide-*`, `--handle-*`). The line never changes width (Phase 3). The **active-guide cue that isn't colour (Open question 2)** is the **handle**: a `--handle-thickness` × `--handle-length` capsule at each end of the active guide, placed in the stage margin *beyond the card edge* so nothing sits over the measured edge; fill `--handle-fill`, 1px `--handle-edge`, and a two-bar grip in `--handle-grip` (10.47:1 on the fill). Its presence is the cue; the loupe caption, the desktop readout and the phone chip name the guide in words. Against the stage the handle reads by its edge (light: `--guide-outline` 15.35:1 on `--stage`) or its fill (dark: 11.34:1).

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Two-ink line (solid = cut edge, dashed = print frame); no handles. | Resize cursor + hollow handles (`--handle-hover-fill`, `--handle-edge`, **no grip**): a preview that differs from active by shape as well as fill (desktop). | The guide becomes active (handles, rose-gold core) and the ring wraps each handle on the stage margin. | Rose-gold core `--guide-active`, outline kept, filled handles with grip, loupe on it, caption names it. | Busy / Can't be scored: lines drawn, no handles, default cursor, the reason in the stage. | N/A: moving a guide is local and instant; the save shows on the Saved stamp. | At a limit: the guide stops and the readout/chip says it can't go further, in `--text-secondary`. No error colour. | N/A: a guide has no completion; success belongs to Confirm and the Saved stamp. |

**11. Loupe** (`--loupe-*`; display only, JOURNEY 4c L1–L8). Circle `--radius-loupe`, `--loupe-size` desktop / `--loupe-size-touch` phone (never below `--loupe-size-min`), a `--loupe-rim-width` `--loupe-rim` ring, a 1px `--loupe-edge` hairline outside it (4.30:1 light / 5.71:1 dark on the stage), `--loupe-shadow`. Contents are unfiltered: the scan at 4× with `image-rendering: pixelated` above 2× so pixel edges stay honest. It shows both lines of the side at their normal on-screen widths (the active one with the rose-gold core), and a two-ink centre tick (`--loupe-tick-core` in `--loupe-tick-edge`). A caption pill under the circle (`--loupe-caption-bg`/`-fg`, `--text-sm`, tabular) names the guide and its mm: "Left · cut edge · 2.14 mm". Desktop: a 1px `--loupe-leader` runs level with the magnified point from the rim to the card's near edge; it never crosses the card.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Shown per L1; placed per L3–L5. | N/A: not interactive (L6: touches and the pointer pass through). | N/A: not a focus stop; keyboard reaches the guides. | N/A: it never takes input. | N/A: while busy it is hidden, not disabled. | N/A: it magnifies the image already on the stage. | N/A: nothing to fail; with no active guide it hides. | N/A: no completion. |

Display states: hidden · shown · re-placed (instant, no slide) · clamped to the next L4 candidate.

**12. Dock key and nudge button** (`--key-*`). Phone dock: `[Fine | Coarse]` segments (component 7) then `−`, `⇄`, `+` keys, 64 × `--key-h` (landscape 56), `--key-radius`, `--key-bg`, 1px `--key-edge`, glyph `--key-fg`. Arrows show the axis of the active guide (◀ ▶ / ▲ ▼, SVG) in fixed places. `⇄` shows a 20px sample of the line it switches *to* (solid or dashed two-ink). Desktop nudge buttons (« ‹ › » under the loupe) are the same key at `--btn-h` square.

| Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| As above. While the first-use hint shows, `⇄` carries a 2px `--key-cue` ring-shaped marker (not the focus ring: it is inset). | `--key-bg-hover` (desktop nudge buttons); N/A on phone. | Ring. | `--key-pressed-bg` + press scale; holding repeats (400 ms, then ~8/s). | No active guide (chip: "Pick a side"), at a limit (that direction only), busy: glyph `--key-disabled-fg`, flat (no shadow), `aria-disabled`, reason in the chip. | N/A: a step is local and instant. | N/A: limits show as disabled. | N/A: guide, readout and loupe show the change. |

Straighten mode: the `⇄` slot reads "Done" (never disabled); the segments read 0.05° / 0.5°. Handedness mirrors the whole row.

**13. QR panel** (desktop dialog; `--qr-panel-*` + dialog tokens). `--qr-panel-bg`, `--sheet-radius`, `--sheet-shadow`, 440px wide, `--space-6` padding, focus trapped, Esc closes. QR: modules `--qr-panel-module` on a `--qr-panel-quiet` square with a 4-module quiet zone, 240px, in both modes (13.64:1; a camera needs dark-on-light). Under it the address (tabular, selectable) + **Copy** (secondary, small); the four-item checklist; status line; **Other addresses** disclosure (quiet + chevron); **Done** (primary). Centring is allowed here (Never list).

| Part | Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|---|
| Copy | "Copy". | Secondary hover. | Ring. | Press scale. | N/A: only shown with an address. | N/A: the clipboard write is local and instant. | "Couldn't copy. Select the address instead." under it in `--btn-error-fg`; the address stays selectable. | Label "Copied" with a check for 2 s, width locked. |
| Other addresses | Quiet + chevron; only when the PC has several. | Underline. | Ring. | Opens a radio list in place (no movement). | N/A: hidden when there is one address. | N/A: addresses are already known. | N/A: choosing is local; the QR redraws. | N/A: the redrawn QR is the feedback. |
| Done | Primary. | Primary hover. | Ring; Esc does the same. | Press scale; closes, focus returns to the trigger. | N/A: closing is always allowed. | N/A: instant. | N/A: can't fail. | N/A: the panel closing is the feedback. |

Panel display states: **loading** "Finding your PC's address" centred in the QR square, same size; **error** no QR, the reason and the fix (`--text-base`), Done still primary; **empty** "No phone has connected yet. The code stays valid." `--text-secondary`; **connected** check icon + "Phone connected 14:02" in `--qr-panel-ok`.

**14. Banners and notes** (`--banner-*`). Full-width at the top of the content (there is no header since 2026-12-01), `--banner-radius`, `--space-3`/`--space-4` padding, icon + text + actions; they push content down (never cover it).
- **Connection:** `--banner-conn-bg`/`-fg`, plug icon. "Can't reach your PC since 14:02. Edits are held while this page stays open." **Try again** (secondary pill, `--btn-h-touch` on phone, ≥88pt) + **Help** (quiet). Back online: swaps to `--banner-ok-bg`/`-fg` "Back online · edits saved", leaves after 2 s.
- **Error (list or page can't load):** `--banner-error-bg`, text and icon both `--banner-error-fg` (Open question 7: `--error-9` is never used here). Retry (secondary).
- **Sheet complete** (desktop: top of the stage; phone: a bottom-sheet panel over the dock and Confirm): `--banner-done-bg` + `--banner-done-shadow`; Fredoka 500 `--text-xl` heading; a tabular summary "8 confirmed · 1 can't be scored · 3 PSA 10 on centering"; **Next scan** (primary, carrying the next sheet's name and card count) or **Home**; the secondary (Back to Unfinished scans, or Library); Close × (desktop) / **Stay on this sheet** (phone, 44 × 44pt). Lifecycle below.
- **Notes** (image quality, rebuilt edge, first-arrival): `--note-fg` text with an info-shaped icon; first-arrival uses the connection colours. Non-interactive except a 44 × 44pt close.

| Action | Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|---|
| Try again | Secondary pill on the banner. | Secondary hover. | Ring (5.61:1 on info-3 light, 7.57:1 dark). | Press scale. | N/A: while a retry runs it shows Loading instead. | "Trying…", width locked. | Banner stays; the time updates ("Still can't reach it at 14:05"). | The banner turns Back online, then leaves after 2 s. |
| Help | Quiet. | Underline. | Ring. | Opens Phone connect. | N/A: help is always reachable. | N/A: local navigation. | N/A: can't fail. | N/A: the screen opening is the feedback. |
| Next scan | Primary, with the sheet name + count. | Primary hover. | Ring. Focus is not moved onto it; the panel heading takes focus. | Press scale; opens the next sheet. | For 500 ms after it appears it ignores input (`aria-disabled`), but **keeps its default look** so it doesn't flash a disabled style. With nothing waiting the slot is Home, never disabled. | "Opening…" while the next sheet's analysing state loads. | N/A here: a sheet that won't load shows its own stage error. | N/A: the next sheet opening is the outcome. |
| Secondary / Stay / Close × | Secondary pill; Stay and × are 44 × 44pt icon buttons. | Secondary hover / quiet underline. | Ring. | Press scale. | Same 500 ms input guard, default look. | N/A: instant. | N/A: failures belong to the destination. | N/A: the panel closing or arriving is the feedback. |

**15. Toast** (`--toast-*`). One at a time; `--toast-bg`, `--toast-radius`, `--toast-shadow`, `--text-sm` `--toast-fg`, action quiet in `--toast-action` with a ≥44 × 44pt target. Desktop: bottom centre of the content; phone: just above the dock or tab bar. Action toasts stay ≥6 s and pause on hover or focus; plain toasts ≥2 s. The action's 8 states are JOURNEY 4d's "Toast action" row, drawn with the quiet-button tokens; its success shows as a 2 s confirming toast.

**16. Bottom sheet and dialog** (`--sheet-*`). Sheet: `--sheet-bg`, top corners `--sheet-radius`, `--sheet-shadow`, a fixed header (Fredoka 500 `--text-lg` title + Close 44 × 44pt), rows full width × 48pt separated by `--sheet-rule` hairlines, headed groups (caps label), `--sheet-scrim` behind, at most the usable height minus 44pt of scrim. Dialog (desktop): the same tokens, centred, max 480px. Toggle rows end in a switch: on = `--switch-on` track + `--switch-knob-on` knob; off = 2px `--switch-off-edge` track + `--switch-knob-off` knob, plus the words On/Off in the row's accessible name.

| Part | Default | Hover | Focus | Active | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|---|
| Row (incl. toggle rows) | Label `--text`; secondary line `--text-secondary`. | `--sheet-row-hover` (desktop dialog/menu). | Inset ring. | `--sheet-row-hover` + press scale (0.98); toggles flip. | Label `--text-secondary` + reason as its second line. | Row label becomes the verb ("Exporting…"), other export rows disabled. | Toast with what happened + Retry. | Toast (e.g. the written file path, ≥4 s); toggles: the switch position is the feedback. |
| Close / scrim | Close icon 44 × 44pt; scrim fills the rest. | Close: `--nav-hover-bg` circle (desktop). | Close: ring; the scrim is not a focus stop (Esc). | Closes; focus returns to the trigger. | N/A: closing is always allowed. | N/A: instant. | N/A: can't fail. | N/A: the sheet going is the feedback. |

### Motion catalogue (DW-4.3)

Only `transform` and `opacity` animate. Colour changes (hover fills, selection, the 10 ↔ 9 pill swap) are instant. No overshoot, no loops, no scroll-triggered reveals. `prefers-reduced-motion: reduce` is honoured per row.

| # | Component | Trigger | What moves | Duration · easing | Reduced motion |
|---|---|---|---|---|---|
| 1 | Pill button, chip, key, nav item, row | `:active` | `scale(0.97)` (tiles, doors, rows 0.98) | `--dur-micro` · `--ease-out` | No scale; the instant colour change is the feedback. |
| 2 | Sheet tile, Library tile, door | hover (desktop) | `translateY(-2px)`; the shadow swap is instant | `--dur-micro` · `--ease-out` | No lift. |
| 3 | Bottom sheet (More, strip sheet, Sort, Compare graders, phone sheet-complete panel) | open / close | `translateY(100%)` ↔ 0; scrim opacity | `--dur-standard` · `--ease-in-out` | Sheet and scrim fade, opacity only, `--dur-micro`. |
| 4 | Dialog (Leave step, Changed-card step, QR panel, desktop Compare graders) | open / close | opacity 0 → 1 with `scale(0.98)` → 1 | `--dur-standard` · `--ease-out` | Opacity only, `--dur-micro`. |
| 5 | Toast | show / hide | opacity + `translateY(var(--toast-rise))` → 0 | `--dur-standard` · `--ease-out` | Opacity only, `--dur-micro`. |
| 6 | Connection / error banner | appears | The box takes its space at once (layout never animates); its content fades in | `--dur-standard` · `--ease-out` | Instant. |
| 7 | Back online banner | leaves after 2 s | opacity → 0, then removed | `--dur-standard` · `--ease-out` | Removed instantly. |
| 8 | Sheet-complete banner (desktop) | the completing Confirm | opacity + `translateY(-4px)` → 0 | `--dur-standard` · `--ease-out` | Opacity only, `--dur-micro`. |
| 9 | **PSA 10 sparkle** | a settle event (below) | 5 glints: `scale(0)` → 1 → 0, rotate 0 → 45°, opacity; stagger 60 ms; total 740 ms | `--dur-large` each · `--ease-out` | **Static ✦** beside the pill (SVG, `--sparkle-star`), shown instantly, `aria-hidden`. |
| 10 | Home bleed | Home's first paint per visit | opacity 0 → 1 | `--dur-large` · `--ease-out` | Instant. |
| 11 | Loupe | show / hide | shows at once (P4: within 100 ms); hides with opacity → 0 | hide `--dur-standard` · `--ease-out` | Hides instantly. Re-placing is always instant. |
| 12 | Switch knob | toggle | `translateX` | `--dur-micro` · `--ease-out` | Instant. |
| 13 | Verdict expand (phone) | toggle | rows 3–4 opacity 0 → 1 (their space appears at once) | `--dur-micro` · `--ease-out` | Instant. |
| 14 | Stage on card change (rail, strip, auto-advance) | a new card renders | stage image opacity 0 → 1 | `--dur-micro` · `--ease-out` | Instant. |
| 15 | Drop-zone upload bar | progress | `scaleX` from the left | `--dur-micro` · linear | Jumps to each value. |
| — | Numbers, guides, loupe contents, focus ring, the 10 ↔ 9 pill swap, skeletons, a miss | — | Nothing | — | — |

### PSA 10 sparkle: the settle rule (Open question 6)

The celebration is bound to **settle events**, never to the live grade.
1. **Settle events:**
   - **A.** A Confirm or Re-confirm save succeeds and the confirmed grade is 10.
   - **B.** A card finishes opening (restore complete) whose record is Confirmed 10 and unchanged, and it hasn't celebrated yet in this page session (key: sheet + card + `confirmedAt`).
2. **Never a settle event:** a live grade reaching 10 while dragging, nudging, straightening, rotating or toggling e-Reader; a Changed card's live grade returning to 10; the Library grid; Home; reopening a card already celebrated this session.
3. **Play:** mount the 5 glints around the pill (never over the card, guides or loupe), remove them at 760 ms. 740 ms ends before the 800 ms auto-advance, so the moment is seen in full on the Scan path.
4. **Cancel:** any guide input (pointer-down on the stage, a nudge, an arrow key) or the grade leaving 10 removes the glints at once (no fade-out).
5. **10 ↔ 9 while nudging:** the pill swaps fill and words instantly with no transition; no event fires, so nothing can flicker. Returning to 10 never replays.
6. **Reduced motion:** a settle event shows the static star instead. It stays for that card view while the grade stays 10, and is removed instantly if the grade leaves 10; it doesn't come back without a new settle event.

### Sheet-complete lifecycle (Phase 2 must-fix)

1. **Fires once**, on the Confirm whose save takes the sheet's done-count from M − 1 to M (M = scorable cards), and **only when the sheet was entered from Scan**. Auto-advance doesn't run on that Confirm (there is no card left).
2. **Never shows:** on Library entry; on opening a sheet that is already complete; after Stay, Close or Esc; after the user opens another card; after leaving and returning in the same visit. Re-confirming a Changed card doesn't re-fire it, because a Changed card still counts as done (its record stands).
3. **While it shows:** desktop: the banner's Next scan is the one primary; the Confirm slot shows the non-pressable Confirmed state (not a primary). Phone: the panel covers the dock and Confirm.
4. **If any card becomes Changed while it shows** (an edit on the current card), it is removed at once and **Re-confirm is the one primary**. It doesn't return in this visit.
5. **Leaving after it closes:** Back and the Home icon, as usual. No Leave step asks, since nothing scorable is unconfirmed.

### Fonts offline (Open question 4) — app work

- Files: `static/fonts/fredoka-latin-var.woff2` (Fredoka variable, `wght` 300–700, `wdth` 75–125) and `static/fonts/figtree-latin-var.woff2` (Figtree variable, `wght` 300–900). Both SIL OFL 1.1; ship `static/fonts/OFL.txt`.
- `@font-face` for each: `font-display: swap`, `font-weight` range, Fredoka `font-stretch: 75% 125%`, `unicode-range` latin (U+0000–00FF, U+0131, U+0152–0153, U+02C6, U+02DA, U+02DC, U+2000–206F, U+20AC, U+2122, U+2212). Icons are SVG, so no symbol coverage is needed.
- `<link rel="preload" as="font" type="font/woff2" crossorigin>` for Figtree only (it sets every number); Fredoka swaps in.
- `server.py` already serves `/static/<path>`. Add `Cache-Control: max-age=31536000, immutable` for `/static/fonts/`.
- The mock keeps Google Fonts (allowed in mocks only).

### Home bleed source (Open question 5) — decided

- **Use the existing crop endpoint**, `GET /api/card.jpg?path=<sheet>&index=<n>&w=<px>`. It already returns the upright, deskewed, rotated card (`_render`).
- **Not CSS `object-position` on the sheet scan:** CSS can't deskew or undo quarter turns, and it would ship a 10–40 MB 1200 dpi sheet to the phone for one card.
- The component requests `w` = its rendered width × `devicePixelRatio`, capped at 2400 (the endpoint's limit), then `object-fit: cover; object-position: 50% 30%` (keeps the card's art and name band in the top half).
- **App work:** cache the rendered JPEG on disk keyed by sheet + card + `w` bucket (800 / 1600 / 2400) + the card's saved geometry, with `Cache-Control`; if the scan isn't on this machine, fall back to the first-run "10" letterform (the 360px Library thumbnail is too small to bleed).

### `--error-9` (Open question 7)

`--error-9` reaches the component tier through one token, `--icon-error-on-surface`, used only for an error icon whose ground is `--surface` (3.38:1 light, 4.22:1 dark). On `--error-3` (3.01:1) and `--background` (3.01:1) error icons use `--banner-error-fg` / `--btn-error-fg` (`--error-11`).

## Voice

The words are specified in JOURNEY.md `## Page specs`, under "Words: voice, tone and shared copy (Phase 5)": four attributes (plain, exact, calm, warm lightly), the tone map for a 10, a miss and an error, and the word rules. Nothing here changes a token.

## Open questions

1. **Lock: resolved.** The user locked Vanity Compact as dealt on 2026-11-17. A post-lock review fix changed only the guide inks, within the locked rose-gold and berry families (see Guides).
2. **Active guide's second cue.** Phase 4 must add a non-colour cue (handle or loupe label) because white vs rose gold is only 1.52:1.
   **Resolved (Phase 4):** handles at both ends of the active guide plus the loupe caption; see Components, Guide and handle.
3. **Statuses.** Phase 4 maps Confirmed, Changed, Needs guides and Can't be scored onto these tokens. Suggestion:
   - Changed → `--warning-*`.
   - Can't be scored → `--text-secondary` + icon.
   - Needs guides → `--accent-text`.
   - Never rose gold.
   **Resolved (Phase 4):** as suggested, with a shape per status; see Components, Statuses.
4. **Fonts offline.** Self-host Fredoka and Figtree woff2 in `static/fonts/` so the local app renders correctly without internet.
   **Resolved (Phase 4):** specified as app work; see Components, Fonts offline.
5. **Home bleed source.** Use the newest confirmed PSA 10 card, cropped from its sheet. That needs a crop endpoint, or a CSS `object-position` on the sheet scan; confirm at the mock.
   **Resolved (Phase 4):** the existing `/api/card.jpg` crop endpoint, plus a disk cache (app work); see Components, Home bleed source.
6. **Sparkle settle rule** and 7. **`--error-9` on surfaces only:** resolved in Phase 4; see Components.

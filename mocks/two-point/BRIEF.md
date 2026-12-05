# Mock: two-point guides (tilted print)

Make ONE self-contained HTML file, `mocks/two-point/index.html` (inline CSS and JS, no CDN, no build). It is a static design mock of the Cheppy measuring screen with a new feature: each guide line has two handles, so a line can tilt.

## Why
Some cards have their art printed slightly turned inside the border. The Rocket's Mewtwo ex in `mewtwo-crop.jpg` has art turned about 0.3 degrees clockwise: the left border is 2.4 mm wide near the top but 2.2 mm near the bottom, the right border 2.5 mm near the top and 2.7 mm near the bottom. One number per side can't show that. Two points per line can.

## Look and feel (read these first)
- `DESIGN.md` in the project root: use its colour tokens (plum/berry/cream, `--guide-core #fffcf9`, `--guide-outline #311923`, `--guide-active #f9c3ba`), type, spacing, the "Guides" section (white 1.5px core inside a 1px deep-berry outline each side; solid = Outer/cut edge, dashed `6px 4px` = Inner/print). Dark mode stage (plum) around the card.
- `static/index.html`: the real app. Look at `addGuide` (guide drawing, the O / I handle tabs at each end in the margin past the card), the loupe, and the readout. Copy its visual language.
- Brand: the app is called **Cheppy**. Guides are called **Outer** (cut edge) and **Inner** (where the print starts). Never use the words "Edge" or "Frame" in copy. Very little copy overall.

## Content
Card image: `mewtwo-crop.jpg`, 1200 x 1600 px, 16 px per mm. Draw it in an SVG with `viewBox="0 0 1200 1600"` so all coordinates below are in image pixels.

`guides.json` has every guide as two handle points `[[x1,y1],[x2,y2]]` (image px):
- `outer.left/right/top/bottom` (solid lines, card is straight, so these are square)
- `inner.left/right` are visibly tilted (follow the art); `inner.top/bottom` are level
Extend each line through its two points across the card (left/right from the top outer line to the bottom outer line, top/bottom from left outer to right outer) so it reads as a full line, and put a round handle on each of the two points. Handles: 22px circles (screen px, use vector-effect or scale compensation), cream fill, berry outline, with a tiny "O" or "I" letter. Show one handle as "picked" (rose-gold `--guide-active` core): the bottom handle of Inner left.

## Layout (desktop, ~1280 x 800 viewport)
- Left: the card stage (card fills the height, plum surround).
- A loupe (circle, ~180px) floating next to the picked handle, showing a 6x zoom of the image around that handle with the guide line drawn through it, and a leader line to the handle.
- Right panel (~340px), cream surface:
  1. Title "Card 1" small, then the readout.
  2. **L/R** row with two readings: "Top 49.2 / 50.8" and "Bottom 44.3 / 55.7"; the worst one (Bottom) is emphasised and marked "worst". Under it, tiny mm: "L 2.4 → 2.2 mm · R 2.5 → 2.7 mm".
  3. **T/B** row: "45.0 / 55.0" (level, one reading). mm "T 2.5 · B 3.1 mm".
  4. A small pill/badge: "Art turned 0.3°" with a tiny icon showing a tilted rectangle inside a straight one.
  5. A grade-ceiling line based on the worst reading: "Worst 55.7 — PSA 10 needs 55/45 or better" (keep it short).
  6. A segmented control "Guides: Straight | Two-point" with Two-point selected, and one line of help: "Drag a handle to tilt a line. Drag the line to move it."
- Bottom of the panel: primary button "Confirm", secondary "Reset".

## Second view
Below the desktop mock (same page, scroll down), a phone version (390 x 844 frame): the card stage on top, the readout as a bottom sheet with the same L/R top/bottom rows, worst emphasised, and the "Art turned 0.3°" pill. Handles 44px touch targets.

## Rules
- Keep it a static mock: no real dragging needed, but hovering a handle may highlight it.
- No external fonts or images other than `mewtwo-crop.jpg`; use a system rounded font stack (e.g. "Fredoka", "Nunito", system-ui) as fallback.
- Accessible contrast for text. No lorem ipsum.
- Write only `mocks/two-point/index.html`. Do not modify any other file.

# Bench vs TAG — validation records

Ground truth from TAG certifications, compared against measurements confirmed on the
bench. Ratios are worst-side last in each pair (L/R then T/B). PSA's 10 line is 55/45
front, 75/25 back; TAG's tolerance is unknown, so every graded card is evidence.

## Mew — TAG 10 (graded Nov 2026)

Bench scan: `uploads/img20261104_18021623-2.png` (front, unsleeved, confirmed).

| Face | Source | L/R | T/B | Worst |
|---|---|---|---|---|
| Front | Bench | 48.8/51.2 | 51.7/48.3 | 51.7 |
| Front | TAG | 48.2/51.8 | 52.9/47.1 | 52.9 |
| Δ | | 0.6 | 1.2 | 1.2 |
| Back | TAG | 52.8/47.2 | 52.0/48.0 | 52.8 |

TAG flip: 0 dings on corners/edges/surface, both faces. Dimensions 3.464" × 2.482"
(right on the 63 × 88 mm standard). Bench and TAG agree the L/R of the back face was
never benched.

## Mewtwo — TAG 10 (graded Nov 2026)

Bench scan: `uploads/img20261104_18081316.png`, card 1 (flagged
`measured-inside-sleeve`; card 2 on that sheet — the other face — never got placed).
A sleeve adds roughly a millimetre to every border, which compresses ratios toward
50/50, so this is a contaminated comparison, not a clean one.

| Face | Source | L/R | T/B | Worst |
|---|---|---|---|---|
| (sleeved) | Bench | 49.7/50.3 | 50.7/49.3 | 50.7 |
| Front | TAG | 51.9/48.1 | 52.2/47.8 | 52.2 |
| Back | TAG | 49.5/50.5 | 51.6/48.4 | 51.6 |

The sleeved numbers match TAG's back (49.5/50.5 vs 49.7/50.3) almost exactly and are
further from the front, so card 1 was likely the back read through the sleeve. Either
way the compression is consistent with the sleeve explanation.

TAG flip: 0 dings everywhere. Dimensions 3.462" × 2.480".

## What this buys so far

- One clean comparison (Mew front, unsleeved): bench within **0.6–1.2 points** of TAG
  per side — about 0.03–0.06 mm. Bench correctly cleared it to 10.
- Both TAG 10s had worst side 52.2 and 52.9 — under PSA's 55/45 front line, so no
  evidence yet that TAG 10 tolerates centering PSA 10 would not.
- Bench read slightly closer to centre than TAG on the Mew front; the sleeved Mewtwo
  read says nothing about that either way (n too small).

## Awaiting grades (predictions on file)

- **Rainbow Pikachu VMAX** — `uploads/img20261107_22531947-1/-2.png` (sources since
  deleted; thumbnail cached). Bench: front 49.3/50.7, **44.1/55.9**; back 48.1/51.9,
  **44.8/55.2** → PSA ceiling **9** (56/44 misses the 55/45 line by ~0.05 mm of
  border). Both faces flagged `card-measures-under-size`, and the back was never
  confirmed — re-scan before trusting the number. First real test of the bench
  predicting a miss.

## Mega Rayquaza ex 138/103 (full art) — PSA 9 (cert 183417081, Dec 2026)

Raw scan before submitting: `uploads/img20261113_17453839.png` (flatbed, front, confirmed
2026-11-13). Slab photo afterwards: `Untitled.jpg` on the hosted bench (2026-12-04).
Predicted centering ceiling **10**; PSA gave **9**.

| Read | L/R | T/B | L · R · T · B (mm) | Margin to the 10 line |
|---|---|---|---|---|
| Raw scan, confirmed 2026-11-13 | 50.9/49.1 | 51.9/48.1 | 2.53 · 2.45 · 2.60 · 2.41 | 0.15 mm inside |
| Raw scan, re-confirmed on the hosted bench 2026-12-04 | 50.7/49.3 | 52.6/47.4 | 2.53 · 2.46 · 2.72 · 2.45 | 0.12 mm inside |
| Raw scan, edges fitted along each whole side | 50.8–50.9 | 50.8–52.0 | — | — |
| Slab photo, your guides (14.2 px/mm) | 50.6/49.4 | 53.6/46.4 | 2.52 · 2.46 · 2.61 · 2.26 | 0.07 mm inside |

Same physical card: the slab's L and R borders match the raw scan to 0.01 mm. The slab
photo is coarse (one pixel is 0.07 mm), and the slab well throws a bright rim round the
card's edge, so its bottom border reads about 0.15 mm (2 px) thinner than the scan.

**Centering did not cost the 10 on the bench's reading:** every read is inside 55/45. The
front corners on the scan look clean. The 9 more likely came from something the front
scan can't show: the back (never scanned), surface (holo scratches, print lines), or
edges. Or PSA's own centering read differed. First graded miss on a bench "10", so it
counts against reading a centering 10 as a likely grade 10.

The bench calls a reading a **Risky 10** when it is inside the line by less than 0.10 mm,
or past it by less than 0.05 mm (about one point at full-art border widths). With two-point
guides, the side's average decides once the worse end is past. A reading 0.05–0.10 mm past
shows as a yellow **PSA 9** (close call). A second Rayquaza copy (phone photo,
2026-12-04) read 58/42 at one end and 56.8 on average, and its fitted edges put L/R at
about 56/44. That is a close-call 9, not a risky 10. The Pikachu ex SAR in-hand photo
(2026-12-03) fits its edges at 20–86 µm against 6–13 µm for this scan, and its two-point
ends landed up to 0.15 mm off.

"""Card centering measurement.

Takes a flatbed scan holding one or more trading cards and, for each card,
locates two rectangles: the physical cut edge and the printed frame just
inside it.  The ratio of opposing border widths is what PSA prints on the
flip as "55/45".

Nothing here is clever about card designs.  The frame colour is learned from
a thin ring just inside each cut edge of the card being measured, so a yellow
Pokemon border, a silver holo frame and a 1999 white border are all handled
the same way; a full-art card, where that ring is not one flat colour, is
reported as "no frame found" rather than guessed at.
"""

from __future__ import annotations

import math
import os

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

Image.MAX_IMAGE_PIXELS = None

# Trading card stock, in millimetres.  Every card in the hobby is this size.
CARD_SHORT_MM = 63.0
CARD_LONG_MM = 88.0

DEFAULT_DPI = 600
SCANNER_MIN_DPI = 300  # scanners write 600/1200/2400; phones write none, or 72
CARD_MM = (63.0, 88.0)
SEGMENT_LONG_SIDE = 1600  # segmentation runs on a downscaled copy
SEGMENT_FLATTEN_FRAC = 0.20  # blur radius, as a fraction of the small image's short side
SIDES = ("left", "right", "top", "bottom")
CORNERS = (("left", "top"), ("right", "top"), ("left", "bottom"), ("right", "bottom"))

# Condition heuristics, all approximate.  A flatbed scan is flat, top-down
# light -- it cannot see what a grader sees under a raking light, so these
# only catch damage that shows as a plain colour shift or a missing patch of
# card stock.  Every hit is drawn on the image for a human to judge, the same
# way an unreadable frame is left for a human to nudge.
DEFAULT_BORDER_MM = 2.4         # fallback border width when no frame was traced
GUESS_BLUR_MM = 0.4             # quiets holo/foil speckle enough to read a rough position
GUESS_RESID_FACTOR = 3.0        # looser than trace_card's own straight-line bar
GUESS_MIN_INLIER = 0.5
CORNER_BOX_MM = 2.5             # size of the corner test square
CORNER_FLAG_SEVERITY = 0.35
WHITENING_DEPTH_MM = 4.0        # how far in from the cut edge to sample
EDGE_SEGMENT_MM = 3.0           # length of each edge sample along the border
WHITENING_FLAG = 0.30           # fraction of the way from border colour to white
SURFACE_MARGIN_MM = 2.0         # kept clear of the frame, where the trace is weakest
SURFACE_BLUR_MM = 16.0          # wider than any normal print detail or holo texture
SURFACE_GRID_MM = 2.0
SURFACE_DEVIATION_FLAG = 95.0
SURFACE_MIN_AREA_MM2 = 20.0
SURFACE_MAX_REPORT = 4


# --------------------------------------------------------------------------
# small numeric helpers
# --------------------------------------------------------------------------

def robust_line(points, iters: int = 4):
    """Least squares line through (t, v) samples, re-fit without outliers.

    Returns (slope, intercept, mean_abs_residual, inlier_fraction) or None.
    """
    if points is None or len(points) < 8:
        return None
    pts = np.asarray(points, float)
    t, v = pts[:, 0], pts[:, 1]
    m, c = np.polyfit(t, v, 1)
    keep = np.ones(len(t), bool)
    for _ in range(iters):
        resid = v - (m * t + c)
        spread = max(float(resid[keep].std()), 0.8)
        keep = np.abs(resid) < 2.5 * spread
        if keep.sum() < 8:
            break
        m, c = np.polyfit(t[keep], v[keep], 1)
    resid = np.abs(v - (m * t + c))
    return float(m), float(c), float(resid[keep].mean()), float(keep.mean())


def _refine_rect_side(rgb, side: str, pos: float, lo: int, hi: int, ppmm: float,
                       band_mm: float = 3.0, step_mm: float = 3.0):
    """Precisely locate one side of a roughly-known rectangle.

    A contour-detected quad gives a good approximate position but not a
    trustworthy angle -- a handful of imprecise corners can tilt the whole
    thing by a degree or so. This instead samples many points along the side,
    each independently finding the strongest local contrast step within a
    narrow band around the rough position, and fits a robust line through
    them -- the same outlier-rejecting fit used for every other edge in this
    file, just seeded from a rough position instead of a background search.
    """
    h, w = rgb.shape[:2]
    band = max(6, int(round(band_mm * ppmm)))
    step = max(4, int(round(step_mm * ppmm)))
    vertical = side in ("left", "right")
    # `t` walks along the side: down the rows for a left/right side, across the
    # columns for a top/bottom one. A card filling the whole photo puts its
    # side right on the image edge, so this clamp is what keeps `t` inside it.
    along = h if vertical else w
    lo, hi = max(0, lo), min(along, hi)
    a0, b0 = max(0, int(pos) - band), min(w if vertical else h, int(pos) + band)
    if b0 - a0 < 6:
        return None

    pts = []
    for t in range(lo, hi, step):
        seg = (rgb[t, a0:b0] if vertical else rgb[a0:b0, t]).astype(np.float32)
        if seg.shape[0] < 6:
            continue
        diffs = np.abs(np.diff(seg, axis=0)).sum(axis=1)
        idx = int(np.argmax(diffs))
        pts.append((t, a0 + idx + 0.5))
    return robust_line(pts)


def luma(rgb: np.ndarray) -> np.ndarray:
    a = rgb.astype(np.float32)
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


# --------------------------------------------------------------------------
# sheet loading
# --------------------------------------------------------------------------

class Sheet:
    """A decoded scan, kept around because decoding one is expensive."""

    def __init__(self, path: str):
        self.path = path
        im = Image.open(path)
        dpi = im.info.get("dpi")
        # Scanners write 300-2400 dpi. Anything else -- no tag, a phone's 72, a
        # screenshot or a slab picture saved from a web page -- says nothing
        # about real size, so the scale is a stand-in until a card is found
        # and its own 63 x 88 mm sets it (analyse_sheet).
        self.dpi_known = bool(dpi and dpi[0] and float(dpi[0]) >= SCANNER_MIN_DPI)
        self.dpi = int(round(dpi[0])) if self.dpi_known else DEFAULT_DPI
        if not self.dpi_known and _SCALE_FROM_CARDS.get(_file_tag(path)):
            self.dpi = _SCALE_FROM_CARDS[_file_tag(path)]
        # Phones store a photo the way the sensor sits (sideways) plus a tag
        # saying how to turn it. Ignoring the tag handed later steps a sideways
        # card, which they stood up by turning it the wrong way -- upside down,
        # and on a card with little readable text nothing caught it. Only
        # turned when the tag asks: transposing copies the whole image, which
        # on a 100 MB scan is a lot of memory for nothing.
        if im.getexif().get(0x0112, 1) not in (None, 1):
            im = ImageOps.exif_transpose(im)
        self.image = im.convert("RGB")
        self.h, self.w = self.image.size[1], self.image.size[0]

    @property
    def px_per_mm(self) -> float:
        return self.dpi / 25.4

    def info(self) -> dict:
        return {
            "path": self.path,
            "name": os.path.basename(self.path),
            "width": self.w,
            "height": self.h,
            "dpi": self.dpi,
        }


_CACHE: dict[str, Sheet] = {}
# A file with no scanner resolution: the dpi its cards' own size gave, kept
# past the sheet cache so a re-decode (a rotate later on) keeps the same scale.
_SCALE_FROM_CARDS: dict[tuple, float] = {}


def _file_tag(path: str) -> tuple:
    try:
        st = os.stat(path)
        return (os.path.abspath(path), st.st_size, st.st_mtime_ns)
    except OSError:
        return (os.path.abspath(path),)


def get_sheet(path: str) -> Sheet:
    path = os.path.abspath(path)
    sheet = _CACHE.get(path)
    if sheet is None:
        _CACHE.clear()  # one sheet at a time; these are hundreds of megabytes
        sheet = Sheet(path)
        _CACHE[path] = sheet
    return sheet


# --------------------------------------------------------------------------
# step 1 - find the cards on the sheet
# --------------------------------------------------------------------------

def _ink_mask(rgb: np.ndarray, thresh: int = 26) -> np.ndarray:
    """True where the scan is not blank platen white."""
    lo = rgb.min(axis=2).astype(np.int16)
    hi = rgb.max(axis=2).astype(np.int16)
    return ((255 - lo) > thresh) | ((hi - lo) > thresh)


def _white_mask(rgb: np.ndarray, floor: float = 228.0) -> np.ndarray:
    """Neutral and at least `floor` bright -- platen, under whatever light it got.

    `floor` defaults to a fixed 228 for callers working in a small crop, where
    a lighting gradient across the whole page barely matters. A caller
    checking blankness near the edge of a big scan should pass a floor
    measured from that same spot instead -- see _local_blank_floor().
    """
    lo = rgb.min(axis=2).astype(np.int16)
    hi = rgb.max(axis=2).astype(np.int16)
    return (lo > floor) & ((hi - lo) < 20)


def _local_blank_floor(arr: np.ndarray, box: tuple[int, int, int, int]) -> float:
    """What 'blank' looks like right around this box, not across the whole page.

    A scanner lid not sitting flush can put a real, page-scale brightness
    gradient across the platen -- corner-to-corner differences well past 228
    are unremarkable, and demanding that anyway means _clean_crop can never
    establish a margin near the dim side. Sampling a thin ring just outside
    the box gives a floor tuned to the light this particular card actually
    got, while the existing neutral-colour check still keeps real card
    content from ever passing as background.
    """
    x0, y0, x1, y1 = box
    h, w = arr.shape[:2]
    pad = 6
    strips = []
    if y0 - pad >= 0:
        strips.append(arr[y0 - pad:y0, x0:x1])
    if y1 + pad <= h:
        strips.append(arr[y1:y1 + pad, x0:x1])
    if x0 - pad >= 0:
        strips.append(arr[y0:y1, x0 - pad:x0])
    if x1 + pad <= w:
        strips.append(arr[y0:y1, x1:x1 + pad])
    strips = [s.reshape(-1, 3) for s in strips if s.size]
    if not strips:
        return 228.0
    sample = np.concatenate(strips)
    # a touch below the sampled level, so the ring's own dimmest pixels don't
    # fail the very floor that was measured from them
    return max(180.0, float(np.median(sample.min(axis=1))) - 8.0)


def _runs(profile: np.ndarray, thresh: float, min_len: int) -> list[tuple[int, int]]:
    on = profile > thresh
    out, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= min_len:
                out.append((start, i - 1))
            start = None
    if start is not None and len(on) - start >= min_len:
        out.append((start, len(on) - 1))
    return out


def _flatten_illumination(rgb: np.ndarray, blur_frac: float = SEGMENT_FLATTEN_FRAC) -> np.ndarray:
    """Cancel a slow lighting gradient before thresholding for blank platen.

    A scanner lid that isn't sitting flush -- propped open a little by a
    thick or double-sleeved card -- lets ambient light fall off unevenly
    across the bed, so platen at one corner can read 40+ levels darker than
    at another. That's still nowhere near a card's own contrast, but it is
    enough to push huge stretches of true background above the "blank"
    threshold everywhere, so no row or column ever reads clean enough to
    mark a break -- every card on the page ends up merged into one region.

    The fix is the standard flat-field trick: estimate the local background
    level with a blur wide enough to represent a slow, page-scale gradient
    rather than any one card, then rescale each pixel against its own local
    background so a shadowed corner of platen reads the same as a lit one.
    Two adjacent cards are not "background" to this blur either, but their
    own edges survive because the correction only removes slow trends, not
    the sharp step at a card's boundary.
    """
    h, w = rgb.shape[:2]
    radius = max(15.0, blur_frac * min(h, w))
    bg = np.asarray(Image.fromarray(rgb).filter(ImageFilter.GaussianBlur(radius))).astype(np.float32)
    bg = np.clip(bg, 40.0, None)  # keep dark card interiors from blowing up the ratio
    target = float(np.percentile(bg, 92))  # roughly "how bright the platen truly is"
    corrected = rgb.astype(np.float32) * (target / bg)
    return np.clip(corrected, 0, 255).astype(np.uint8)


def segment(sheet: Sheet) -> list[dict]:
    """Split the sheet into candidate card regions, in full-resolution pixels."""
    scale = min(1.0, SEGMENT_LONG_SIDE / max(sheet.w, sheet.h))
    small = np.asarray(sheet.image.resize(
        (max(1, int(sheet.w * scale)), max(1, int(sheet.h * scale))), Image.BILINEAR))
    mask = _ink_mask(_flatten_illumination(small))
    min_short = max(4, int(CARD_SHORT_MM * sheet.px_per_mm * scale * 0.55))

    boxes = []
    for y0, y1 in _runs(mask.mean(axis=1), 0.03, min_short):
        strip = mask[y0:y1 + 1]
        for x0, x1 in _runs(strip.mean(axis=0), 0.03, min_short):
            cell = strip[:, x0:x1 + 1]
            rows = np.flatnonzero(cell.mean(axis=1) > 0.15)
            cols = np.flatnonzero(cell.mean(axis=0) > 0.15)
            if rows.size < 4 or cols.size < 4:
                continue
            boxes.append((x0 + cols[0], y0 + rows[0], x0 + cols[-1], y0 + rows[-1]))

    # The box is only as precise as the downscaled mask it came from, so "at
    # the scan's edge" has to allow one of its pixels -- about 4 full-res px
    # on a 600 dpi letter scan. A box running off the bottom of one reaches
    # y=6596 of 6600 at most, which a fixed 2 px tolerance never matched.
    edge = int(math.ceil(1 / scale)) + 1
    out = []
    for bx0, by0, bx1, by1 in boxes:
        x0, y0 = int(bx0 / scale), int(by0 / scale)
        x1, y1 = int(math.ceil(bx1 / scale)), int(math.ceil(by1 / scale))
        w_mm, h_mm = (x1 - x0) / sheet.px_per_mm, (y1 - y0) / sheet.px_per_mm
        if min(w_mm, h_mm) < CARD_SHORT_MM * 0.55 or max(w_mm, h_mm) < CARD_LONG_MM * 0.5:
            continue
        out.append({
            "index": len(out),
            "box": [x0, y0, x1, y1],
            "touchesSheet": {
                "left": x0 <= edge, "top": y0 <= edge,
                "right": x1 >= sheet.w - 1 - edge, "bottom": y1 >= sheet.h - 1 - edge,
            },
        })

    # Each card is traced inside its own crop, and the trace works by walking
    # in through blank platen -- so every crop edge has to sit on clean
    # background, not on the sleeve of the card lying next to it.
    for region in out:
        region["cropBox"] = _clean_crop(sheet, region["box"])
    return out


def _clean_crop(sheet: Sheet, box, margin_mm: float = 4.0) -> list[int]:
    """Grow the box outward as far as the background stays blank."""
    x0, y0, x1, y1 = box
    reach = int(round(margin_mm * sheet.px_per_mm))
    arr = np.asarray(sheet.image)
    floor = _local_blank_floor(arr, box)

    def blank(line) -> bool:
        return float(_white_mask(line[:, None, :] if line.ndim == 2 else line, floor).mean()) > 0.92

    # How far past the box to keep looking for the first blank line before
    # giving up. Segmentation boxes a tilted card by its rows/columns of mostly
    # ink, which trims the corners that stick out -- a card 1 degree off on an
    # 88 mm edge has a corner ~1.5 mm beyond its box, so the first lines past
    # the box aren't blank yet even though the platen is right there. Giving up
    # at 0.6 mm left those cards with no margin at all on two sides, the trace
    # ran into the crop edge, and the skew came out at less than half its real
    # value. 3 mm covers a placement up to about 2 degrees off.
    lead = int(round(3.0 * sheet.px_per_mm))

    def grow(fixed_lo, fixed_hi, start, limit, stepdir, horizontal):
        best, established = start, False
        for step in range(1, max(2, (reach + lead) // 4)):
            nxt = start + stepdir * 4 * step
            if not (0 <= nxt < limit):
                break
            line = (arr[nxt, fixed_lo:fixed_hi] if horizontal
                    else arr[fixed_lo:fixed_hi, nxt])
            if blank(line):
                best, established = nxt, True
            elif established or 4 * step > lead:
                break
        return best

    top = grow(x0, x1, y0, sheet.h, -1, True)
    bottom = grow(x0, x1, y1, sheet.h, +1, True)
    left = grow(y0, y1, x0, sheet.w, -1, False)
    right = grow(y0, y1, x1, sheet.w, +1, False)
    return [max(0, left), max(0, top), min(sheet.w, right + 1), min(sheet.h, bottom + 1)]


# --------------------------------------------------------------------------
# step 2 - the cut edge
# --------------------------------------------------------------------------

def _scanlines(arr2d, side: str, step: int):
    """Yield (t, line, to_coord) with the line running from outside inward."""
    h, w = arr2d.shape[:2]
    if side == "left":
        for y in range(0, h, step):
            yield y, arr2d[y], (lambda i: i)
    elif side == "right":
        for y in range(0, h, step):
            yield y, arr2d[y][::-1], (lambda i, w=w: w - 1 - i)
    elif side == "top":
        for x in range(0, w, step):
            yield x, arr2d[:, x], (lambda i: i)
    else:
        for x in range(0, w, step):
            yield x, arr2d[:, x][::-1], (lambda i, h=h: h - 1 - i)


def _runs_along(mask: np.ndarray, side: str, ppmm: float, step: int = 8):
    """Walk in from one side; record where the masked band starts and ends.

    Returns (outer points, inner points, fraction of scanlines with no margin).
    The band is allowed short interruptions -- a sleeve seam or a print speck
    inside a border should not be mistaken for the end of it.
    """
    run = max(3, int(round(0.25 * ppmm)))
    hole = max(4, int(round(0.55 * ppmm)))
    outer, inner, no_margin, total = [], [], 0, 0
    for t, line, to_coord in _scanlines(mask, side, step):
        n = line.size
        if n < run + hole:
            continue
        total += 1
        on = line.astype(np.int32)
        solid = np.convolve(on, np.ones(run, np.int32), "valid")
        starts = np.flatnonzero(solid == run)
        if starts.size == 0:
            continue
        s = int(starts[0])
        empty = np.convolve(1 - on, np.ones(hole, np.int32), "valid")
        ends = np.flatnonzero(empty == hole)
        ends = ends[ends > s]
        # Where the band starts and where it ends are separate measurements,
        # and each is only valid when it actually happened inside the line:
        # s == 0 means the band already touches the crop boundary, so all
        # that's known is that the edge is at or beyond it -- a censored
        # reading. Recording it as a point at the boundary stacks a flat
        # cluster into the line fit that drags a tilted edge toward vertical
        # (a card tilted 1 degree read as 0.4 because over half its left-edge
        # points sat at x=0), and robust_line can't reject a cluster that
        # large as outliers. Likewise a band that never ends inside the line
        # (a card running off the far side of the scan) says nothing about
        # its inner edge -- but its outer edge was still measured cleanly,
        # and dropping that too left a cut-off card with too few points on
        # its one good side to fit at all.
        if s == 0:
            no_margin += 1
        else:
            outer.append((t, to_coord(s - 0.5)))
        if ends.size:
            inner.append((t, to_coord(int(ends[0]) - 0.5)))
    return outer, inner, (no_margin / total if total else 0.0)


def _trace_band(mask: np.ndarray, ppmm: float, lenient: bool = False) -> dict:
    """Outer and inner line of the masked band, on all four sides.

    A scanline with no margin before the band starts is normally a sign the
    edge ran past the platen, and is always rejected outright on a scan. A
    photo can pass lenient=True: there, no-margin is just as often one
    scanline's worth of glare, which robust_line's own outlier rejection
    already discards fine, so the fit is trusted unless it *itself* lands
    within a pixel or two of the crop's own edge -- what a genuinely absent
    margin looks like once fit rather than raw-counted, since a confident
    line through nothing but noise (every scanline clipped, as under heavy
    glare) still lands there too.
    """
    h, w = mask.shape[:2]
    out = {}
    for side in SIDES:
        o, i, no_margin = _runs_along(mask, side, ppmm)
        clipped = no_margin > 0.30
        fit = robust_line(o)
        if fit is not None and clipped:
            reject = True
            if lenient:
                at = h / 2.0 if side in ("left", "right") else w / 2.0
                pos = fit[0] * at + fit[1]
                limit = 0.0 if side in ("left", "top") else (w if side == "right" else h)
                reject = abs(pos - limit) < 2.0
            if reject:
                fit = None
        out[side] = {
            "outer": fit,
            "inner": robust_line(i),
            "clipped": clipped,
        }
    return out


def _colour_band(rgb: np.ndarray, colour: np.ndarray, tol: float) -> np.ndarray:
    return np.abs(rgb.astype(np.float32) - colour).sum(axis=2) <= tol


def _ring(rgb: np.ndarray, box, ppmm: float, near_mm: float, far_mm: float):
    """Median colour and spread of a ring at a given depth inside a box."""
    x0, y0, x1, y1 = box
    a, b = int(round(near_mm * ppmm)), int(round(far_mm * ppmm))
    if x1 - x0 < 3 * b or y1 - y0 < 3 * b:
        return None, 999.0
    strips = [rgb[y0 + a:y1 - a, x0 + a:x0 + b], rgb[y0 + a:y1 - a, x1 - b:x1 - a],
              rgb[y0 + a:y0 + b, x0 + a:x1 - a], rgb[y1 - b:y1 - a, x0 + a:x1 - a]]
    strips = [s.reshape(-1, 3) for s in strips if s.size]
    if not strips:
        return None, 999.0
    ring = np.concatenate(strips).astype(np.float32)
    colour = np.median(ring, axis=0)
    return colour, float(np.median(np.abs(ring - colour).sum(axis=1)))


def _card_band(rgb: np.ndarray, bg=None) -> np.ndarray:
    """Everything meaningfully different from the background behind the card.

    On a scan that background is the scanner platen, always near-white; on a
    photo it can be anything, so a photo caller passes its own sampled colour.
    The threshold is set well above what a clear sleeve contributes, so a
    dark full-art card still reads while the sleeve around it does not.
    """
    bg = np.array([255.0, 255.0, 255.0]) if bg is None else np.asarray(bg, dtype=np.float32)
    return np.abs(rgb.astype(np.float32) - bg).sum(axis=2) > 130.0


SLEEVE_MAX_CHROMA = 12    # sleeve plastic and the shadow inside it are colourless...
SLEEVE_MIN_LUMA = 140     # ...and never darker than this, even in a lid shadow


def _card_body(rgb: np.ndarray) -> np.ndarray:
    """The card itself, excluding a sleeve and the shadow the card casts in it.

    _card_band asks "how far from white", which a clear sleeve over a
    lid-shadowed platen can clear just as well as card stock -- on a real
    scan it put the outer guides ~1.3 mm out on the sleeve. What a sleeve
    and its shadow have in common is that they are colourless and fairly
    light (measured 147-229 grey across one), while a card's edge is dark,
    coloured, or both. This misreads a card whose own border is light,
    neutral silver, which is why trace_card only reaches for it when the
    ordinary trace has already come out too big to be a card.
    """
    a = rgb.astype(np.int16)
    chroma = a.max(axis=2) - a.min(axis=2)
    return ~((chroma < SLEEVE_MAX_CHROMA) & (luma(rgb) > SLEEVE_MIN_LUMA))


def _undersize(band: dict, shape, ppmm: float, slack_mm: float = 0.4) -> bool:
    """Whether a traced rectangle is smaller than any card -- it cut into the card."""
    nominal = {"x": CARD_SHORT_MM * ppmm, "y": CARD_LONG_MM * ppmm}
    for a, b, axis in (("left", "right", "x"), ("top", "bottom", "y")):
        pa, pb = _evaluate(band, a, shape), _evaluate(band, b, shape)
        if pa is not None and pb is not None and (pb - pa) < nominal[axis] - slack_mm * ppmm:
            return True
    return False


def _oversize(band: dict, shape, ppmm: float, slack_mm: float = 0.8) -> bool:
    """Whether a traced rectangle is bigger than any card -- the sleeve sign."""
    nominal = {"x": CARD_SHORT_MM * ppmm, "y": CARD_LONG_MM * ppmm}
    for a, b, axis in (("left", "right", "x"), ("top", "bottom", "y")):
        pa, pb = _evaluate(band, a, shape), _evaluate(band, b, shape)
        if pa is not None and pb is not None and (pb - pa) > nominal[axis] + slack_mm * ppmm:
            return True
    return False


def _ink_box(rgb: np.ndarray):
    ink = ~_white_mask(rgb)
    rows = np.flatnonzero(ink.mean(axis=1) > 0.5)
    cols = np.flatnonzero(ink.mean(axis=0) > 0.5)
    if rows.size < 8 or cols.size < 8:
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])


def _evaluate(band: dict, side: str, shape) -> float | None:
    fit = band[side]["outer"]
    if fit is None:
        return None
    at = shape[0] / 2.0 if side in ("left", "right") else shape[1] / 2.0
    return fit[0] * at + fit[1]


def _rect_from(band: dict, shape, ppmm: float):
    """The card rectangle implied by a traced band, rebuilding missing sides."""
    pos = {s: _evaluate(band, s, shape) for s in SIDES}
    nominal = {"x": CARD_SHORT_MM * ppmm, "y": CARD_LONG_MM * ppmm}
    for a, b, axis in (("left", "right", "x"), ("top", "bottom", "y")):
        if pos[a] is None and pos[b] is None:
            return None
        if pos[a] is None:
            pos[a] = pos[b] - nominal[axis]
        elif pos[b] is None:
            pos[b] = pos[a] + nominal[axis]
    h, w = shape[0], shape[1]
    x0, x1 = max(0, int(pos["left"])), min(w, int(pos["right"]))
    y0, y1 = max(0, int(pos["top"])), min(h, int(pos["bottom"]))
    if x1 - x0 < 40 or y1 - y0 < 40:
        return None
    return x0, y0, x1, y1


def _span_error(band: dict, shape, ppmm: float) -> float:
    nominal = {"x": CARD_SHORT_MM * ppmm, "y": CARD_LONG_MM * ppmm}
    worst = 0.0
    for a, b, axis in (("left", "right", "x"), ("top", "bottom", "y")):
        pa, pb = _evaluate(band, a, shape), _evaluate(band, b, shape)
        if pa is None or pb is None:
            continue
        worst = max(worst, abs((pb - pa) - nominal[axis]))
    return worst


def trace_card(rgb: np.ndarray, ppmm: float, bg=None, lenient: bool = False,
               extra_depths: tuple = (), known_rect=None, refine_known_rect: bool = True) -> dict:
    """Find the cut edge and the print frame in a deskewed card crop.

    A card's border colour runs right up to the cut edge, so both rectangles
    come out of one band: its outside is the cut edge, its inside is the
    frame.  The border has to be sampled at a depth measured from the card
    itself -- a penny sleeve sits a millimetre outside it and would otherwise
    be sampled instead -- so the card is located first, roughly, by what
    stands out from the background behind it (the platen for a scan, a
    caller-supplied colour for a photo).  Depths are then tried from the very
    edge inward: a shallow one catches the thin printed frame of a full-art
    card, a deep one the wide border of an ordinary one.  Whichever produces
    a 63 x 88 mm rectangle is the reading that was right.  extra_depths adds
    further (near, far) candidates beyond the ones tuned for a bare card's
    own border -- a rigid toploader holds the card much further in than any
    sleeve does, so a photo of one needs depths a scan never has to try.

    known_rect skips all of that and trusts a cut edge measured some other
    way (a photo's own contour-detected quad, mapped through its perspective
    correction) -- useful exactly when a toploader sits so close to the card
    that no clean background margin is left for a colour search to find. The
    ring-sampling depth search still runs, but only to find the frame inside
    that already-known rectangle.

    refine_known_rect additionally re-measures each side with a narrow-band
    scanline search, for when known_rect is only approximate (a toploader's
    edge, found a little imprecisely). Turn it off when known_rect has no
    real margin to refine against at all (an image cropped tight to the
    card, with nothing outside it) -- refining there has nothing genuine to
    find and fits whatever internal print detail or compression noise is
    nearest instead, by a different amount on each side, which distorts the
    rectangle rather than sharpening it.
    """
    shape = rgb.shape[:2]
    straight = max(3.0, 0.22 * ppmm)
    inside_sleeve = False
    body = None
    if known_rect is None:
        base = _trace_band(_card_band(rgb, bg), ppmm, lenient)
        # "Far enough from white" also takes in the soft grey a flatbed lamp
        # casts along a card's edges -- measured, it read nearly every card
        # 0.3-0.6 mm too wide, mostly on two sides, which on a full art (whose
        # cut edge comes from here) is a couple of points of centering every
        # time. A sleeve or the shadow inside one does the same, only more.
        # On a scan, look again for the card body itself and keep it whenever
        # it lands closer to a real card without losing a side or cutting
        # into the card -- that last guard is what protects a card whose own
        # border is light neutral silver, which the body test can't see. A
        # photo's background isn't light platen, so none of this applies there.
        #
        # A bordered card takes its cut edge from its border colour instead,
        # which never had this problem, so the tighter edge only replaces
        # `base` outright for a real sleeve (where the ring sampling below
        # would otherwise land on the sleeve); otherwise it's kept aside for
        # the no-border return at the end.
        if bg is None:
            inner = _trace_band(_card_body(rgb), ppmm, lenient)
            kept_sides = all(inner[s]["outer"] is not None
                             for s in SIDES if base[s]["outer"] is not None)
            if (kept_sides and not _undersize(inner, shape, ppmm)
                    and _span_error(inner, shape, ppmm) < _span_error(base, shape, ppmm)):
                body = inner
                if _oversize(base, shape, ppmm):
                    base, inside_sleeve = inner, True
        rect = _rect_from(base, shape, ppmm)
        if rect is None:
            return {"cut": base, "frame": None, "spread": 999.0, "kind": "unreadable"}
    else:
        rect = known_rect
        x0, y0, x1, y1 = rect
        flat = lambda pos: (0.0, pos, 0.0, 1.0)

        def refine(*a):
            if not refine_known_rect:
                return None
            fit = _refine_rect_side(*a)
            # a real margin, even a thin one, fits cleanly (low residual, high
            # inlier fraction); a side with nothing genuine to find still
            # returns *a* fit, just a noisy one -- reject those individually
            # rather than trusting or discarding all four sides together, since
            # one image can have a real, if thin, margin on some sides and
            # none at all on others.
            if fit is None or fit[2] > straight or fit[3] < 0.85:
                return None
            return fit

        base = {
            "left": {"outer": refine(rgb, "left", x0, y0, y1, ppmm) or flat(x0),
                     "inner": None, "clipped": False},
            "right": {"outer": refine(rgb, "right", x1, y0, y1, ppmm) or flat(x1),
                      "inner": None, "clipped": False},
            "top": {"outer": refine(rgb, "top", y0, x0, x1, ppmm) or flat(y0),
                    "inner": None, "clipped": False},
            "bottom": {"outer": refine(rgb, "bottom", y1, x0, x1, ppmm) or flat(y1),
                       "inner": None, "clipped": False},
        }
    best = None
    depths = ((0.15, 0.70), (0.35, 1.05), (0.70, 1.70),
              (1.30, 2.30), (2.10, 3.10)) + tuple(extra_depths)
    for near, far in depths:
        colour, spread = _ring(rgb, rect, ppmm, near, far)
        if colour is None or spread > 90.0:
            continue
        band = _trace_band(_colour_band(rgb, colour, max(48.0, 3.0 * spread)), ppmm, lenient)
        # A side the card-vs-background trace found with a clear margin can't
        # come back clipped from a reading of the card's own border colour --
        # if it does, that colour also matches the background there (a dark
        # border against a lid-shadowed platen, say) and the band has run
        # straight out into it. _span_error alone can't catch this, since it
        # only compares sides that were found and so passes a reading that
        # lost two of them.
        if known_rect is None and any(base[s]["outer"] is not None and band[s]["outer"] is None
                                      for s in SIDES):
            continue
        err = _span_error(band, shape, ppmm)
        if err > 0.9 * ppmm:
            continue
        good = sum(1 for s in SIDES if band[s]["inner"] is not None
                   and band[s]["inner"][2] < straight)
        if good < 2:
            continue
        score = 6.0 * good - err / ppmm - 0.03 * spread
        if best is None or score > best[0]:
            best = (score, spread, band, colour)

    if best is None:
        return {"cut": body or base, "frame": None, "spread": 999.0, "kind": "no-frame",
                "insideSleeve": inside_sleeve}
    # traced["cut"] is what downstream reads for edge position; traced["frame"]
    # is only ever read for its inner line, so trusting the known rect for cut
    # here doesn't discard anything the frame search found.
    return {"cut": base if known_rect is not None else best[2], "frame": best[2],
            "spread": best[1], "kind": "bordered" if best[1] <= 40.0 else "full-art",
            "colour": best[3], "insideSleeve": inside_sleeve}


# Full-art frame finding. Tuned against two TAG-graded cards (Mew ex and
# Mewtwo ex 30C) and six hand-placed cards; see benchmark.py.
FA_CHUNK_MM = 4.0          # length of edge averaged into one profile
FA_REF_MM = (0.5, 1.6)     # depth that is certainly border, in from the cut edge
FA_SEARCH_MM = (1.3, 4.5)  # depth a full-art frame can sit at
FA_SIDE_TOL_MM = 0.7       # a side this far from the others' median is art or text
FA_STEP_MM = 0.25          # half-width of the before/after windows of a step
FA_MIN_STEP = 3.0          # weakest step a chunk can show the frame with
FA_CLEAR_STEP = 6.0        # a step this sharp is a clear sighting; weaker ones count partly
FA_LINE_SHARE = 0.7        # lines this close to the best support compete; the outermost wins
FA_CHUNK_TOL_MM = 0.25     # a chunk agrees with its side within this
FA_MIN_AGREEMENT = 0.7     # share of chunks that must show the line to keep a side


def _fa_smooth(v: np.ndarray) -> np.ndarray:
    return np.apply_along_axis(lambda x: np.convolve(x, np.ones(3) / 3.0, "same"), 0, v)


def _fa_profiles(rgb: np.ndarray, side: str, cut: dict, ppmm: float):
    """Chunk profiles inward from one cut edge: (edge offset, centres, feats).

    feats is chunks x depth x 4: mean R, G, B across the chunk, and the
    luma's standard deviation across it -- the texture.
    """
    h, w = rgb.shape[:2]
    a = rgb.astype(np.float32)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    vertical = side in ("left", "right")
    lo = (cut["top"] if vertical else cut["left"]) + 2.5 * ppmm
    hi = (cut["bottom"] if vertical else cut["right"]) - 2.5 * ppmm
    step = int(round(FA_CHUNK_MM * ppmm))
    depth = int(round(FA_SEARCH_MM[1] * ppmm)) + 8
    o = int(round(cut[side]))
    if side in ("left", "top"):
        if o < 0 or o + depth > (w if vertical else h):
            return o, np.array([]), np.array([])
    elif o - depth < 0 or o > (w if vertical else h):
        return o, np.array([]), np.array([])
    centres, feats = [], []
    t_max = h if vertical else w
    for t0 in range(int(max(0, lo)), int(min(t_max, hi)) - step + 1, step):
        t1 = t0 + step
        if side == "left":
            sl, ax, rev = (slice(t0, t1), slice(o, o + depth)), 0, False
        elif side == "right":
            sl, ax, rev = (slice(t0, t1), slice(o - depth, o)), 0, True
        elif side == "top":
            sl, ax, rev = (slice(o, o + depth), slice(t0, t1)), 1, False
        else:
            sl, ax, rev = (slice(o - depth, o), slice(t0, t1)), 1, True
        block, lb = a[sl], lum[sl]
        f = np.concatenate([block.mean(axis=ax), lb.std(axis=ax)[:, None]], axis=1)
        if rev:
            f = f[::-1]
        centres.append((t0 + t1) / 2.0)
        feats.append(f)
    return o, np.array(centres), np.array(feats)


def _fa_inset(side: str, cut: dict, o: int, depth: float) -> float:
    """A depth along a _fa_profiles profile, as px in from the cut edge.

    Profile index j is pixel o + j on the left/top, but pixel o - 1 - j on the
    right/bottom (the slice there ends at o, exclusive, and is read backwards).
    Taking the index itself as the inset put every right and bottom frame a
    pixel too far out -- the right border read ~0.06 mm narrow on confirmed
    phone photos, a steady lean towards the left in L/R -- and o is the cut
    rounded, so up to another half pixel either way on every side.
    """
    if side in ("left", "top"):
        return depth + (o - cut[side])
    return depth + 1.0 + (cut[side] - o)


def _fa_norms(prof: np.ndarray, ppmm: float):
    """Typical value and spread of each feature over the certain-border depth."""
    r0, r1 = int(FA_REF_MM[0] * ppmm), int(FA_REF_MM[1] * ppmm)
    ref = prof[r0:r1]
    m = np.median(ref, axis=0)
    spread = np.maximum(np.median(np.abs(ref - m), axis=0) * 1.4826, [4.0, 4.0, 4.0, 3.0])
    return m, spread


def _fa_step_scores(prof: np.ndarray, ppmm: float, lo_mm: float, hi_mm: float, spread):
    """How sharp a step each depth in [lo, hi] mm is: (depth indices, scores, half-window).

    A step compares the mean colour and texture just outside a depth with just
    inside it, in units of the border's own spread, so a jump from silver to
    black and a quiet change from rough foil to a smooth bar both register.
    """
    k = max(2, int(round(FA_STEP_MM * ppmm)))
    i0, i1 = max(k, int(lo_mm * ppmm)), min(len(prof) - k, int(hi_mm * ppmm))
    idx = np.arange(i0, i1)
    if len(idx) == 0:
        return idx, np.zeros(0), k
    cs = np.concatenate([np.zeros((1, prof.shape[1])), np.cumsum(prof, axis=0)], axis=0)
    before = (cs[idx] - cs[idx - k]) / k
    after = (cs[idx + k] - cs[idx]) / k
    scores = (np.abs(after[:, :3] - before[:, :3]).sum(axis=1) / spread[:3].sum()
              + np.abs(after[:, 3] - before[:, 3]) / spread[3])
    return idx, scores, k


def _fa_subpixel(prof: np.ndarray, i: int, k: int) -> float:
    """Where, near depth i, the profile is halfway from its outside to its inside."""
    before, after = prof[i - k:i].mean(axis=0), prof[i:i + k].mean(axis=0)
    span = after - before
    total = float(np.dot(span, span)) or 1.0
    vals = [float(np.dot(prof[j] - before, span)) / total for j in range(i - k, i + k)]
    for jj in range(1, len(vals)):
        if vals[jj - 1] < 0.5 <= vals[jj]:
            return float(i - k + jj - 1 + (0.5 - vals[jj - 1]) / (vals[jj] - vals[jj - 1]))
    return float(i)


def _fa_peaks(prof: np.ndarray, ppmm: float, lo_mm: float, hi_mm: float, spread):
    """Every local maximum of the step score in [lo, hi] mm: [(depth px, strength)]."""
    idx, scores, k = _fa_step_scores(prof, ppmm, lo_mm, hi_mm, spread)
    out = []
    for n in range(len(scores)):
        left = scores[n - 1] if n > 0 else -1.0
        right = scores[n + 1] if n + 1 < len(scores) else -1.0
        if scores[n] >= left and scores[n] >= right:
            out.append((_fa_subpixel(prof, int(idx[n]), k), float(scores[n])))
    return out


def _fa_line_at(depth: float, chunk_peaks: list, tol: float):
    """The chunks that show an edge at `depth`: (median depth, chunks showing it, support).

    A chunk shows it if any of its own steps (not just its strongest) of at
    least FA_MIN_STEP sits within `tol`. That's the point: where artwork
    crosses the border, a chunk has a louder edge deeper in, but the frame
    is still there in it as a step of its own, and it still counts. Support
    weighs each chunk by how clear its step is, up to FA_CLEAR_STEP, so the
    clean stretches of an edge -- the few spots a person lines a guide up
    on -- count fully and a faint step counts partly.
    """
    found = []
    for peaks in chunk_peaks:
        near = [(abs(d - depth), d, s) for d, s in peaks if abs(d - depth) <= tol and s >= FA_MIN_STEP]
        if near:
            _, d, s = min(near)
            found.append((d, s))
    if not found:
        return None
    ds = np.array([d for d, _ in found])
    support = float(np.minimum(1.0, np.array([s for _, s in found]) / FA_CLEAR_STEP).sum())
    return float(np.median(ds)), len(found), support


def _fa_side(feats: np.ndarray, prof: np.ndarray, ppmm: float, lo_mm: float, hi_mm: float, spread):
    """The frame on one side within [lo, hi] mm: (depth px, share of chunks showing it) or None.

    Each step of the side's median profile is a candidate line. The chunks
    then vote on each one: a real frame is one straight line, so it shows up
    at the same depth in nearly every chunk, where an edge in the artwork
    shows up in only some of them. Two candidates the chunks place at the
    same depth are one line. Of the lines with close to the best support,
    the outermost is the frame -- the first real edge in from the cut, not a
    stronger one inside the art.
    """
    tol = FA_CHUNK_TOL_MM * ppmm
    chunk_peaks = [_fa_peaks(_fa_smooth(f), ppmm, lo_mm, hi_mm, spread) for f in feats]
    lines = [ln for d, _ in _fa_peaks(prof, ppmm, lo_mm, hi_mm, spread)
             if (ln := _fa_line_at(d, chunk_peaks, tol)) is not None]
    kept = []
    for ln in sorted(lines, key=lambda l: -l[2]):
        if not any(abs(k[0] - ln[0]) <= tol for k in kept):
            kept.append(ln)
    if not kept:
        return None
    best = max(l[2] for l in kept)
    depth, shown, _ = min((l for l in kept if l[2] >= FA_LINE_SHARE * best), key=lambda l: l[0])
    return depth, shown / len(feats)


FLAT_BORDER_TEXTURE = 4.0  # luma std across a chunk: a printed flat border is smoother than this
FLAT_LEAVE = 3.0           # how far (in border-spread units, as _fa_step_scores) a chunk must leave its border...
FLAT_LEAVE_RUN_MM = 0.4    # ...and for how long, to count as the frame


def flat_border_frame(rgb: np.ndarray, cut: dict, ppmm: float) -> dict:
    """The printed frame of a flat-bordered card the colour band couldn't trace.

    The band tracer matches one border colour for the whole card. Under a
    phone's uneven light that fails on a plain bordered card: on a vintage
    Japanese Sandslash (2026-12-02) the top and bottom border read 60-80 off
    the card's median border colour, further than its pale orange panel sits
    from the border right beside it, so no single tolerance separates them.
    The full-art reader then took over and went for the *strongest* step, which
    on a bordered card is often a black rule or text inside the panel.

    A flat border is the simplest case there is: each chunk of edge is
    compared with its own border colour (FA_REF_MM in, so a light gradient
    along the side doesn't matter), and the frame is the first depth where
    colour or texture leaves it and stays gone. Only sides whose border is
    smooth print qualify -- a foil border is speckled, and stays with
    full_art_frame. Returns {side: (inset px, agreement)} like full_art_frame.
    """
    r0, r1 = int(FA_REF_MM[0] * ppmm), int(FA_REF_MM[1] * ppmm)
    lo, hi = int(FA_SEARCH_MM[0] * ppmm), int(FA_SEARCH_MM[1] * ppmm)
    run = max(3, int(round(FLAT_LEAVE_RUN_MM * ppmm)))
    k = max(2, int(round(FA_STEP_MM * ppmm)))
    tol = FA_CHUNK_TOL_MM * ppmm
    out = {}
    for side in SIDES:
        o, _, feats = _fa_profiles(rgb, side, cut, ppmm)
        if len(feats) < 4:
            out[side] = (None, 0.0)
            continue
        prof = _fa_smooth(np.median(feats, axis=0))
        _, spread = _fa_norms(prof, ppmm)
        if np.median(prof[r0:r1, 3]) > FLAT_BORDER_TEXTURE:
            out[side] = (None, 0.0)
            continue
        depths = []
        for f in feats:
            f = _fa_smooth(f)
            ref = np.median(f[r0:r1], axis=0)
            dist = (np.abs(f[:, :3] - ref[:3]).sum(axis=1) / spread[:3].sum()
                    + np.abs(f[:, 3] - ref[3]) / spread[3])
            start = max(lo, k)
            if dist[start] > FLAT_LEAVE:
                # already off the border where the search begins: a border
                # narrower than FA_SEARCH_MM's start, which this can't place
                continue
            for i in range(start, min(hi, len(f) - max(run, k))):
                if np.all(dist[i:i + run] > FLAT_LEAVE):
                    # i is the first depth that's left the border; the edge
                    # is the halfway point of the step that got it there
                    depths.append(_fa_subpixel(f, i, k))
                    break
        if len(depths) < 0.5 * len(feats):
            out[side] = (None, len(depths) / len(feats))
            continue
        depth = float(np.median(depths))
        agree = float(np.mean(np.abs(np.array(depths) - depth) <= tol)) * len(depths) / len(feats)
        out[side] = (_fa_inset(side, cut, o, depth), agree) if agree >= FA_MIN_AGREEMENT else (None, agree)
    return out


def full_art_frame(rgb: np.ndarray, cut: dict, ppmm: float) -> dict:
    """The printed frame of a full-art card, per side: {side: (inset px, agreement)}.

    The colour-band tracer gives up on these: the border is a speckled foil
    whose single pixels vary as much as the edge itself does. Averaging a few
    millimetres of edge into one profile cancels the speckle and leaves the
    frame as a clean step, and texture is measured alongside colour, because
    some frames open onto a flat black bar barely darker than the border but
    far smoother.

    Each side is read the way a person places the guide by eye: find the
    straight line the clear stretches of the edge agree on, and ignore the
    stretches where the art, the name bar or the attack text crosses it (see
    _fa_side). A side needs FA_MIN_AGREEMENT of its chunks to show that line,
    or it is left to a person.

    A full-art border is printed close to the same width all round, so a side
    landing far from the others' median is art or text, not frame -- that
    side is searched again only near the others' width.
    """
    data = {}
    for side in SIDES:
        o, _, feats = _fa_profiles(rgb, side, cut, ppmm)
        if len(feats) < 4:
            data[side] = None
            continue
        prof = _fa_smooth(np.median(feats, axis=0))
        data[side] = (feats, prof, _fa_norms(prof, ppmm)[1], o)

    def read(side, lo_mm, hi_mm):
        feats, prof, spread, _ = data[side]
        return _fa_side(feats, prof, ppmm, lo_mm, hi_mm, spread)

    lo, hi = FA_SEARCH_MM
    first = {s: read(s, lo, hi) if data[s] else None for s in SIDES}
    ok = {s: r for s, r in first.items() if r is not None and r[1] >= FA_MIN_AGREEMENT}

    out = {}
    for side in SIDES:
        if data[side] is None:
            out[side] = (None, 0.0)
            continue
        found = first[side]
        others = [r[0] for s, r in ok.items() if s != side]
        if len(others) >= 2:
            ref = float(np.median(others))
            if side not in ok or abs(found[0] - ref) > FA_SIDE_TOL_MM * ppmm:
                found = read(side, max(lo, ref / ppmm - FA_SIDE_TOL_MM), ref / ppmm + FA_SIDE_TOL_MM)
        if found is None or found[1] < FA_MIN_AGREEMENT:
            out[side] = (None, 0.0 if found is None else found[1])
        else:
            out[side] = (_fa_inset(side, cut, data[side][3], found[0]), found[1])
    return out


def guess_frame(rgb: np.ndarray, rect: tuple[int, int, int, int], ppmm: float) -> dict:
    """A rough per-side frame position for a card trace_card gave up on.

    Never feeds a measurement, a flag or a confidence score -- only where an
    unplaced guide starts, so the bar here is deliberately looser than
    trace_card's own. A holo or full-art border is often too speckled for one
    colour and depth to satisfy every side at once (the speckle inflates the
    ring's colour spread, which widens the match tolerance, which lets the
    band bleed into the artwork); a mild blur quiets that speckle, and each
    side is scored against whichever depth suits it best rather than requiring
    one depth to win on all four at once. Where the border is not just noisy
    but genuinely absent on a side -- full art bleeding across it unevenly --
    no depth fits cleanly even after blurring, and that side is left for a
    human to place, same as trace_card would leave it.
    """
    shape = rgb.shape[:2]
    straight = max(3.0, 0.22 * ppmm)
    cap = GUESS_RESID_FACTOR * straight
    radius = max(1.0, GUESS_BLUR_MM * ppmm / 2.0)
    blurred = np.asarray(Image.fromarray(rgb).filter(ImageFilter.GaussianBlur(radius)))

    best: dict[str, tuple[float, float] | None] = {s: None for s in SIDES}
    depths = ((0.15, 0.70), (0.35, 1.05), (0.70, 1.70), (1.30, 2.30), (2.10, 3.10))
    for near, far in depths:
        colour, spread = _ring(blurred, rect, ppmm, near, far)
        if colour is None or spread > 90.0:
            continue
        band = _trace_band(_colour_band(blurred, colour, max(48.0, 3.0 * spread)), ppmm)
        for side in SIDES:
            fit = band[side]["inner"]
            if fit is None or fit[2] > cap or fit[3] < GUESS_MIN_INLIER:
                continue
            at = shape[0] / 2.0 if side in ("left", "right") else shape[1] / 2.0
            pos = fit[0] * at + fit[1]
            if best[side] is None or fit[2] < best[side][0]:
                best[side] = (fit[2], pos)
    return {s: (v[1] if v else None) for s, v in best.items()}


ORIENT_WORK_WIDTH = 900      # px; text checks run on a downscaled copy
ORIENT_MIN_MARGIN = 10.0     # score gap between the two readings needed to act
# A photo comes in the way the person held the card up to the camera, so it
# starts out upright and only clear evidence should turn it over. Text-rich
# cards read a gap of ~140 either way; full arts and Japanese cards (square
# glyphs, no ascenders) read 4-12, which is noise -- a Japanese Mega Rayquaza
# ex photo was turned upside down on a gap of 12.
ORIENT_PHOTO_MARGIN = 40.0
ORIENT_MIN_LINES = 3


def _baseline_score(rgb: np.ndarray, ppmm: float) -> tuple[float, int]:
    """How upright the card's printed text looks: positive is right way up.

    A flatbed or a camera can't tell a card from the same card turned 180
    degrees -- the outline is identical -- so the answer has to come from the
    printing. Text is the reliable part: almost every letter sits on a shared
    baseline, while letter tops split between short letters (a, e, x) and
    tall ones (b, d, capitals). So in upright text the bottoms of a line's
    letters agree and the tops don't, and turned over it's the reverse.
    Scored per text line and summed, weighted by how many letters it had.
    Both text polarities are tried, since card text is dark on light in
    attack boxes and often light on dark on full arts.
    """
    h, w = rgb.shape[:2]
    scale = ORIENT_WORK_WIDTH / float(w)
    small = cv2.resize(rgb, (ORIENT_WORK_WIDTH, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    sp = ppmm * scale
    lo_h, hi_h = 0.9 * sp, 3.2 * sp   # glyph heights that read as card text, in mm
    total, used = 0.0, 0
    for polarity in (cv2.THRESH_BINARY_INV, cv2.THRESH_BINARY):
        bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, polarity, 31, 18)
        n, _, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
        glyphs = [(int(x), int(y), int(cw), int(ch)) for x, y, cw, ch, area in stats[1:n]
                  if lo_h <= ch <= hi_h and cw <= 1.6 * ch and area >= 0.15 * cw * ch]
        if len(glyphs) < 12:
            continue
        glyphs.sort(key=lambda g: g[1] + g[3] / 2)
        lines, line = [], [glyphs[0]]
        for g in glyphs[1:]:
            centre = np.median([k[1] + k[3] / 2 for k in line])
            if abs((g[1] + g[3] / 2) - centre) < 0.45 * np.median([k[3] for k in line]):
                line.append(g)
            else:
                lines.append(line)
                line = [g]
        lines.append(line)
        for line in lines:
            if len(line) < 6:
                continue
            tops = np.array([g[1] for g in line], float)
            bottoms = np.array([g[1] + g[3] for g in line], float)
            tol = max(1.0, 0.10 * float(np.median([g[3] for g in line])))
            bottoms_agree = np.mean(np.abs(bottoms - np.median(bottoms)) <= tol)
            tops_agree = np.mean(np.abs(tops - np.median(tops)) <= tol)
            total += (bottoms_agree - tops_agree) * len(line)
            used += 1
    return total, used


def _upside_down(rgb: np.ndarray, ppmm: float,
                 margin: float = ORIENT_MIN_MARGIN) -> tuple[bool, bool]:
    """(card is upside down, whether that's a confident call).

    Scores the crop as it is and turned 180 degrees and goes with whichever
    reads more upright, so neither direction gets a head start. Too little
    text, or two readings too close together, is reported unconfirmed and
    left as it is rather than guessed at.
    """
    as_is, lines = _baseline_score(rgb, ppmm)
    turned, lines_turned = _baseline_score(np.ascontiguousarray(rgb[::-1, ::-1]), ppmm)
    confident = (abs(turned - as_is) >= margin
                 and max(lines, lines_turned) >= ORIENT_MIN_LINES)
    return confident and turned > as_is, confident


SKEW_MAX_SPREAD_DEG = 2.0  # sides at least this close to agreeing counts as confirmed


def _skew_from(band: dict) -> tuple[float, bool]:
    """Card rotation in the crop, in degrees, plus whether two sides agree on it.

    Still applies a rotation from a single passing edge when that's all
    there is -- refusing to would leave a badly tilted crop for every later
    step (frame tracing, corner checks) that assumes roughly axis-aligned
    input, which on a real test case failed the card outright rather than
    just leaving it a little crooked. What changes is that this now also
    reports whether the number is real evidence (two sides independently
    landing within a couple of degrees of each other) or a single reading
    with nothing to check it against -- e.g. a loose or bubbled sleeve
    giving the outer trace a slightly wavy line on the other sides. The
    caller uses that to flag the card rather than to withhold the rotation.
    """
    angles = []
    for side in SIDES:
        fit = band[side]["outer"] if isinstance(band[side], dict) else band[side]
        if fit is None or fit[2] > 5.0 or fit[3] < 0.6:
            continue
        a = math.degrees(math.atan(fit[0]))
        angles.append(a if side in ("top", "bottom") else -a)
    if not angles:
        return 0.0, False
    angles.sort()
    best = None
    for i in range(len(angles)):
        for j in range(i + 1, len(angles)):
            if angles[j] - angles[i] <= SKEW_MAX_SPREAD_DEG:
                if best is None or (j - i) > (best[1] - best[0]):
                    best = (i, j)
    if best is not None:
        return float(np.median(angles[best[0]:best[1] + 1])), True
    return float(np.median(angles)), False


# --------------------------------------------------------------------------
# step 3 - corner and edge condition, and gross surface anomalies
# --------------------------------------------------------------------------

def _toward_white(colour: np.ndarray):
    """A unit-ish projection axis from the border colour to white, and its norm."""
    to_white = np.array([255.0, 255.0, 255.0]) - colour
    return to_white, float(np.dot(to_white, to_white)) or 1.0


def corner_defects(rgb: np.ndarray, cut: dict, ppmm: float, colour) -> list[dict]:
    """Rounding, chipping or whitening at each of the four corners.

    A small square just inside each corner should, on an undamaged card, be
    entirely card stock at the border colour.  A corner that has rounded off
    or chipped leaves platen showing through in that square; a corner that
    has worn through to the white core shifts the sampled colour toward
    white without necessarily losing area.  Both are reported so a human can
    tell rounding from whitening at a glance.
    """
    if colour is None:
        return []
    colour = np.asarray(colour, dtype=np.float32)
    to_white, to_white_norm = _toward_white(colour)
    ch, cw = rgb.shape[:2]
    ink = _card_band(rgb)
    box = max(4, int(round(CORNER_BOX_MM * ppmm)))

    out = []
    for sx, sy in CORNERS:
        cx, cy = cut[sx], cut[sy]
        x0 = int(cx) - box if sx == "right" else int(cx)
        x1 = int(cx) if sx == "right" else int(cx) + box
        y0 = int(cy) - box if sy == "bottom" else int(cy)
        y1 = int(cy) if sy == "bottom" else int(cy) + box
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(cw, x1), min(ch, y1)
        if x1 - x0 < 3 or y1 - y0 < 3:
            continue
        patch_ink = ink[y0:y1, x0:x1]
        fill = float(patch_ink.mean())
        deficit = 1.0 - fill
        whiteness = 0.0
        if fill > 0.4:
            sample = np.median(rgb[y0:y1, x0:x1][patch_ink], axis=0).astype(np.float32)
            whiteness = max(0.0, min(1.0, float(np.dot(sample - colour, to_white)) / to_white_norm))
        severity = max(deficit, whiteness)
        if deficit < 0.12 and whiteness < WHITENING_FLAG:
            continue
        out.append({
            "corner": f"{sy}-{sx}", "box": [x0, y0, x1, y1],
            "fillDeficit": round(deficit, 3), "whiteness": round(whiteness, 3),
            "severity": round(severity, 3),
        })
    return out


def edge_whitening(rgb: np.ndarray, cut: dict, ppmm: float, colour) -> list[dict]:
    """Short stretches of a cut edge that read lighter than the rest of the border.

    Sampled in short segments along each side, away from the corners (those
    are handled separately, and often skew the average) -- a segment that has
    shifted noticeably toward white can mean the surface layer has worn
    through along that stretch.
    """
    if colour is None:
        return []
    colour = np.asarray(colour, dtype=np.float32)
    to_white, to_white_norm = _toward_white(colour)
    ch, cw = rgb.shape[:2]
    ink = _card_band(rgb)
    depth = max(3, int(round(WHITENING_DEPTH_MM * ppmm)))
    seg = max(6, int(round(EDGE_SEGMENT_MM * ppmm)))
    margin = max(2, int(round(CORNER_BOX_MM * ppmm)))

    out = []
    for side in SIDES:
        vertical = side in ("left", "right")
        lo, hi = ((int(cut["top"]) + margin, int(cut["bottom"]) - margin) if vertical
                  else (int(cut["left"]) + margin, int(cut["right"]) - margin))
        if hi - lo < seg:
            continue
        x = int(cut[side])
        for t in range(lo, hi - seg, seg):
            if vertical:
                a, b = (x, x + depth) if side == "left" else (x - depth, x)
                box = [max(0, a), t, min(cw, b), t + seg]
                patch_rgb, patch_ink = rgb[t:t + seg, box[0]:box[2]], ink[t:t + seg, box[0]:box[2]]
            else:
                a, b = (x, x + depth) if side == "top" else (x - depth, x)
                box = [t, max(0, a), t + seg, min(ch, b)]
                patch_rgb, patch_ink = rgb[box[1]:box[3], t:t + seg], ink[box[1]:box[3], t:t + seg]
            if patch_rgb.size == 0 or patch_ink.mean() < 0.6:
                continue
            sample = np.median(patch_rgb[patch_ink], axis=0).astype(np.float32)
            whiteness = max(0.0, min(1.0, float(np.dot(sample - colour, to_white)) / to_white_norm))
            if whiteness < WHITENING_FLAG:
                continue
            out.append({"side": side, "box": [int(v) for v in box], "whiteness": round(whiteness, 3)})
    return out


def _inner_box_estimate(cut: dict, frame: dict | None, ppmm: float) -> dict:
    """Best-guess face boundary: the traced frame where found, else a nominal inset."""
    inset = DEFAULT_BORDER_MM * ppmm
    frame = frame or {}
    return {
        "left": frame.get("left") if frame.get("left") is not None else cut["left"] + inset,
        "right": frame.get("right") if frame.get("right") is not None else cut["right"] - inset,
        "top": frame.get("top") if frame.get("top") is not None else cut["top"] + inset,
        "bottom": frame.get("bottom") if frame.get("bottom") is not None else cut["bottom"] - inset,
    }


def surface_anomalies(rgb: np.ndarray, inner: dict, ppmm: float) -> list[dict]:
    """Patches on the card face that read lighter than their surroundings.

    Not a defect classifier -- it has no idea what the artwork is supposed to
    look like.  Rather than flag any patch that differs from its neighbours
    (which a busy or holo-foil face trips on constantly, since normal art has
    hard colour edges everywhere), this only counts deviation that moves
    toward white in every channel at once.  A hue change at an art edge
    usually raises some channels and lowers others; a scratch, crease or worn
    patch exposing lighter stock underneath raises all of them together.
    That is a narrower net -- it will miss colour-only damage -- but it does
    not fire on ordinary artwork the way a plain contrast test does.
    """
    ch, cw = rgb.shape[:2]
    margin = max(2, int(round(SURFACE_MARGIN_MM * ppmm)))
    x0, x1 = max(0, int(inner["left"]) + margin), min(cw, int(inner["right"]) - margin)
    y0, y1 = max(0, int(inner["top"]) + margin), min(ch, int(inner["bottom"]) - margin)
    if x1 - x0 < 40 or y1 - y0 < 40:
        return []

    region = rgb[y0:y1, x0:x1]
    blur_radius = max(2.0, SURFACE_BLUR_MM * ppmm / 2.0)
    blurred = np.asarray(Image.fromarray(region).filter(ImageFilter.GaussianBlur(blur_radius)))
    diff = region.astype(np.float32) - blurred.astype(np.float32)
    dev = np.clip(diff, 0, None).sum(axis=2)  # only the toward-white part of the shift

    cell = max(3, int(round(SURFACE_GRID_MM * ppmm)))
    gh, gw = dev.shape[0] // cell, dev.shape[1] // cell
    if gh < 2 or gw < 2:
        return []
    grid = dev[:gh * cell, :gw * cell].reshape(gh, cell, gw, cell).mean(axis=(1, 3))
    hot = grid > SURFACE_DEVIATION_FLAG
    visited = np.zeros_like(hot)
    cell_mm2 = (cell / ppmm) ** 2

    comps = []
    for r in range(gh):
        for c in range(gw):
            if not hot[r, c] or visited[r, c]:
                continue
            stack, cells = [(r, c)], []
            visited[r, c] = True
            while stack:
                cr, cc = stack.pop()
                cells.append((cr, cc))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < gh and 0 <= nc < gw and hot[nr, nc] and not visited[nr, nc]:
                        visited[nr, nc] = True
                        stack.append((nr, nc))
            area_mm2 = len(cells) * cell_mm2
            if area_mm2 < SURFACE_MIN_AREA_MM2:
                continue
            rows, cols = [p[0] for p in cells], [p[1] for p in cells]
            comps.append({
                "box": [x0 + min(cols) * cell, y0 + min(rows) * cell,
                        x0 + (max(cols) + 1) * cell, y0 + (max(rows) + 1) * cell],
                "areaMm2": round(area_mm2, 1),
                "severity": round(float(grid[rows, cols].mean()), 1),
            })
    comps.sort(key=lambda c: -c["areaMm2"])
    return comps[:SURFACE_MAX_REPORT]


# --------------------------------------------------------------------------
# the whole job, for one card
# --------------------------------------------------------------------------

def _turned_sides(sides: dict, quarter_turns: int) -> set[str]:
    """Where the sides marked true in `sides` end up after quarter_turns
    counter-clockwise quarter turns (Image.ROTATE_90): top goes to left."""
    ccw = {"top": "left", "left": "bottom", "bottom": "right", "right": "top"}
    out = set()
    for side, hit in sides.items():
        if hit:
            for _ in range(quarter_turns % 4):
                side = ccw[side]
            out.add(side)
    return out


def _analyse_crop(crop: Image.Image, ppmm: float, quarter_turns: int | None = None,
                   bg=None, lenient: bool = False, extra_depths: tuple = (),
                   known_rect=None, refine_known_rect: bool = True, progress=None,
                   off_sheet: dict | None = None, upright_prior: bool = False) -> dict:
    """Cut edge, frame, and condition checks for a roughly-upright card crop.

    upright_prior: the crop came from a photo, already the right way up unless
    the printing says otherwise very clearly (ORIENT_PHOTO_MARGIN).

    Shared by the scanner path (a crop taken from a sheet, background always
    near-white, lenient always off) and the photo path (a crop produced by
    perspective-correcting a phone photo, background whatever colour the
    caller sampled, lenient on to see through glare) -- both just hand over
    an image and a scale and get the same tracing back. progress, if given,
    is called with a short label at each real stage, for a caller that wants
    to show more than an elapsed-time counter. off_sheet is the scanner's
    region["touchesSheet"]: which sides of the crop, before any turning, sit
    on the edge of the scan.
    """
    def stage(label):
        if progress:
            progress(label)

    auto_orient = quarter_turns is None
    if auto_orient:
        quarter_turns = 1 if crop.size[0] > crop.size[1] else 0
    quarter_turns %= 4
    for _ in range(quarter_turns):
        crop = crop.transpose(Image.ROTATE_90)

    # Portrait is decided by shape; which end is the top has to be read off
    # the printing (see _upside_down). Only when the orientation is ours to
    # choose -- a caller passing quarter_turns, e.g. the Rotate button, wins.
    orientation_confirmed = True
    if auto_orient:
        stage("checking which way up the card is")
        # Read on a straightened copy: the check compares where letters sit on
        # their line, and a card tilted 1.4 degrees drifts ~1 mm along a line
        # of text -- enough to wash the evidence out completely. A quick tilt
        # from the card's outline is plenty for this, and a 180 degree turn
        # doesn't change the tilt, so the real straightening below is unaffected.
        probe = crop
        pre_skew, _ = _skew_from(_trace_band(_card_band(np.asarray(crop), bg), ppmm, lenient))
        if abs(pre_skew) > 0.05:
            probe = crop.rotate(pre_skew, resample=Image.BILINEAR, fillcolor=(255, 255, 255))
        flip, orientation_confirmed = _upside_down(
            np.asarray(probe), ppmm, ORIENT_PHOTO_MARGIN if upright_prior else ORIENT_MIN_MARGIN)
        if flip:
            crop = crop.transpose(Image.ROTATE_180)
            quarter_turns = (quarter_turns + 2) % 4

    stage("tracing the cut edge and printed frame")
    arr = np.asarray(crop)
    traced = trace_card(arr, ppmm, bg, lenient, extra_depths, known_rect, refine_known_rect)
    # Straightening below fills the corners it rotates in with white, which
    # every later trace reads as platen margin -- enough, on a card running
    # off the scan, to pass a clipped side as a real edge (a Pikachu 4 mm
    # past the glass read as merely undersize). So which sides ran off is
    # decided here, on the untouched crop: clipped in this trace, and on the
    # scan's own edge, which rules out a tilted corner merely poking past it.
    ran_off = {s for s in _turned_sides(off_sheet or {}, quarter_turns)
               if traced["cut"][s].get("clipped")}
    flags: list[str] = []
    if not orientation_confirmed:
        flags.append("orientation-not-confirmed")
    skew, confident = _skew_from(traced["cut"])
    total_skew = 0.0
    if abs(skew) > 0.01:
        stage("straightening and re-tracing")
        crop = crop.rotate(skew, resample=Image.BICUBIC, fillcolor=(255, 255, 255))
        arr = np.asarray(crop)
        total_skew += skew
        traced = trace_card(arr, ppmm, bg, lenient, extra_depths, known_rect, refine_known_rect)
        # A real rotation can leave a small residual once the card's own
        # geometry shifts under it -- but only worth chasing when the first
        # reading was itself confirmed by two sides. On an unconfirmed
        # reading (a loose or bubbled sleeve giving the outer trace a wavy
        # line on the other sides, say) a second measurement is just as
        # likely to be a different noisy guess as a genuine refinement, so
        # one pass is where that case stops -- still rotated, just flagged.
        if confident:
            skew2, confident2 = _skew_from(traced["cut"])
            if confident2 and abs(skew2) > 0.01:
                crop = crop.rotate(skew2, resample=Image.BICUBIC, fillcolor=(255, 255, 255))
                arr = np.asarray(crop)
                total_skew += skew2
                traced = trace_card(arr, ppmm, bg, lenient, extra_depths, known_rect, refine_known_rect)
    skew = total_skew
    if not confident:
        flags.append("skew-not-confirmed")
    ch, cw = arr.shape[:2]
    band = traced["cut"]

    def anchor(side):
        return ch / 2.0 if side in ("left", "right") else cw / 2.0

    def evaluate(fit, side):
        return None if fit is None else fit[0] * anchor(side) + fit[1]

    cut = {s: (None if s in ran_off else evaluate(band[s]["outer"], s)) for s in SIDES}
    nominal = {"x": CARD_SHORT_MM * ppmm, "y": CARD_LONG_MM * ppmm}

    # an edge that fell off the platen, or was never found, is rebuilt from
    # its opposite number using the fact that every card is 63 x 88 mm
    def rebuild(a: str, b: str, axis: str, limit: float):
        nom = nominal[axis]
        if cut[a] is None and cut[b] is None:
            return
        if cut[a] is None:
            cut[a] = cut[b] - nom
            flags.append(f"{a}-edge-reconstructed")
        elif cut[b] is None:
            cut[b] = cut[a] + nom
            flags.append(f"{b}-edge-reconstructed")
        elif nom - (cut[b] - cut[a]) > 0.12 * ppmm:
            if cut[a] < 2.0:
                cut[a] = cut[b] - nom
                flags.append(f"{a}-edge-reconstructed")
            elif cut[b] > limit - 2.0:
                cut[b] = cut[a] + nom
                flags.append(f"{b}-edge-reconstructed")
            elif "card-measures-under-size" not in flags:
                flags.append("card-measures-under-size")

    rebuild("left", "right", "x", cw)
    rebuild("top", "bottom", "y", ch)

    result = {
        "quarterTurns": quarter_turns,
        "skewDeg": round(skew, 3),
        "cropSize": [cw, ch],
        "pxPerMm": round(ppmm, 4),
        "borderSpread": round(traced["spread"], 1),
        "cut": {k: (None if v is None else round(v, 2)) for k, v in cut.items()},
        "frame": None,
        "frameConfidence": 0.0,
        "flags": flags,
        "complete": all(v is not None for v in cut.values()),
    }
    if not result["complete"]:
        flags.append("card-runs-off-the-sheet")
        result["corners"], result["edgeWhitening"], result["surfaceAnomalies"] = [], [], []
        return result

    stage("checking corners and edges")
    colour = traced.get("colour")
    result["borderColour"] = None if colour is None else [round(float(v), 1) for v in colour]
    result["corners"] = corner_defects(arr, cut, ppmm, colour)
    result["edgeWhitening"] = edge_whitening(arr, cut, ppmm, colour)
    if any(c["severity"] >= CORNER_FLAG_SEVERITY for c in result["corners"]):
        flags.append("corner-wear")
    if result["edgeWhitening"]:
        flags.append("edge-whitening")

    # Face-interior surface anomaly detection was tried and pulled: without a
    # reference image of the same card undamaged, any contrast- or whitening-
    # based heuristic flags ordinary light-coloured artwork just as readily as
    # real damage. Left unset rather than shipped noisy; see surface_anomalies().
    def finish() -> dict:
        result["surfaceAnomalies"] = []
        return result

    span_w, span_h = cut["right"] - cut["left"], cut["bottom"] - cut["top"]
    result["cardSizeMm"] = [round(span_w / ppmm, 2), round(span_h / ppmm, 2)]
    if span_w > nominal["x"] + 0.8 * ppmm or span_h > nominal["y"] + 0.8 * ppmm:
        flags.append("outer-trace-may-be-a-sleeve")
    elif traced.get("insideSleeve"):
        flags.append("measured-inside-sleeve")

    result["kind"] = traced["kind"]
    if traced["kind"] == "full-art":
        flags.append("full-art-frame")

    frame, confs = {}, []
    if traced["frame"] is not None:
        for side in SIDES:
            fit = traced["frame"][side]["inner"]
            pos = evaluate(fit, side)
            straight = max(3.0, 0.22 * ppmm)
            if pos is None or fit[2] > straight or fit[3] < 0.62:
                frame[side], _ = None, confs.append(0.0)
                continue
            width_mm = abs(pos - cut[side]) / ppmm
            if not (0.7 <= width_mm <= 6.5):
                frame[side], _ = None, confs.append(0.0)
                continue
            frame[side] = pos
            confs.append(max(0.0, min(1.0, fit[3] * (1.0 - min(fit[2] / 6.0, 1.0)))))
        # A full-art card whose foil the colour band only half-matched: the
        # sides the band couldn't place straight get the full-art reader
        # instead of going straight to the rough guess. Bordered cards never
        # get here, and a side the band did place is left alone.
        if traced["kind"] == "full-art" and any(frame[s] is None for s in SIDES):
            for side, (inset, agree) in full_art_frame(arr, cut, ppmm).items():
                if frame[side] is None and inset is not None and 0.7 <= inset / ppmm <= 6.5:
                    frame[side] = cut[side] + inset if side in ("left", "top") else cut[side] - inset
                    confs[SIDES.index(side)] = agree
        result["frameConfidence"] = round(float(np.mean(confs)), 3)
    else:
        frame = {s: None for s in SIDES}
        # No border colour the band could trace all round. A plainly bordered
        # card under uneven light lands here too, and its frame is the first
        # step in from each side's own border (flat_border_frame); trust that
        # when it holds on at least three sides. Otherwise read a full-art
        # frame from texture and colour together (see full_art_frame). Sides
        # neither can confirm stay empty and fall through to the rough guess.
        found_flat = flat_border_frame(arr, cut, ppmm)
        flat_sides = {s: v for s, v in found_flat.items()
                      if v[0] is not None and 0.7 <= v[0] / ppmm <= 6.5}
        if len(flat_sides) >= 3:
            agreements = []
            for side, (inset, agree) in flat_sides.items():
                frame[side] = cut[side] + inset if side in ("left", "top") else cut[side] - inset
                agreements.append(agree)
            result["kind"] = "bordered"
            flags.append("frame-from-flat-border")
            result["frameConfidence"] = round(float(np.mean(agreements)) * len(agreements) / 4.0, 3)
            found_fa = {}
        else:
            found_fa = full_art_frame(arr, cut, ppmm)
        agreements = []
        for side, (inset, agree) in found_fa.items():
            if inset is None:
                continue
            pos = cut[side] + inset if side in ("left", "top") else cut[side] - inset
            if 0.7 <= inset / ppmm <= 6.5:
                frame[side] = pos
                agreements.append(agree)
        if agreements:
            result["kind"] = "full-art"
            if "full-art-frame" not in flags:
                flags.append("full-art-frame")
            result["frameConfidence"] = round(float(np.mean(agreements)) * len(agreements) / 4.0, 3)

    # Sides the strict tracer couldn't confirm still get a rough starting
    # position where one is findable, so a human is nudging a guide instead of
    # hunting for it from a flat default -- see guess_frame().
    missing = [s for s in SIDES if frame[s] is None]
    if missing:
        guess = guess_frame(arr, (int(cut["left"]), int(cut["top"]),
                                   int(cut["right"]), int(cut["bottom"])), ppmm)
        frame_guess = {}
        for side in missing:
            pos = guess.get(side)
            if pos is not None and 0.7 <= abs(pos - cut[side]) / ppmm <= 6.5:
                frame_guess[side] = round(pos, 2)
        if frame_guess:
            result["frameGuess"] = frame_guess

    found = [k for k, v in frame.items() if v is not None]
    if not found:
        flags.append("no-print-frame-found")
        return finish()
    result["frame"] = {k: (None if v is None else round(v, 2)) for k, v in frame.items()}
    if len(found) < 4:
        flags.append("frame-only-partly-found")
    return finish()


def analyse_card(sheet: Sheet, region: dict, quarter_turns: int | None = None,
                  progress=None) -> dict:
    crop = sheet.image.crop(tuple(region["cropBox"]))
    result = _analyse_crop(crop, sheet.px_per_mm, quarter_turns, progress=progress,
                           off_sheet=region.get("touchesSheet"))
    result.update({
        "index": region["index"], "box": region["box"],
        "cropBox": region["cropBox"], "dpi": sheet.dpi,
    })
    return result


# --------------------------------------------------------------------------
# ratios
# --------------------------------------------------------------------------

def measure(cut: dict, frame: dict, px_per_mm: float) -> dict | None:
    """Ratios for whichever axes have all four lines. One axis is still useful."""
    def width(a: str):
        if cut.get(a) is None or frame.get(a) is None:
            return None
        return abs(frame[a] - cut[a]) / px_per_mm

    mm = {"l": width("left"), "r": width("right"),
          "t": width("top"), "b": width("bottom")}

    def split(a, b):
        if a is None or b is None or a + b <= 0:
            return None
        return [round(100 * a / (a + b), 1), round(100 * b / (a + b), 1)]

    lr, tb = split(mm["l"], mm["r"]), split(mm["t"], mm["b"])
    if lr is None and tb is None:
        return None
    worst = max((lr or []) + (tb or []))
    return {
        "bordersMm": {k: (None if v is None else round(v, 3)) for k, v in mm.items()},
        "lr": lr, "tb": tb,
        "partial": lr is None or tb is None,
        "worst": round(worst, 1),
        "ceiling": ceiling_for(worst),
    }


def ceiling_for(worst: float) -> dict:
    """Highest grade this centering still allows on the front of the card."""
    if worst <= 55:
        return {"grade": 10, "label": "Gem Mint eligible on centering"}
    if worst <= 60:
        return {"grade": 9, "label": "Mint ceiling"}
    if worst <= 65:
        return {"grade": 8, "label": "NM-MT ceiling"}
    if worst <= 70:
        return {"grade": 7, "label": "NM ceiling"}
    return {"grade": 0, "label": "Centering caps this below 7"}


# --------------------------------------------------------------------------

def _dpi_from_cards(cards: list, dpi: float) -> float | None:
    """The dpi that makes the cards found measure 63 x 88 mm, from cards whose
    outline was traced and is card-shaped; None if there are none."""
    est = []
    for card in cards:
        size = card.get("cardSizeMm")
        if not size or not all(size):
            continue
        w, h = sorted(size)
        if 0.68 <= w / h <= 0.75:
            est.append(dpi * (w + h) / sum(CARD_MM))
    return float(np.median(est)) if est else None


def analyse_sheet(path: str, progress=None) -> dict:
    if progress:
        progress("reading the scan and finding cards on it")
    sheet = get_sheet(path)
    data = _analyse_sheet_at(sheet, progress)
    if not sheet.dpi_known:
        # No scanner resolution: measure again at the scale the cards' own
        # size gives. Ratios don't move; millimetres and the margin to the
        # 10 line do. With no card traced the stand-in stays, and the page
        # takes the scale from the outer guides once they're placed.
        dpi = _dpi_from_cards(data["cards"], sheet.dpi)
        if dpi and abs(dpi - sheet.dpi) / sheet.dpi > 0.02:
            sheet.dpi = round(dpi, 1)
            _SCALE_FROM_CARDS[_file_tag(sheet.path)] = sheet.dpi
            if progress:
                progress("no scanner resolution in the file: measuring again at the card's own size")
            data = _analyse_sheet_at(sheet, progress)
        for card in data["cards"]:
            card["flags"].append("scale-from-card-size")
    return data


def _analyse_sheet_at(sheet: Sheet, progress=None) -> dict:
    regions = segment(sheet)
    cards = []
    for region in regions:
        stage = (lambda label, i=region["index"]:
                 progress(f"card {i + 1} of {len(regions)}: {label}")) if progress else None
        card = analyse_card(sheet, region, progress=stage)
        if card.get("frame"):
            card["measurement"] = measure(card["cut"], card["frame"], sheet.px_per_mm)
        cards.append(card)
    return {"sheet": sheet.info(), "cards": cards}


if __name__ == "__main__":
    import sys

    data = analyse_sheet(sys.argv[1])
    for card in data["cards"]:
        m = card.get("measurement")
        print(f"card {card['index']}  size {card.get('cardSizeMm')} mm  "
              f"skew {card['skewDeg']:+.3f}  conf {card['frameConfidence']}  "
              f"spread {card['borderSpread']}")
        if m:
            print(f"   mm  {m['bordersMm']}")
            print(f"   L/R {m['lr']}   T/B {m['tb']}   worst {m['worst']} "
                  f"-> PSA {m['ceiling']['grade'] or '<7'}")
        print(f"   flags {card['flags']}")

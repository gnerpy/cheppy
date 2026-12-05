"""Card localization for phone photos.

A flatbed scan hands detect.py a known geometry for free: axis-aligned,
fixed DPI, blank background. A phone photo has none of that -- the card can
sit at any angle, against any background, at any distance. This module's
job is to find the card in that photo and perspective-correct it into
something that looks like a scan crop: upright, rectangular, at a known
pixels-per-mm, background still visible around it. Once that's done,
detect.py's existing tracing takes over unchanged.

Lens (barrel/fisheye) distortion is not handled here yet -- this module
only undoes camera angle (a homography), not lens curvature. A card shot
through a strongly distorting wide lens will still show curved edges after
this step; that shows up downstream as a poor line fit and low confidence,
rather than a silent wrong answer.
"""

from __future__ import annotations

import itertools
import os

import cv2
import numpy as np
from PIL import Image

import detect

CARD_SHORT_MM = detect.CARD_SHORT_MM
CARD_LONG_MM = detect.CARD_LONG_MM
OUTPUT_PPMM = 16.0          # target resolution of the corrected crop
MARGIN_MM = 12.0            # background kept around the card, for detect.py's own tracing
MIN_AREA_FRAC = 0.05        # reject contours obviously too small to be the card
BORDER_TOUCH_PX = 3         # a contour this close to the frame edge is treated as spurious

# A rigid toploader holds the card much further from its outer edge than any
# sleeve does -- detect.trace_card's own depth candidates only reach 3.1mm,
# tuned for a bare card's border. These try much deeper, in case the outer
# trace found the toploader rather than the card.
TOPLOADER_DEPTHS_MM = ((3.0, 4.5), (4.5, 6.5), (6.5, 9.0), (9.0, 12.0),
                       (12.0, 15.0), (15.0, 18.5))


def _sample_background(bgr: np.ndarray, patch: int = 40) -> np.ndarray:
    """Median colour of the photo's four corners, assumed to be background."""
    h, w = bgr.shape[:2]
    patch = min(patch, h // 4, w // 4)
    corners = [bgr[:patch, :patch], bgr[:patch, -patch:],
               bgr[-patch:, :patch], bgr[-patch:, -patch:]]
    return np.median(np.concatenate([c.reshape(-1, 3) for c in corners]), axis=0)


def _order_quad(pts: np.ndarray) -> np.ndarray:
    """Sort 4 points into (top-left, top-right, bottom-right, bottom-left)."""
    centre = pts.mean(axis=0)
    angles = np.arctan2(pts[:, 1] - centre[1], pts[:, 0] - centre[0])
    ordered = pts[np.argsort(angles)]
    # rotate so the point closest to the top-left corner comes first
    start = int(np.argmin(ordered[:, 0] + ordered[:, 1]))
    return np.roll(ordered, -start, axis=0)


def find_card_quad(bgr: np.ndarray, detect_long_side: int = 900) -> dict:
    """Locate the card (or its sleeve/toploader) as a quadrilateral in a photo.

    Returns a dict with "quad" (4x2 float array, full-resolution pixel
    coordinates, ordered tl/tr/br/bl) and diagnostics, or "quad": None with a
    "reason" if nothing plausible was found.
    """
    h, w = bgr.shape[:2]
    scale = detect_long_side / max(h, w)
    small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))))
    sh, sw = small.shape[:2]

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    # A bilateral filter smooths flat/textured surfaces (a leather mat, a
    # patterned tablecloth) while leaving strong, real edges sharp -- a plain
    # blur either leaves texture noise intact or blurs the card edge too.
    smooth = cv2.bilateralFilter(gray, 9, 60, 60)
    edges = cv2.Canny(smooth, 30, 90)

    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_area = sh * sw
    candidates = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < img_area * MIN_AREA_FRAC:
            continue
        x, y, cw_, ch_ = cv2.boundingRect(cnt)
        if (x <= BORDER_TOUCH_PX or y <= BORDER_TOUCH_PX
                or x + cw_ >= sw - BORDER_TOUCH_PX or y + ch_ >= sh - BORDER_TOUCH_PX):
            continue  # a real photographed card has visible margin; this is probably noise
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        candidates.append((area, approx.reshape(4, 2).astype(np.float64)))

    if not candidates:
        # No background-vs-card boundary to trace at all -- but if the whole
        # photo's own aspect ratio is already close to a real card's, this is
        # probably an image that arrived pre-cropped (a marketplace listing,
        # a screenshot, an export from another tool), not a failed detection.
        # Treat its own bounds as the card rather than giving up.
        # Tight enough to shut out a plain 4:3 phone photo (1.333 against a
        # card's 1.397, 4.6% off): with 6% here, any 4:3 photo whose card
        # wasn't found got the whole frame -- table and all -- measured as
        # one oversized card.
        aspect = max(h, w) / min(h, w)
        target = CARD_LONG_MM / CARD_SHORT_MM
        aspect_err = abs(aspect - target) / target
        if aspect_err < 0.035:
            quad = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float64)
            return {"quad": quad, "areaFrac": 1.0, "keystone": 0.0,
                     "aspectErr": round(float(aspect_err), 3), "wholeImage": True}
        return {"quad": None, "reason": "no card-shaped outline found in the photo"}

    candidates.sort(key=lambda c: -c[0])
    area, pts = candidates[0]
    quad = _order_quad(pts) / scale  # back to full-resolution coordinates

    tl, tr, br, bl = quad
    top, bottom = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
    left, right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
    keystone = max(abs(top - bottom) / max(top, bottom), abs(left - right) / max(left, right))
    aspect = ((left + right) / 2) / ((top + bottom) / 2)
    target = CARD_LONG_MM / CARD_SHORT_MM
    aspect_err = min(abs(aspect - target), abs(aspect - 1 / target)) / target

    return {
        "quad": quad, "areaFrac": round(area / img_area, 3),
        "keystone": round(float(keystone), 3), "aspectErr": round(float(aspect_err), 3),
    }


# --- Card localization for handheld phone photos -----------------------------
#
# find_card_quad above wants one clean, closed, four-cornered contour, which a
# real phone photo rarely gives it: glare breaks the outline, a hand or a
# patterned mat adds edges of its own, and a silver border against a grey
# background barely registers. locate_card instead asks several different
# questions of the photo -- where are the strong edges, what does GrabCut call
# foreground, what doesn't look like the background -- turns each answer into
# a candidate quadrilateral, and keeps whichever one real edges in the photo
# back up best along all four sides. That candidate is only approximate (it
# was found on a small copy); refine_quad then re-measures each side on the
# full-resolution photo to sub-pixel precision and intersects the four lines
# for the corners, so the homography that follows is built from the actual
# cut edge, not a contour simplification.

LOCATE_LONG_SIDE = 800       # candidates are generated on a copy this size
LOCATE_SEEDS = (0, 1, 2, 3)  # candidate passes pooled, each with its own fixed random seed
CORNER_SKIP_FRAC = 0.10      # rounded corners: ignore this much of each end of a side
# (inward, outward) search reach for each refinement pass. The first reaches
# further out than in: a candidate that settled on the printed frame is a
# border's width inside the cut edge, never outside it.
REFINE_SEARCH_MM = ((1.5, 4.5), (0.5, 0.5))
REFINE_PROFILES = 90         # perpendicular profiles sampled per side
SHADOW_WALK_MAX_MM = 1.5     # past this, a dark strip at the edge is the card's border, not its shadow


def _colour_gradient(bgr: np.ndarray, blur: float = 1.0) -> np.ndarray:
    """Gradient magnitude over all three Lab channels, so a silver border
    against grey cloth (low luma contrast, some colour contrast) or a yellow
    border against skin both register, not just light-against-dark."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    if blur > 0:
        lab = cv2.GaussianBlur(lab, (0, 0), blur)
    gx = cv2.Sobel(lab, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lab, cv2.CV_32F, 0, 1, ksize=3)
    return np.sqrt((gx ** 2 + gy ** 2).sum(axis=2))


def _quad_from_points(pts: np.ndarray) -> np.ndarray | None:
    """Four corners for a blob outline, tolerant of a card's rounded corners."""
    hull = cv2.convexHull(pts.reshape(-1, 1, 2).astype(np.float32))
    peri = cv2.arcLength(hull, True)
    for eps in (0.01, 0.02, 0.03, 0.045, 0.06):
        approx = cv2.approxPolyDP(hull, eps * peri, True)
        if len(approx) == 4:
            return _order_quad(approx.reshape(4, 2).astype(np.float64))
        if len(approx) < 4:
            break
    box = cv2.boxPoints(cv2.minAreaRect(hull))
    return _order_quad(box.astype(np.float64))


def _quad_shape(quad: np.ndarray) -> tuple[float, float]:
    """(aspect error vs a 63x88 card, mean side length) for a quad."""
    tl, tr, br, bl = quad
    top, bottom = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
    left, right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
    a, b = (top + bottom) / 2, (left + right) / 2
    aspect = max(a, b) / max(1e-6, min(a, b))
    target = CARD_LONG_MM / CARD_SHORT_MM
    return abs(aspect - target) / target, (a + b) / 2


def _candidate_quads(small: np.ndarray) -> list[tuple[str, np.ndarray]]:
    sh, sw = small.shape[:2]
    area = sh * sw
    out: list[tuple[str, np.ndarray]] = []

    def add(name, cnt_pts):
        if cnt_pts is None or len(cnt_pts) < 8:
            return
        a = cv2.contourArea(cv2.convexHull(cnt_pts.reshape(-1, 1, 2).astype(np.float32)))
        if not (0.06 * area <= a <= 0.985 * area):
            return
        q = _quad_from_points(cnt_pts)
        if q is not None:
            out.append((name, q))

    # 1. edge contours, at a few sensitivities, closed up a little so glare
    #    breaking the outline for a few pixels doesn't lose the whole card
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    smooth = cv2.bilateralFilter(gray, 9, 60, 60)
    grad = _colour_gradient(small, 1.2)
    g8 = np.clip(grad * (255.0 / max(1e-6, np.percentile(grad, 99.5))), 0, 255).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    for src, lo, hi in ((smooth, 30, 90), (smooth, 15, 50), (g8, 40, 120), (g8, 80, 200)):
        edges = cv2.Canny(src, lo, hi)
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:8]
        for c in contours:
            add("edges", c.reshape(-1, 2))

    # 2. not-the-background: cluster the colours around the photo's edge (a
    #    hand and a sleeve can both be there, so more than one colour), and
    #    call anything far from all of them card
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (0, 0), 2), cv2.COLOR_BGR2LAB).astype(np.float32)
    ring = max(4, int(0.03 * min(sh, sw)))
    border = np.concatenate([lab[:ring].reshape(-1, 3), lab[-ring:].reshape(-1, 3),
                             lab[:, :ring].reshape(-1, 3), lab[:, -ring:].reshape(-1, 3)])
    k = 3
    _, _, centres = cv2.kmeans(border, k, None,
                               (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
                               3, cv2.KMEANS_PP_CENTERS)
    dist = np.min(np.stack([np.linalg.norm(lab - c, axis=2) for c in centres]), axis=0)
    d8 = np.clip(dist * (255.0 / max(1e-6, dist.max())), 0, 255).astype(np.uint8)
    _, fg = cv2.threshold(d8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel, iterations=2)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, kernel, iterations=3)
    contours, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
        add("colour", c.reshape(-1, 2))

    # 3. GrabCut, seeded only with "the card is somewhere inside the frame"
    try:
        mask = np.zeros((sh, sw), np.uint8)
        inset = max(3, int(0.02 * min(sh, sw)))
        rect = (inset, inset, sw - 2 * inset, sh - 2 * inset)
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(small, mask, rect, bgd, fgd, 4, cv2.GC_INIT_WITH_RECT)
        gc = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        gc = cv2.morphologyEx(gc, cv2.MORPH_OPEN, kernel, iterations=2)
        contours, _ = cv2.findContours(gc, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:2]:
            add("grabcut", c.reshape(-1, 2))
    except cv2.error:
        pass
    return out


# --- 4. straight lines -------------------------------------------------------
#
# The three finders above all work on blobs, and a busy background beats every
# one of them: on a printed playmat the edge contours weld the card's outline
# onto the drawing beside it, the colours around the photo's rim are the same
# pastels as the card's art, and GrabCut carves out a patch of the mat (the
# Mega Dragonite on a Sylveon mat, 2 Dec 2026). What the card still has there is
# four long straight sides, which a drawn background rarely does. So find
# straight line segments, merge the pieces of each line, and pair two roughly
# horizontal and two roughly vertical lines spaced like a 63x88 card.

LINE_FAMILY_TOL_DEG = 28.0   # how far from upright a side may lean (as _plausible allows)
LINE_MIN_FRAC = 0.12         # a side must be covered for this much of the photo's short side
LINES_PER_FAMILY = 14        # longest lines kept per direction before pairing
LINE_QUADS_KEPT = 10         # a card in a holder can sit behind several holder-edge boxes
LINE_PAIR_MAX_DEG = 8.0      # opposite sides further from parallel than this aren't one card
LINE_OVERRUN_MAX = 0.35      # a side's line running further past its corners than this (share of the side) rules the box out
LINE_OVERRUN_COST = 0.2      # score lost per unit of overrun below that, when choosing which boxes to keep
LOCATE_REJUDGE = 12          # most candidates refined at full size when none of the top 8 is card-shaped


def _straight_lines(small: np.ndarray) -> tuple[list[dict], list[dict]]:
    """(roughly horizontal, roughly vertical) lines, longest first. Each is
    {"p", "d", "len"}: a point, a unit direction and how much of it is
    actually covered by segments (overlapping pieces counted once)."""
    sh, sw = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    try:
        segs = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(gray)[0]
    except cv2.error:
        return [], []
    if segs is None:
        return [], []
    segs = segs.reshape(-1, 4).astype(np.float64)
    lens = np.hypot(segs[:, 2] - segs[:, 0], segs[:, 3] - segs[:, 1])
    keep = lens >= 8
    segs, lens = segs[keep], lens[keep]
    cos_same = np.cos(np.radians(2.5))
    fams: tuple[list, list] = ([], [])
    for i in np.argsort(-lens):
        x0, y0, x1, y1 = segs[i]
        d = np.array([x1 - x0, y1 - y0]) / lens[i]
        ang = np.degrees(np.arctan2(d[1], d[0])) % 180
        if min(ang, 180 - ang) <= LINE_FAMILY_TOL_DEG:
            fam = fams[0]
        elif abs(ang - 90) <= LINE_FAMILY_TOL_DEG:
            fam = fams[1]
        else:
            continue
        p0, p1 = np.array([x0, y0]), np.array([x1, y1])
        for ln in fam:
            if abs(d @ ln["d"]) < cos_same:
                continue
            n = np.array([-ln["d"][1], ln["d"][0]])
            if max(abs((p0 - ln["p"]) @ n), abs((p1 - ln["p"]) @ n)) < 2.0:
                ln["pts"] += [p0, p1]
                ln["iv"].append(sorted(((p0 - ln["p"]) @ ln["d"], (p1 - ln["p"]) @ ln["d"])))
                break
        else:
            fam.append({"p": p0, "d": d, "pts": [p0, p1], "iv": [[0.0, float((p1 - p0) @ d)]]})
    min_len = LINE_MIN_FRAC * min(sh, sw)
    out = []
    for fam in fams:
        lines = []
        for ln in fam:
            iv = sorted(ln["iv"])
            covered, (a, b) = 0.0, iv[0]
            for c, e in iv[1:]:
                if c > b:
                    covered += b - a
                    a, b = c, e
                else:
                    b = max(b, e)
            covered += b - a
            if covered < min_len:
                continue
            vx, vy, x, y = cv2.fitLine(np.array(ln["pts"], np.float32), cv2.DIST_L2, 0, 0.01, 0.01).ravel()
            p, d = np.array([x, y], float), np.array([vx, vy], float)
            along = [float((pt - p) @ d) for pt in ln["pts"]]
            lines.append({"p": p, "d": d, "len": covered, "lo": min(along), "hi": max(along)})
        lines.sort(key=lambda ln: -ln["len"])
        out.append(lines[:LINES_PER_FAMILY])
    return out[0], out[1]


def _line_cross(a: dict, b: dict):
    m = np.array([a["d"], -b["d"]]).T
    if abs(np.linalg.det(m)) < 1e-6:
        return None
    t = np.linalg.solve(m, b["p"] - a["p"])
    return a["p"] + t[0] * a["d"]


def _overrun(sides) -> float:
    """How far a box's lines run on past the corners of the sides they were
    used for: the worst side's overrun, as a share of that side's length.

    A card's cut edge stops at the card's corners. A box whose corners sit
    partway along a longer line is cutting across something bigger: a printed
    banner or text-box rule, the pocket edge of a holder. Those boxes can be
    card-shaped sideways, and backed by strong edges all round, so they
    outscored the real card (the Mega Rayquaza in a Card Saver on granite,
    4 Dec 2026: the card's left edge, the holder's pocket edge, the banner
    and the attack box made a landscape box; its lines ran 44-106% past
    its corners, the card's own ran 0%). A real edge can run on a little --
    a playmat line or shadow lined up with it (the Mega Dragonite's left
    edge ran 20% past) -- so a modest overrun only costs score, and only a
    large one rules the box out. Gaps in a line are fine here; glare breaks
    real edges, so only running *past* a corner counts.
    """
    worst = 0.0
    for ln, c0, c1 in sides:
        t0, t1 = sorted((float((c0 - ln["p"]) @ ln["d"]), float((c1 - ln["p"]) @ ln["d"])))
        past = max(0.0, t0 - ln["lo"]) + max(0.0, ln["hi"] - t1)
        worst = max(worst, past / max(1e-6, t1 - t0))
    return worst


def _line_quads(small: np.ndarray, grad: np.ndarray, gnorm: float) -> list[tuple[str, np.ndarray]]:
    """Card-shaped boxes built from pairs of straight lines, best backed first."""
    sh, sw = small.shape[:2]
    hs, vs = _straight_lines(small)
    if len(hs) < 2 or len(vs) < 2:
        return []
    centre = np.array([sw / 2, sh / 2])

    def offset(ln):  # signed distance of the line from the photo's centre
        n = np.array([-ln["d"][1], ln["d"][0]])
        if n[0] + n[1] < 0:
            n = -n
        return float((ln["p"] - centre) @ n)

    ho, vo = [offset(ln) for ln in hs], [offset(ln) for ln in vs]

    def parallel(a, b):  # opposite sides of a card stay close to parallel in a photo
        return abs(a["d"][0] * b["d"][1] - a["d"][1] * b["d"][0]) <= np.sin(np.radians(LINE_PAIR_MAX_DEG))

    target = CARD_LONG_MM / CARD_SHORT_MM
    lo, hi = target * 0.75, target * 1.3   # loose; _plausible judges the real shape
    scored = []
    for i in range(len(hs)):
        for j in range(i + 1, len(hs)):
            gap_h = abs(ho[i] - ho[j])
            if gap_h < 8 or not parallel(hs[i], hs[j]):
                continue
            for k in range(len(vs)):
                for m in range(k + 1, len(vs)):
                    gap_v = abs(vo[k] - vo[m])
                    if gap_v < 8 or not parallel(vs[k], vs[m]) \
                            or not lo <= max(gap_h, gap_v) / min(gap_h, gap_v) <= hi:
                        continue
                    pts = [_line_cross(a, b) for a, b in
                           ((hs[i], vs[k]), (hs[i], vs[m]), (hs[j], vs[m]), (hs[j], vs[k]))]
                    if any(p is None for p in pts):
                        continue
                    past = _overrun(((hs[i], pts[0], pts[1]), (vs[m], pts[1], pts[2]),
                                     (hs[j], pts[2], pts[3]), (vs[k], pts[3], pts[0])))
                    if past > LINE_OVERRUN_MAX:
                        continue
                    q = _order_quad(np.array(pts))
                    if (q[:, 0] < -2).any() or (q[:, 1] < -2).any() \
                            or (q[:, 0] > sw + 1).any() or (q[:, 1] > sh + 1).any():
                        continue
                    if cv2.contourArea(q.astype(np.float32)) < 0.06 * sh * sw:
                        continue
                    if not _plausible(q, aspect_tol=0.22, angle_tol=LINE_FAMILY_TOL_DEG):
                        continue
                    scored.append((_score_quad(q, grad, gnorm, (sh, sw)) - LINE_OVERRUN_COST * past, q))
    scored.sort(key=lambda c: -c[0])
    best: list[np.ndarray] = []
    for _, q in scored:
        if all(np.abs(q - b).max() > 4 for b in best):
            best.append(q)
            if len(best) >= LINE_QUADS_KEPT:
                break
    return [("lines", q) for q in best]


def _side_support(grad: np.ndarray, p0, p1, n: int = 48, reach: int = 3) -> np.ndarray:
    """Strongest gradient within `reach` px of the line, at n points along it."""
    h, w = grad.shape
    d = p1 - p0
    length = np.linalg.norm(d)
    if length < 1:
        return np.zeros(n)
    t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, n)
    normal = np.array([-d[1], d[0]]) / length
    best = np.zeros(n)
    for off in range(-reach, reach + 1):
        pts = p0[None] + t[:, None] * d[None] + off * normal[None]
        xs = np.clip(np.round(pts[:, 0]).astype(int), 0, w - 1)
        ys = np.clip(np.round(pts[:, 1]).astype(int), 0, h - 1)
        best = np.maximum(best, grad[ys, xs])
    return best


def _plausible(quad: np.ndarray, aspect_tol: float = 0.16, angle_tol: float = 20.0) -> bool:
    """Could this be a card seen at a moderate angle? Convex, corners near
    square, proportions near 63x88 -- a lopsided quad built from bits of
    artwork can have a card's area and aspect but never all four of these."""
    if not cv2.isContourConvex(quad.astype(np.float32).reshape(-1, 1, 2)):
        return False
    for i in range(4):
        a, b, c = quad[i - 1], quad[i], quad[(i + 1) % 4]
        u, v = a - b, c - b
        cosang = np.dot(u, v) / max(1e-9, np.linalg.norm(u) * np.linalg.norm(v))
        if abs(np.degrees(np.arccos(np.clip(cosang, -1, 1))) - 90) > angle_tol:
            return False
    return _quad_shape(quad)[0] <= aspect_tol


def _score_quad(quad: np.ndarray, grad: np.ndarray, gnorm: float, shape) -> float:
    aspect_err, _ = _quad_shape(quad)
    if not _plausible(quad):
        return -1.0
    sides = [(quad[0], quad[1]), (quad[1], quad[2]), (quad[2], quad[3]), (quad[3], quad[0])]
    per_side = []
    for p0, p1 in sides:
        s = _side_support(grad, p0, p1)
        per_side.append(float(np.mean(np.minimum(1.0, s / gnorm))))
    support = 0.6 * float(np.mean(per_side)) + 0.4 * min(per_side)
    # a quad lying along the photo's own edge is usually the photo, not the card
    h, w = shape
    touch = np.sum((quad[:, 0] < 2) | (quad[:, 1] < 2) | (quad[:, 0] > w - 3) | (quad[:, 1] > h - 3))
    area = cv2.contourArea(quad.astype(np.float32)) / (h * w)
    return support - 1.5 * aspect_err - 0.15 * touch + 0.08 * area


def _sample_profiles(img: np.ndarray, centres: np.ndarray, normal: np.ndarray,
                     tangent: np.ndarray, inward: int, outward: int,
                     across: int = 2) -> np.ndarray:
    """Profiles along `normal` (pointing out of the card) through each centre,
    from `inward` px inside to `outward` px outside, averaged over a short
    stretch along the edge (`across` px either way) to calm sensor noise."""
    offs = np.arange(-inward, outward + 1, dtype=np.float32)
    along = np.arange(-across, across + 1, dtype=np.float32)
    # (n_centres, n_along, n_offs)
    xs = (centres[:, 0, None, None] + along[None, :, None] * tangent[0]
          + offs[None, None, :] * normal[0]).astype(np.float32)
    ys = (centres[:, 1, None, None] + along[None, :, None] * tangent[1]
          + offs[None, None, :] * normal[1]).astype(np.float32)
    n, a, o = xs.shape
    sampled = cv2.remap(img, xs.reshape(n * a, o), ys.reshape(n * a, o), cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE)
    return sampled.reshape(n, a, o, -1).mean(axis=1)


def _fit_line(points: np.ndarray, tol: float):
    """Robust line through points: (point, direction), or None."""
    if len(points) < 8:
        return None
    pts = points.astype(np.float32)
    keep = np.ones(len(pts), bool)
    line = None
    for _ in range(3):
        vx, vy, x0, y0 = cv2.fitLine(pts[keep], cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        line = (np.array([x0, y0]), np.array([vx, vy]))
        nrm = np.array([-vy, vx])
        resid = np.abs((pts - line[0]) @ nrm)
        new_keep = resid < max(tol, 2.5 * np.median(resid[keep]))
        if new_keep.sum() < 8 or (new_keep == keep).all():
            break
        keep = new_keep
    return line, float(keep.mean()), float(np.median(np.abs((pts[keep] - line[0]) @ np.array([-line[1][1], line[1][0]]))))


def _box_step(prof: np.ndarray, w: int) -> np.ndarray:
    """Colour difference between the w samples before and after each gap.

    A one-sample difference fires on every thread of a ribbed cloth or
    fleece, and those threads are straight and parallel -- exactly what the
    line vote below looks for. A real edge separates two different colours
    over a stretch; texture averages out over the same stretch. Index k is
    the gap between samples k and k+1, as np.diff would number it.
    """
    n, m, c = prof.shape
    cs = np.concatenate([np.zeros((n, 1, c), prof.dtype), np.cumsum(prof, axis=1)], axis=1)
    out = np.zeros((n, m - 1), np.float32)
    k = np.arange(m - 1)
    valid = (k - w + 1 >= 0) & (k + 1 + w <= m)
    kv = k[valid]
    before = (cs[:, kv + 1] - cs[:, kv + 1 - w]) / w
    after = (cs[:, kv + 1 + w] - cs[:, kv + 1]) / w
    out[:, valid] = np.linalg.norm(after - before, axis=2)
    return out


def _profile_peaks(g: np.ndarray, origin: int, abs_min: float = 3.0, rel_min: float = 0.15):
    """Every local maximum of each gradient profile, to sub-pixel, as
    (profile index, offset from the starting line, strength)."""
    out = []
    n, m = g.shape
    for j in range(n):
        row = g[j]
        floor = max(abs_min, rel_min * row.max())
        for k in range(1, m - 1):
            b = row[k]
            if b < floor or b < row[k - 1] or b <= row[k + 1]:
                continue
            a, c = row[k - 1], row[k + 1]
            den = a - 2 * b + c
            sub = 0.5 * (a - c) / den if abs(den) > 1e-6 else 0.0
            out.append((j, (k + 0.5 + sub) - origin, b))
    return out


def _outermost_line(g: np.ndarray, t: np.ndarray, origin: int, tol: float,
                    prof: np.ndarray | None = None, max_tilt: float | None = None,
                    blur: float = 0.0, trials: int = 800, seed: int = 0,
                    strip_px: float | None = None, prefer_strong: float | None = None,
                    shadow_max_px: float | None = None):
    """The outermost straight edge that many profiles agree on.

    A card's side shows two strong, straight steps close together: the cut
    edge, and the printed frame a border's width inside it -- and which one
    is stronger varies along the side (a silver border in shadow can be
    almost as dark as the cloth under it). Choosing per profile flips between
    them. Instead every peak on every profile votes, RANSAC finds the
    straight lines with real support, and of those with at least ~half the
    best one's support, the furthest out is the cut edge: nothing that
    belongs to the card lies outside it, and background texture (cloth,
    skin) doesn't line up across dozens of profiles.

    prefer_strong (None: off, so the cut edge keeps the rule above) is for
    the printed frame: the outermost eligible line is kept only if its
    strength is at least that fraction of the strongest one's, otherwise the
    first one inward that is -- a faint rim running the whole side just
    inside the cut edge must not out-vote a much stronger frame further in.
    """
    peaks = _profile_peaks(g, origin)
    if len(peaks) < 8:
        return []
    P = np.array(peaks)
    j, off = P[:, 0].astype(int), P[:, 1]
    x = t[j]
    rng = np.random.default_rng(seed)
    a_idx = rng.integers(0, len(P), trials)
    b_idx = rng.integers(0, len(P), trials)
    ok = np.abs(x[a_idx] - x[b_idx]) > 0.2
    a_idx, b_idx = a_idx[ok], b_idx[ok]
    if len(a_idx) == 0:
        return []
    slope = (off[b_idx] - off[a_idx]) / (x[b_idx] - x[a_idx])
    icpt = off[a_idx] - slope * x[a_idx]
    # keep near-parallel to the starting line: the candidate already has the
    # card's angle to within a degree or so, while a ribbed cloth's own lines
    # can run at any angle
    keep = np.abs(slope) < (max_tilt if max_tilt is not None else 0.3 * g.shape[1])
    slope, icpt = slope[keep], icpt[keep]
    if len(slope) == 0:
        return []
    resid = np.abs(off[None, :] - (icpt[:, None] + slope[:, None] * x[None, :]))
    inl = resid < tol
    # support = distinct profiles that agree, not raw peak count
    support = np.array([len(np.unique(j[row])) for row in inl])
    best = support.max()
    if best < 8:
        return []
    eligible = np.where(support >= max(8, 0.45 * best))[0]
    # ...and real contrast: cloth ribs line up too, but each is a faint step
    # next to the card's own edge, even one in shadow
    strength = np.array([np.median(P[inl[c], 2]) for c in eligible])
    eligible = eligible[strength >= 0.4 * strength.max()]
    mean_off = icpt[eligible] + slope[eligible] * 0.5
    order = eligible[np.argsort(-mean_off)]  # outermost first
    pick = order[0]
    if prefer_strong is not None:
        # The frame isn't always the outermost eligible line: a thin light rim
        # just inside the cut edge runs the whole side too, and out-votes a
        # much stronger frame further in. Keep the outermost only if it is
        # nearly as strong as the strongest; else the first one inward that
        # is. (strength[] is indexed by the pre-filter eligible, so recompute.)
        s_order = np.array([np.median(P[inl[c], 2]) for c in order])
        strong = s_order >= prefer_strong * s_order.max()
        if strong.any():
            pick = order[int(np.argmax(strong))]
    if prof is not None:
        # A ribbed cloth or a fleece has long straight parallel features of
        # its own, outside the card. Whatever lies just inside the cut edge is
        # card; whatever lies just inside a cloth rib is still cloth. So walk
        # inward from the outermost line and take the first one whose inside
        # doesn't look like the background outside it.
        n, m, _ = prof.shape
        w = max(2, min(6, m // 8))
        bg = np.median(prof[:, -w:].mean(axis=1), axis=0)
        interior = np.median(prof[:, :w].mean(axis=1), axis=0)
        ref = float(np.linalg.norm(interior - bg))
        # Both sides of the line are averaged over a stretch, not a sliver: a
        # knurled or ridged mat alternates light and dark rows a few px apart,
        # so a 6 px strip inside one rib and a 6 px strip at the far end of
        # the profile can differ by as much as a card border does from the
        # mat. Averaged over ~1 mm the mat comes out as its own mean colour on
        # both sides, while a real cut edge still has border on one side and
        # mat on the other.
        strip = max(w, int(strip_px or 0))
        gap = max(1, int(round(blur)))
        shadows = []  # (line, strip inside it) passed over as a shadow's rim, outermost first

        def at(c, jj):
            return np.round(icpt[c] + slope[c] * t[jj] + origin).astype(int)

        for cand in order:
            jj = np.unique(j[inl[cand]])
            pos = np.round(icpt[cand] + slope[cand] * t[jj] + origin).astype(int)
            inside = np.array([prof[a, max(0, p - strip):max(1, p)].mean(axis=0)
                               for a, p in zip(jj, pos)])
            inside = np.median(inside, axis=0)
            outside = np.median(np.array([prof[a, min(p + gap, m - w):].mean(axis=0)
                                          for a, p in zip(jj, pos)]), axis=0)
            if float(np.linalg.norm(inside - outside)) < max(6.0, 0.35 * ref):
                continue  # same stuff either side: a line in the background
            # On a strongly coloured background, the strip right against the
            # line having the background's own colour -- only lighter or
            # darker, a lit ridge or a shaded row of a knurled mat -- means the
            # line is a ridge in the background, not the card's edge. Skipped
            # on near-neutral backgrounds, where a silver or white border can
            # share the background's (lack of) colour and differ only in L.
            sliver = np.median(np.array([prof[a, max(0, p - w):max(1, p)].mean(axis=0)
                                         for a, p in zip(jj, pos)]), axis=0)
            out_chroma = float(np.linalg.norm(outside[1:] - 128.0))
            if out_chroma > 12.0 and float(np.linalg.norm(sliver[1:] - outside[1:])) < 0.25 * out_chroma:
                continue
            # A lamp casts the card's shadow along one or two sides: a dark
            # strip just outside the cut edge, with its own sharp outer rim.
            # Inside that rim is shadow -- dark, but still background-like,
            # nearer the cloth than the card -- so require the strip inside
            # the line to look more like the card than the background too.
            # (Only a strip darker than the background can be shadow; a light
            # silver border against a light grey wall must not be tested this
            # way, since it can sit nearer the wall than the art inside it.)
            shadow = (inside[0] < bg[0] - 8.0
                      and np.linalg.norm(inside - interior) > np.linalg.norm(inside - bg))
            # A shadow is the same cloth in less light: darker, but still its
            # hue. A black border on a red mat is darker too, and next to
            # bright yellow art it can even sit nearer the mat than the art --
            # but it's neutral where the mat is red. When the background has
            # a clear colour cast, a strip only counts as shadow if it keeps
            # a good part of that cast.
            bg_chroma = bg[1:] - 128.0
            nb = float(np.linalg.norm(bg_chroma))
            if shadow and nb > 12.0:
                shadow = float(np.dot(inside[1:] - 128.0, bg_chroma)) / nb >= 0.4 * nb
            if float(np.linalg.norm(inside - bg)) >= max(6.0, 0.35 * ref) and not shadow:
                pick = cand
                # A card lying flat casts a shadow a millimetre wide at most.
                # A "shadow" passed over further out than that, with one dark
                # band running from it all the way in to this line, was the
                # card's own black border on a pale, colourless mat (the
                # colour-cast rescue above needs a tinted mat), and this line
                # is the printed frame -- so the cut edge is that outer line.
                # A dark stripe in the mat has mat between it and the card and
                # fails the band test. A real shadow's rim next to a black
                # border is _shadow_step_in's job, after polishing.
                here = icpt[cand] + slope[cand] * 0.5
                for s_cand, s_inside in (shadows if shadow_max_px is not None else []):
                    if icpt[s_cand] + slope[s_cand] * 0.5 - here <= shadow_max_px:
                        continue
                    jj = np.unique(j[inl[s_cand]])
                    bands = [prof[a, lo + gap:hi - gap].mean(axis=0)
                             for a, lo, hi in zip(jj, at(cand, jj), at(s_cand, jj))
                             if hi - lo > 2 * gap and lo + gap >= 0 and hi - gap <= m]
                    if len(bands) < 0.5 * len(jj):
                        continue
                    band = np.median(np.array(bands), axis=0)
                    to_bg = float(np.linalg.norm(band - bg))
                    if to_bg >= max(6.0, 0.35 * ref) and float(np.linalg.norm(band - s_inside)) < to_bg:
                        pick = s_cand
                        break
                break
            if shadow:
                shadows.append((cand, inside))
    if blur > 0:
        # A slightly soft edge shows as a band of near-identical lines a few
        # pixels wide; "outermost" would pick its outer rim every time, a
        # steady outward bias. The outermost *edge* is settled -- now centre
        # the line on the best-supported, strongest spot within that band.
        here = icpt[pick] + slope[pick] * 0.5
        all_off = icpt + slope * 0.5
        near = np.where((np.abs(all_off - here) <= blur) & (support >= 0.45 * best))[0]
        if len(near):
            merit = np.array([support[c] * np.median(P[inl[c], 2]) for c in near])
            pick = near[int(np.argmax(merit))]
    # one peak per profile: the one closest to the chosen line
    pred = icpt[pick] + slope[pick] * x
    chosen = {}
    for idx in np.where(inl[pick])[0]:
        if j[idx] not in chosen or abs(off[idx] - pred[idx]) < abs(off[chosen[j[idx]]] - pred[chosen[j[idx]]]):
            chosen[j[idx]] = idx
    return [(int(jj), float(off[idx])) for jj, idx in chosen.items()]


def _intersect(l1, l2):
    (p, r), (q, s) = l1, l2
    m = np.array([r, -s]).T
    if abs(np.linalg.det(m)) < 1e-9:
        return None
    t, _ = np.linalg.solve(m, q - p)
    return p + t * r


def refine_quad(bgr: np.ndarray, quad: np.ndarray,
                passes: tuple = REFINE_SEARCH_MM, polish: bool = True) -> tuple[np.ndarray, dict]:
    """Re-measure each side of an approximate quad on the full photo.

    Each side is sampled with perpendicular profiles over its middle stretch
    (the rounded corners are skipped), the cut edge is taken on each profile
    as the outermost strong colour step -- the card's own edge is the last
    thing before background, and its printed frame, the other strong step
    nearby, always lies inside it -- located to sub-pixel by a parabola
    through the peak, and the four robust line fits are intersected for the
    corners. Two passes: a wide one to pull in a candidate found on the small
    copy, then a narrow one around the first answer.
    """
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab = cv2.GaussianBlur(lab, (0, 0), 0.8)
    centre = quad.mean(axis=0)
    _, mean_side = _quad_shape(quad)
    ppmm_est = mean_side / ((CARD_SHORT_MM + CARD_LONG_MM) / 2)
    info = {"inlier": [], "residPx": []}

    box = max(2, int(round(0.35 * ppmm_est)))
    for in_mm, out_mm in passes:
        # sample a box width further than the search reach, so _box_step
        # still has a full window either side at the ends of the search
        inward = max(4, int(round(in_mm * ppmm_est))) + box
        outward = max(4, int(round(out_mm * ppmm_est))) + box
        lines = []
        info = {"inlier": [], "residPx": []}
        for i in range(4):
            p0, p1 = quad[i], quad[(i + 1) % 4]
            d = p1 - p0
            length = np.linalg.norm(d)
            tangent = d / length
            normal = np.array([-tangent[1], tangent[0]])
            if np.dot((p0 + p1) / 2 - centre, normal) < 0:
                normal = -normal  # point outward, away from the card
            t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, REFINE_PROFILES)
            centres = p0[None] + t[:, None] * d[None]
            prof = _sample_profiles(lab, centres, normal, tangent, inward, outward)
            g = _box_step(prof, box)
            line_pts = _outermost_line(g, t, inward, tol=max(0.8, 0.07 * ppmm_est), prof=prof,
                                       max_tilt=max(3.0, 0.025 * length), blur=box + 1.0,
                                       strip_px=1.0 * ppmm_est,
                                       shadow_max_px=SHADOW_WALK_MAX_MM * ppmm_est)
            pts = [centres[j] + off * normal for j, off in line_pts]
            fit = _fit_line(np.array(pts), tol=max(1.0, 0.08 * ppmm_est)) if len(pts) >= 8 else None
            if fit is None:
                # keep the side where it was rather than lose the card
                lines.append(((p0 + p1) / 2, tangent))
                info["inlier"].append(0.0)
                info["residPx"].append(None)
                continue
            line, inl, resid = fit
            lines.append(line)
            info["inlier"].append(round(inl, 3))
            info["residPx"].append(round(resid, 2))
        new = []
        for i in range(4):
            c = _intersect(lines[i - 1], lines[i])
            new.append(quad[i] if c is None else c)
        quad = np.array(new)
    if polish:
        quad, info = _polish_quad(lab, quad, ppmm_est, info)
    return quad, info


POLISH_MIN_CONTRAST = 15.0  # Lab distance below which background and card can't be split by colour
SHADOW_MAX_MM = 1.2          # how far inside a shadow's rim the card's own edge is looked for
SHADOW_DARKER_L = 30.0       # a cast shadow next to the card is at least this much darker than the cloth
SHADOW_DARKER_THAN_CARD_L = 10.0  # ...and than the card just inside its edge
EDGE_LINE_PROMINENCE = 25.0  # the card's lit cut edge stands this far (L) above the dark either side


def _shadow_step_in(prof, s, cross, centres, normal, line, ppmm, bg_l, zero):
    """The card's own edge, when the polished one is really its shadow's rim.

    A card lit from one side and lying a little proud of the cloth casts a
    shadow along the far side, and right against the card that shadow is
    nearly black and nearly colourless -- the same as a black border, so the
    colour test above carries straight across it and stops at the shadow's
    outer rim, ~0.8 mm out. What gives it away is three things together,
    none of which a plain cut edge has: just inside that rim lies a band much
    darker than the cloth; inside *that*, within ~1 mm, the card's cut edge
    catches the light as a thin bright line, straight and parallel to the
    side; and the band is darker even than the card just inside the line --
    a shadow can be blacker than black ink, a border can't be darker than
    itself. Only when all three hold does the edge move in, to that line's
    outer rim -- the same rim the colour test takes on a side with no shadow.
    Returns (line, inlier fraction, residual) or None to keep the side as is.
    """
    # look 0.8 mm past the furthest line position too, to see the card inside it
    r_in, r_out = int(round((SHADOW_MAX_MM + 0.8) * ppmm)), int(round(0.6 * ppmm))
    r_in = min(r_in, zero - 1)
    # line the profiles up on the fitted line, not each one's own crossing:
    # those wander by a few px through a shadow's soft rim, enough to smear
    # a 2-3 px bright line out of the median
    (lp, ld) = line
    ln = np.array([-ld[1], ld[0]])
    along = float(np.dot(normal, ln))
    if abs(along) < 0.5:
        return None
    cross = {j: float(np.dot(lp - centres[j], ln)) / along for j in cross}
    rows_l, rows_s, used = [], [], []
    for j, o in cross.items():
        kc = int(round(o + zero))
        if kc - r_in < 0 or kc + r_out >= prof.shape[1]:
            continue
        rows_l.append(prof[j, kc - r_in:kc + r_out + 1, 0])
        rows_s.append(s[j, kc - r_in:kc + r_out + 1])
        used.append(j)
    if len(used) < 0.6 * len(centres):
        return None
    lm, sm = np.median(rows_l, axis=0), np.median(rows_s, axis=0)
    c0 = r_in  # index of the polished crossing; lower = inward
    win = max(2, int(round(0.3 * ppmm)))
    gap = max(2, int(round(0.15 * ppmm)))
    best = None
    for k in range(max(2 * win + gap, c0 - int(round(SHADOW_MAX_MM * ppmm))), c0 - gap):
        if lm[k] < lm[k - 1] or lm[k] < lm[k + 1]:
            continue
        prom = lm[k] - max(lm[k - win:k].min(), lm[k + 1:k + 1 + win].min())
        if prom >= EDGE_LINE_PROMINENCE and (best is None or prom > best[1]):
            best = (k, prom)
    if best is None:
        return None
    kp = best[0]
    band = lm[kp + gap:c0 - max(1, int(round(0.1 * ppmm)))]
    if len(band) < max(2, 0.15 * ppmm) or np.median(band) > bg_l - SHADOW_DARKER_L:
        return None
    # ...and darker than the card itself just inside that line. A black
    # border with some light print a millimetre in has a dark band and a
    # bright line too, but the band is the border, no darker than itself.
    card_l = float(np.median(lm[kp - gap - 2 * win:kp - gap]))
    if np.median(band) > card_l - SHADOW_DARKER_THAN_CARD_L:
        return None
    # each profile: the bright line near where the median put it, and the
    # point on its outer flank halfway down to the shadow
    up, sw = kp - c0, max(2, int(round(0.2 * ppmm)))
    pts = []
    for j in used:
        row = prof[j, :, 0]
        c = int(round(cross[j] + zero + up))
        a, b = max(1, c - sw), min(len(row) - win - 2, c + sw)
        if b <= a:
            continue
        pk = a + int(np.argmax(row[a:b + 1]))
        low = row[pk + 1:pk + 1 + win].min()
        if row[pk] - low < 0.6 * EDGE_LINE_PROMINENCE:
            continue
        thr = (row[pk] + low) / 2
        k = pk
        while k + 1 < len(row) and row[k + 1] >= thr:
            k += 1
        if k + 1 >= len(row):
            continue
        frac = (row[k] - thr) / max(1e-6, row[k] - row[k + 1])
        pts.append(centres[j] + ((k + frac) - zero) * normal)
    if len(pts) < 0.6 * len(centres):
        return None
    fit = _fit_line(np.array(pts), tol=max(1.0, 0.06 * ppmm))
    if fit is None or fit[1] < 0.7:
        return None
    (p_new, d_new), (p_old, d_old) = fit[0], line
    if abs(d_new[0] * d_old[1] - d_new[1] * d_old[0]) > np.sin(np.radians(0.3)):
        return None  # not parallel to the side: not the card's edge
    moved = abs(float(np.dot(p_new - p_old, np.array([-d_old[1], d_old[0]]))))
    if not (0.15 * ppmm <= moved <= (SHADOW_MAX_MM + 0.1) * ppmm):
        return None
    return fit


SLEEVE_MIN_MM = 0.3          # narrower than this, a pale rim is the card's own lit cut side
SLEEVE_MAX_MM = 1.3          # how far inside a sleeve's folded edge the card's own edge is looked for
SLEEVE_CARD_MM = (1.4, 2.2)  # where the card's own colour is read, inside the polished line
SLEEVE_CARD_NEAR = 14.0      # Lab distance within which a colour counts as the card's own
SLEEVE_BAND_FAR = 30.0       # ...and the band outside it must sit at least this far from it
SLEEVE_NEUTRAL_CHROMA = 8.0  # some of that band is colourless: clear plastic, not print


def _sleeve_step_in(prof, cross, centres, normal, line, ppmm, zero):
    """The card's own edge, when the polished one is really a sleeve's fold.

    A card in a penny sleeve sits a little inside the sleeve's folded side.
    From above, that side reads outside-in as cloth, then a thin bright glint
    where the fold catches the light, then a colourless grey strip where the
    plastic tents down from the card's face to the table, and only then the
    card's printed border. The colour test above sees the glint as "not
    cloth" and stops at its outer rim -- 0.4-0.7 mm outside the card, all of
    it added to one side's border (measured on Galarian Moltres in sleeves,
    2026-12-02: the left cut edge 10 px out on three photos of five).

    What gives the sleeve away, none of which a bare card has: inside the
    polished line, the card's own colour (read 1.4-2.2 mm in) isn't reached
    for at least 0.3 mm -- a bare card's lit cut side is a hair's width --
    the strip before it is far from that colour, and part of it is
    colourless. Only when all of that holds along the side does the edge
    move in, to where each profile turns the card's colour. Returns
    (line, inlier fraction, residual) or None to keep the side as is.
    """
    (lp, ld) = line
    ln = np.array([-ld[1], ld[0]])
    along = float(np.dot(normal, ln))
    if abs(along) < 0.5:
        return None
    cross = {j: float(np.dot(lp - centres[j], ln)) / along for j in cross}
    c_lo, c_hi = (int(round(v * ppmm)) for v in SLEEVE_CARD_MM)
    reach = int(round((SLEEVE_MAX_MM + 0.3) * ppmm))
    out = max(2, int(round(0.2 * ppmm)))
    run = max(3, int(round(0.25 * ppmm)))
    rows_d, rows_c, used, kcs = [], [], [], []
    for j, o in cross.items():
        kc = int(round(o + zero))
        if kc - c_hi < 0 or kc + out >= prof.shape[1]:
            continue
        row = prof[j]
        card = np.median(row[kc - c_hi:kc - c_lo + 1], axis=0)
        seg = row[kc - reach:kc + out + 1]  # inside -> outside, crossing at index reach
        rows_d.append(np.linalg.norm(seg - card, axis=1))
        rows_c.append(np.linalg.norm(seg[:, 1:] - 128.0, axis=1))
        used.append(j)
        kcs.append(kc)
    if len(used) < 0.6 * len(centres):
        return None
    md, mc = np.median(rows_d, axis=0), np.median(rows_c, axis=0)
    # walking in from the polished crossing, the first point from which the
    # profile stays on the card's colour for a run
    c0 = reach
    k_card = None
    for k in range(c0, run - 1, -1):
        if np.all(md[k - run + 1:k + 1] <= SLEEVE_CARD_NEAR):
            k_card = k
            break
    if k_card is None:
        return None
    width = c0 - k_card
    if not (SLEEVE_MIN_MM * ppmm <= width <= SLEEVE_MAX_MM * ppmm):
        return None
    band_d, band_c = md[k_card + 1:c0 + 1], mc[k_card + 1:c0 + 1]
    if np.median(band_d) < SLEEVE_BAND_FAR or band_c.min() > SLEEVE_NEUTRAL_CHROMA:
        return None
    # each profile: where it turns the card's colour, halfway from the band
    half = 0.5 * float(np.median(band_d))
    sw = max(2, int(round(0.3 * ppmm)))
    pts = []
    for d_row, j, kc in zip(rows_d, used, kcs):
        a, b = max(run, k_card - sw), min(c0, k_card + sw)
        for k in range(b, a - 1, -1):  # outside -> inside
            if d_row[k] > half and np.all(d_row[k - run:k] <= half):
                frac = (d_row[k] - half) / max(1e-6, d_row[k] - d_row[k - 1])
                pts.append(centres[j] + ((kc - zero) + (k - frac) - c0) * normal)
                break
    if len(pts) < 0.6 * len(centres):
        return None
    fit = _fit_line(np.array(pts), tol=max(1.0, 0.06 * ppmm))
    if fit is None or fit[1] < 0.7:
        return None
    (p_new, d_new), (p_old, d_old) = fit[0], line
    if abs(d_new[0] * d_old[1] - d_new[1] * d_old[0]) > np.sin(np.radians(0.3)):
        return None  # not parallel to the side: not the card's edge
    moved = abs(float(np.dot(p_new - p_old, np.array([-d_old[1], d_old[0]]))))
    if not ((SLEEVE_MIN_MM - 0.1) * ppmm <= moved <= (SLEEVE_MAX_MM + 0.1) * ppmm):
        return None
    return fit


def _polish_quad(lab: np.ndarray, quad: np.ndarray, ppmm: float, info: dict):
    """Pin each side of an already-close quad to the exact cut edge.

    The line vote above works on 0.35 mm box steps, which is what lets it
    ignore cloth texture -- but it also blurs together two real edges a few
    px apart. A card's cut side catches the light as a pale strip between the
    background and the printed border, and the vote's peak drifts between
    the strip's outer and inner rim depending on how brightly it lit up at
    each point. Fitted through those, a dead-level top edge came out tilted
    0.3 degrees, the bottom 0.5.

    So once the line is within a couple of px, each profile is read directly:
    the colours are projected onto the axis from the background (just outside)
    to the card (just inside), and the edge is where that projection first
    crosses halfway coming in from outside -- and then stays on the card side
    for a quarter of a millimetre, so one dark row of a ridged mat can't
    trigger it. The pale strip is far from the background's colour, so the
    crossing lands on its outer rim, the true cut edge. A side whose fit
    isn't clean, or whose background and card are too alike in colour to
    split this way (silver on grey), keeps the line the vote gave it.
    """
    centre = quad.mean(axis=0)
    reach = max(3, int(round(0.6 * ppmm)))
    out_lo, out_hi = max(2, int(round(0.5 * ppmm))), max(4, int(round(1.3 * ppmm)))
    in_lo, in_hi = max(2, int(round(0.4 * ppmm))), max(4, int(round(1.2 * ppmm)))
    # sampled deeper than the card colour is taken from, so a side that
    # turns out to be a shadow's rim can still look ~1 mm further in, and a
    # sleeved card's own colour can be read past the sleeve's strip
    deep = max(in_hi, int(round(3.0 * ppmm)))
    run = max(3, int(round(0.25 * ppmm)))
    lines, polished, stepped, sleeved = [], [], [], []
    for i in range(4):
        p0, p1 = quad[i], quad[(i + 1) % 4]
        d = p1 - p0
        length = float(np.linalg.norm(d))
        tangent = d / length
        normal = np.array([-tangent[1], tangent[0]])
        if np.dot((p0 + p1) / 2 - centre, normal) < 0:
            normal = -normal
        keep = ((p0 + p1) / 2, tangent)
        t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, REFINE_PROFILES)
        centres = p0[None] + t[:, None] * d[None]
        prof = _sample_profiles(lab, centres, normal, tangent, deep, out_hi)

        def keep_side():
            # A sleeve's fold glints in broken dashes, so the read below often
            # can't fit it cleanly and the side stays on the vote's line --
            # which, as the outermost step, is that same fold. Check for one
            # there too.
            inner = _sleeve_step_in(prof, {j: 0.0 for j in range(len(t))}, centres, normal,
                                    keep, ppmm, deep)
            if inner is None:
                lines.append(keep)
                return
            lines.append(inner[0])
            sleeved.append(i)
            info["inlier"][i], info["residPx"][i] = round(inner[1], 3), round(inner[2], 2)

        offs = np.arange(-deep, out_hi + 1)
        bg = np.median(prof[:, offs >= out_lo].mean(axis=1), axis=0)
        card = np.median(prof[:, (offs <= -in_lo) & (offs >= -in_hi)].mean(axis=1), axis=0)
        axis = card - bg
        span = float(np.linalg.norm(axis))
        if span < POLISH_MIN_CONTRAST:
            keep_side()
            continue
        # 0 = background, 1 = card: how far along the background->card axis
        # a colour sits, or -- when the two differ in hue, not just lightness
        # -- how far its hue has moved off the background's, whichever is
        # more. The pale cut side is lighter than a red mat and a dark border
        # both, so on the axis alone it scores as mat; it's the hue that gives
        # it away. Hue only, because the mat's own lit ridges are lighter too
        # but just as red.
        proj = (prof - bg) @ axis / (span * span)
        ab_span = float(np.linalg.norm(axis[1:]))
        if ab_span > 12.0:
            s = np.maximum(proj, np.linalg.norm(prof[..., 1:] - bg[1:], axis=2) / ab_span)
        else:
            s = proj
        lo_i, hi_i = deep - reach, deep + reach  # search window, as indices
        pts, cross = [], {}
        for jdx in range(len(t)):
            row = s[jdx]
            for k in range(hi_i, lo_i - 1, -1):  # outside -> inside
                if row[k] < 0.5 or row[k + 1] >= 0.5 or k - run + 1 < 0:
                    continue
                if np.all(row[k - run + 1:k + 1] >= 0.5):
                    frac = (0.5 - row[k + 1]) / max(1e-6, row[k] - row[k + 1])
                    cross[jdx] = (k + 1 - frac) - deep
                    pts.append(centres[jdx] + cross[jdx] * normal)
                    break
        fit = _fit_line(np.array(pts), tol=max(1.0, 0.06 * ppmm)) if len(pts) >= 0.6 * len(t) else None
        if fit is None or fit[1] < 0.7:
            keep_side()
            continue
        line, inl, resid = fit
        inner = _shadow_step_in(prof, s, cross, centres, normal, line, ppmm, float(bg[0]), deep)
        if inner is not None:
            line, inl, resid = inner
            stepped.append(i)
        else:
            inner = _sleeve_step_in(prof, cross, centres, normal, line, ppmm, deep)
            if inner is not None:
                line, inl, resid = inner
                sleeved.append(i)
        lines.append(line)
        polished.append(i)
        info["inlier"][i], info["residPx"][i] = round(inl, 3), round(resid, 2)
    if not polished and not sleeved:
        return quad, info
    if stepped:
        info["shadowStepIn"] = stepped
    if sleeved:
        info["sleeveStepIn"] = sleeved
    new = []
    for i in range(4):
        c = _intersect(lines[i - 1], lines[i])
        new.append(quad[i] if c is None else c)
    info["polished"] = polished
    return np.array(new), info


LOOSE_SLEEVE_MAX_MM = 6.0      # how far inside a loose sleeve's edge the card can sit (a penny sleeve's top)
LOOSE_SLEEVE_MIN_MM = 0.4      # nearer than this, _sleeve_step_in's fold handling already applies
LOOSE_NEAR_MM = (0.3, 0.9)     # where the band just inside the outline is read
LOOSE_OUT_MM = (0.6, 2.2)      # ...and the band just outside it
LOOSE_PLASTIC_CHROMA = 10.0    # that band on a loose side: clear plastic, colourless
LOOSE_BORDER_CHROMA = 18.0     # the card's own border, as seen on a side where it touches the sleeve
LOOSE_STEP_AB = 14.0           # hue change that marks the step from plastic onto the card
LOOSE_MATCH_HUE_DEG = 20.0     # the card colour behind the plastic has the touching side's border hue
                               # (hue, not colour: glare on the plastic washes the border out)
LOOSE_MAX_TILT_DEG = 3.0       # a card can sit a little crooked in a loose sleeve
CLEAR_MATCH = 24.0             # Lab: inside band vs outside band on a side where the mat shows through
CLEAR_STEP = 20.0              # Lab: change from that see-through band onto the card
CLEAR_GRAIN_CORR = 0.28        # the mat's pattern must carry on across the outline this well...
CLEAR_GRAIN_SD = 3.0           # ...and have a pattern to carry on (lightness spread, Lab L)
CLEAR_GRAIN_SHIFT_MM = 3.0     # pattern that runs at a slant meets the outline this far along
CLEAR_WEAK = 12.0              # Lab: a weaker step can still be the edge, if the card's shape agrees...
CLEAR_RELATIVE = 0.4           # ...and it's at least this strong next to the side's strongest candidate
CLEAR_CANDIDATES = 5           # candidates kept per side
CLEAR_STAY_COST = 0.015        # held against leaving a see-through side on the plastic (aspect-error units)
CLEAR_WEAKER_COST = 0.01       # held against a candidate, scaled by how much weaker than the side's strongest
CLEAR_STEP_HALF_MM = 0.25      # the step is read between this far either side of the edge
CLEAR_TILT_STEP_DEG = 0.1      # tilts tried for the card's edge
CLEAR_GAP_SUM_MM = 5.0         # a penny sleeve is ~3.7 mm wider and ~4 mm longer than the card
CLEAR_ASPECT_SLACK = 0.015     # the card inside may not come out less card-shaped than the sleeve, past this


def _mat_carries_on(lab: np.ndarray, p0: np.ndarray, p1: np.ndarray, normal: np.ndarray,
                    ppmm: float) -> bool:
    """Whether the mat's own pattern -- wood grain, cloth weave -- carries on
    across a side, from just outside it to just inside: what clear plastic
    shows, and a card's border doesn't. A dark border on black cloth matches
    the cloth's colour as well as the plastic would (Mew VMAX, 2026-12-02),
    but not its pattern; a mat with no pattern to speak of can't tell, and
    counts as no."""
    d = p1 - p0
    length = float(np.linalg.norm(d))
    step = 0.25 * ppmm
    n = int(length / step)
    if n < 40:
        return False
    tangent = d / length
    t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, n)
    reach = int(round(LOOSE_OUT_MM[1] * ppmm))
    prof = _sample_profiles(lab[..., :1], p0[None] + t[:, None] * d[None], normal, tangent,
                            reach, reach, 1)[..., 0]
    z = reach
    n0, n1 = (int(round(v * ppmm)) for v in LOOSE_NEAR_MM)
    o0, o1 = (int(round(v * ppmm)) for v in LOOSE_OUT_MM)
    near = prof[:, z - n1:z - n0 + 1].mean(axis=1)
    out = prof[:, z + o0:z + o1 + 1].mean(axis=1)

    def detail(v):  # less the slow changes of light along the side
        return v - cv2.GaussianBlur(v.reshape(-1, 1).astype(np.float32), (0, 0), 4.0 / 0.25).ravel()

    a, b = detail(near), detail(out)
    if b.std() < CLEAR_GRAIN_SD:
        return False
    best = -1.0
    reach_s = int(round(CLEAR_GRAIN_SHIFT_MM / 0.25))
    for k in range(-reach_s, reach_s + 1):
        x, y = (a[k:], b[:n - k]) if k >= 0 else (a[:k], b[-k:])
        if x.std() > 1e-6 and y.std() > 1e-6:
            best = max(best, float(np.corrcoef(x, y)[0, 1]))
    return best >= CLEAR_GRAIN_CORR


def _loose_sleeve_step_in(lab: np.ndarray, quad: np.ndarray,
                          debug: list | None = None) -> tuple[np.ndarray, list[int]]:
    """Move sides that landed on a loose sleeve's edge in to the card's own edge.

    A card in a penny sleeve that's too big for it slides around: it rests
    against one side and leaves 1.5-4 mm of empty plastic along the others
    (Japanese Fossil Sandslash, 2026-12-02: 3.9 mm at the top, 1.6 and 1.9 mm
    at the sides, touching at the bottom). That sleeve is itself card-shaped,
    within 1% of a card's proportions, so the locator takes its outline, and
    _sleeve_step_in -- built for the sub-millimetre fold of a snug sleeve --
    only rescues the side where the card touches. Three sides measured on the
    sleeve swing the centering by 10+ points.

    Two ways to tell, tried per side:
    - coloured border: on a side where the card touches the sleeve, the band
      just inside the outline is the card's own border colour. On a loose side
      that band is colourless plastic, and the first change of hue behind it
      lands on that same border colour. A bare card's border is the same colour
      all round, and a snug sleeve shows the border on every side, so neither
      can produce that pattern.
    - see-through: on a loose side the band just inside the outline is the mat
      seen through clear plastic, so it matches the band just outside, profile
      by profile; on a card edge it's the border, which doesn't. This is what
      catches silver and white borders, which the hue test can't tell from the
      plastic (Pikachu ex SAR in a penny sleeve on wood, 2026-12-02: 2.6, 1.5
      and 1.4 mm of plastic at the top, right and left). A bare card whose
      border happens to match the mat would pass too, so moves found this way
      must add up to no more than a penny sleeve's slack across each axis and
      leave the card no less card-shaped than the outline was.

    Returns the corrected quad and which sides moved (none: quad unchanged).
    """
    centre = quad.mean(axis=0)
    ppmm = (np.linalg.norm(quad[1] - quad[0]) + np.linalg.norm(quad[2] - quad[1])) / (CARD_SHORT_MM + CARD_LONG_MM)
    inward = int(round((LOOSE_SLEEVE_MAX_MM + 0.5) * ppmm))
    outward = int(round((LOOSE_OUT_MM[1] + 0.3) * ppmm))
    n0, n1 = (int(round(v * ppmm)) for v in LOOSE_NEAR_MM)
    o0, o1 = (int(round(v * ppmm)) for v in LOOSE_OUT_MM)
    run = max(3, int(round(0.4 * ppmm)))
    lo = int(round(LOOSE_SLEEVE_MIN_MM * ppmm))
    inward_max = int(round(LOOSE_SLEEVE_MAX_MM * ppmm))
    sides = []
    for i in range(4):
        p0, p1 = quad[i], quad[(i + 1) % 4]
        d = p1 - p0
        tangent = d / np.linalg.norm(d)
        normal = np.array([-tangent[1], tangent[0]])
        if np.dot((p0 + p1) / 2 - centre, normal) < 0:
            normal = -normal
        t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, REFINE_PROFILES)
        centres = p0[None] + t[:, None] * d[None]
        prof = _sample_profiles(lab, centres, normal, tangent, inward, outward)
        z = inward  # the outline's index; lower = further in
        near = np.median(prof[:, z - n1:z - n0 + 1].reshape(-1, 3), axis=0)
        dab = np.linalg.norm(prof[..., 1:] - near[1:], axis=2)
        steps = {}
        for j in range(len(t)):
            for k in range(z - lo, run - 1, -1):  # outside -> inside
                if np.all(dab[j, k - run + 1:k + 1] > LOOSE_STEP_AB):
                    steps[j] = k
                    break
        deep = (np.median([np.median(prof[j, k - run + 1:k + 1], axis=0) for j, k in steps.items()], axis=0)
                if len(steps) >= 0.6 * len(t) else None)
        # the see-through reading, profile by profile: the mat's grain and
        # light change along the side, so each profile is its own reference
        near_j = np.median(prof[:, z - n1:z - n0 + 1], axis=1)
        out_j = np.median(prof[:, z + o0:z + o1 + 1], axis=1)
        match = float(np.median(np.linalg.norm(near_j - out_j, axis=1)))
        sides.append({"near": near, "deep": deep, "steps": steps, "prof": prof,
                      "match": match, "out": np.median(out_j, axis=0),
                      "along": (t - 0.5) * np.linalg.norm(d),
                      "centres": centres, "normal": normal, "tangent": tangent, "z": z})

    def chroma(c):
        return float(np.linalg.norm(c[1:] - 128.0))

    def hue_gap(c1, c2):
        h1 = np.arctan2(c1[2] - 128.0, c1[1] - 128.0)
        h2 = np.arctan2(c2[2] - 128.0, c2[1] - 128.0)
        return float(np.degrees(abs((h1 - h2 + np.pi) % (2 * np.pi) - np.pi)))

    def halfway(s, j, k, ref, deep_c):
        """Where profile j crosses halfway from `ref` to `deep_c`, projected
        on the axis between the two colours, searching out from step k."""
        axis = deep_c - ref
        span2 = float(axis @ axis)
        if span2 < 1e-6:
            return None
        proj = (s["prof"][j] - ref) @ axis / span2
        for m in range(min(k + run, s["z"] - lo), run, -1):  # outside -> inside
            if proj[m] < 0.5 <= proj[m - 1]:
                frac = (0.5 - proj[m]) / max(1e-6, proj[m - 1] - proj[m])
                return s["centres"][j] + (m - frac - s["z"]) * s["normal"]
        return None

    def accept(i, s, line, how):
        """line, if it's the card's edge at a loose sleeve's depth and tilt."""
        (p_new, d_new) = line
        tilt = abs(d_new[0] * s["tangent"][1] - d_new[1] * s["tangent"][0])
        mid = (quad[i] + quad[(i + 1) % 4]) / 2
        depth = float(np.dot(mid - p_new, s["normal"]))  # >0: moved inward, at the side's middle
        if debug is not None:
            debug.append({"side": i, "how": how, "match": round(s["match"], 1),
                          "tiltDeg": round(float(np.degrees(np.arcsin(min(1.0, tilt)))), 2),
                          "depthMm": round(depth / ppmm, 2)})
        if (tilt <= np.sin(np.radians(LOOSE_MAX_TILT_DEG))
                and (LOOSE_SLEEVE_MIN_MM - 0.1) * ppmm <= depth <= (LOOSE_SLEEVE_MAX_MM + 0.1) * ppmm):
            return line, depth
        return None, 0.0

    def fitted(i, s, pts):
        """The card's edge through pts, if it's a steady line at a sleeve's depth."""
        fit = _fit_line(np.array(pts), tol=max(1.0, 0.06 * ppmm)) if len(pts) >= 0.6 * REFINE_PROFILES else None
        if fit is None or fit[1] < 0.7:
            return None, 0.0
        return accept(i, s, fit[0], "coloured")

    slopes = np.tan(np.radians(np.arange(-LOOSE_MAX_TILT_DEG, LOOSE_MAX_TILT_DEG + 1e-6, CLEAR_TILT_STEP_DEG)))
    h = max(2, int(round(CLEAR_STEP_HALF_MM * ppmm)))

    def clear_edges(i, s):
        """Where the card's edge may be behind see-through plastic, as
        [(line, depth, strength)], strongest first. A candidate is a straight
        line, at any small tilt, with a colour step across it once the
        profiles are lined up along it and averaged: per profile the step is
        lost in the mat's grain showing through, but along the whole edge the
        grain (which runs at its own angle) averages out and the cut edge
        doesn't. And there must be nothing but mat between it and the outline,
        which rules out most of the border's own steps onto the art. Not all:
        a dark border on a shadowed mat can pass for mat too (the Pikachu's
        left side), so the pick between candidates is left to the card's
        shape, in _loose_sleeve_step_in."""
        prof, z, along = s["prof"], s["z"], s["along"]
        n_off = prof.shape[1]
        ks = np.arange(n_off, dtype=np.float32)
        rows = np.arange(len(along))[:, None]
        peaks = []
        for a in slopes:
            idx = np.clip(ks[None, :] + (a * along).astype(np.float32)[:, None], 0, n_off - 1)
            i0 = np.floor(idx).astype(int)
            f = (idx - i0)[..., None]
            i1 = np.minimum(i0 + 1, n_off - 1)
            m = np.median(prof[rows, i0] * (1 - f) + prof[rows, i1] * f, axis=0)   # (n_off, 3)
            g = np.zeros(n_off)
            g[h:n_off - h] = np.linalg.norm(m[2 * h:] - m[:-2 * h], axis=1)
            # two steps' width in at least: the sleeve's own welded edge
            # sits right on the outline and steps just as hard
            for k in range(z - lo - 2 * h, z - inward_max, -1):
                if g[k] >= CLEAR_WEAK and g[k] >= g[k - 1] and g[k] > g[k + 1]:
                    peaks.append((float(g[k]), a, k, m, g))
        peaks.sort(key=lambda p: -p[0])
        found, taken = [], []
        for strength, a, k, m, g in peaks:
            den = g[k - 1] - 2 * g[k] + g[k + 1]
            kf = k + (0.5 * (g[k - 1] - g[k + 1]) / den if den < 0 else 0.0)
            if any(abs(kf - t) < 2 * h for t in taken):
                continue   # the same step at a neighbouring tilt
            taken.append(kf)
            gap = m[int(np.ceil(kf + h)):z - lo + 1]
            if len(gap) and float(np.percentile(np.linalg.norm(gap - s["out"], axis=1), 80)) > CLEAR_MATCH:
                continue
            mid = s["centres"][len(along) // 2] - along[len(along) // 2] * s["tangent"]
            direction = s["tangent"] + a * s["normal"]
            line, depth = accept(i, s, (mid + (kf - z) * s["normal"], direction / np.linalg.norm(direction)),
                                 f"clear {strength:.0f}")
            if line is not None:
                found.append((line, depth, strength))
            if len(found) == CLEAR_CANDIDATES:
                break
        if not found or found[0][2] < CLEAR_STEP:
            return []
        return [c for c in found if c[2] >= CLEAR_RELATIVE * found[0][2]]

    borders = [s["near"] for s in sides if chroma(s["near"]) >= LOOSE_BORDER_CHROMA]
    # a sleeve is card-shaped itself; an outline that isn't is a wrong
    # outline, and shrinking it into shape would only hide that
    clear_ok = _quad_shape(quad)[0] <= LOCATED_ASPECT_TOL
    # per side, the lines it may end up on: (line, depth, strength or None)
    options = []
    for i, s in enumerate(sides):
        stay = (quad[i], s["tangent"])
        deep = s["deep"]
        coloured = (bool(borders) and chroma(s["near"]) <= LOOSE_PLASTIC_CHROMA and deep is not None
                    and chroma(deep) >= LOOSE_BORDER_CHROMA
                    and min(hue_gap(deep, b) for b in borders) <= LOOSE_MATCH_HUE_DEG)
        if coloured:
            pts = [p for j, k in s["steps"].items()
                   if (p := halfway(s, j, k, s["near"], deep)) is not None]
            line, depth = fitted(i, s, pts)
            if line is not None:
                options.append([(line, depth, None)])
                continue
        cands = (clear_edges(i, s) if clear_ok and s["match"] <= CLEAR_MATCH
                 and _mat_carries_on(lab, quad[i], quad[(i + 1) % 4], s["normal"], ppmm) else [])
        options.append([(stay, 0.0, None)] + cands)

    def build(lines):
        new = []
        for i in range(4):
            c = _intersect(lines[i - 1], lines[i])
            new.append(quad[i] if c is None else c)
        return np.array(new)

    # the see-through sides: whichever choice of candidates (or staying put)
    # leaves the most card-shaped card, within a penny sleeve's slack, with
    # a little held against staying on a side that looks like plastic and
    # against the weaker candidates
    best = None
    for combo in itertools.product(*options):
        clear = [i for i, c in enumerate(combo) if c[2] is not None]
        d = [c[1] for c in combo]
        if clear and max(d[0] + d[2], d[1] + d[3]) > CLEAR_GAP_SUM_MM * ppmm:
            continue   # more slack than a penny sleeve has: that was print, not plastic
        new = build([c[0] for c in combo])
        cost = _quad_shape(new)[0]
        for i, c in enumerate(combo):
            if len(options[i]) > 1:
                strongest = options[i][1][2]
                cost += CLEAR_STAY_COST if c[2] is None else CLEAR_WEAKER_COST * (1 - c[2] / strongest)
        if best is None or cost < best[0]:
            best = (cost, new, [i for i, c in enumerate(combo) if c[1] > 0], clear)
    if best is None or not best[2]:
        return quad, []
    _, new, moved, clear = best
    # what's left must be a card, or the sleeve reading was wrong
    err = _quad_shape(new)[0]
    if err > LOCATED_ASPECT_TOL or (clear and err > _quad_shape(quad)[0] + CLEAR_ASPECT_SLACK):
        return quad, []
    return new, moved


SIDE_STEP_L = 15.0     # Lab change across an edge, along the side's own direction, that counts as support
SIDE_WEAK = 0.7        # a side backed this little along its length may not be an edge at all...
SIDE_STRONG = 0.9      # ...and is swapped for another candidate's line in that place backed at least this well
SIDE_SWAP_INSIDE_MM = 1.0  # unless that line lies wholly this far inside (the printed frame, not the cut edge)


def _edge_backing(lab: np.ndarray, quad: np.ndarray) -> list[float]:
    """How much of each side has a real edge under it: the fraction of
    profiles whose inside-vs-outside colour change runs the same way as the
    side's median change, by at least SIDE_STEP_L. A cut edge changes the
    same way all along (card lighter than the mat, say); a line drawn across
    speckled cloth, or across the card's own print, changes at random."""
    centre = quad.mean(axis=0)
    ppmm = (np.linalg.norm(quad[1] - quad[0]) + np.linalg.norm(quad[2] - quad[1])) / (CARD_SHORT_MM + CARD_LONG_MM)
    a, b = int(round(0.4 * ppmm)), int(round(1.2 * ppmm))
    t = np.linspace(CORNER_SKIP_FRAC, 1 - CORNER_SKIP_FRAC, REFINE_PROFILES)
    out = []
    for i in range(4):
        p0, p1 = quad[i], quad[(i + 1) % 4]
        d = p1 - p0
        tangent = d / np.linalg.norm(d)
        normal = np.array([-tangent[1], tangent[0]])
        if np.dot((p0 + p1) / 2 - centre, normal) < 0:
            normal = -normal
        prof = _sample_profiles(lab, p0[None] + t[:, None] * d[None], normal, tangent, b, b)
        step = prof[:, :b - a + 1].mean(axis=1) - prof[:, b + a:].mean(axis=1)  # inside - outside
        ref = np.median(step, axis=0)
        u = ref / max(1e-6, float(np.linalg.norm(ref)))
        out.append(float(((step @ u) > SIDE_STEP_L).mean()))
    return out


def _swap_weak_sides(lab: np.ndarray, quad: np.ndarray, alts: list[np.ndarray]):
    """Replace a side with next to no edge under it by a runner-up's line.

    The candidates are judged as whole outlines on a small copy, so one with
    three good sides and a fourth cutting across the photo can still win --
    on a speckled foam mat (gold Mega Rayquaza ex, 2026-12-02) k-means' top
    side ran from the mat at one end to the middle of the card's name bar at
    the other, 5 degrees off its bottom, and that card read top/bottom
    "not found". GrabCut had the real top edge all along. So a side backed
    along less than SIDE_WEAK of its length takes the matching side of any
    runner-up that's backed along SIDE_STRONG, unless that line lies wholly
    inside it (the printed frame is a strong straight edge too). The result
    must still be card-shaped and better backed on its weakest side, or the
    winner stands as it was. Returns (quad, swapped side indices).
    """
    sup = _edge_backing(lab, quad)
    weak = [i for i in range(4) if sup[i] < SIDE_WEAK]
    if not weak:
        return quad, []
    centre = quad.mean(axis=0)
    ppmm = (np.linalg.norm(quad[1] - quad[0]) + np.linalg.norm(quad[2] - quad[1])) / (CARD_SHORT_MM + CARD_LONG_MM)
    lines = [(quad[i], quad[(i + 1) % 4] - quad[i]) for i in range(4)]
    swapped = []
    for i in weak:
        p0, p1 = quad[i], quad[(i + 1) % 4]
        mid, d = (p0 + p1) / 2, (p1 - p0) / np.linalg.norm(p1 - p0)
        normal = np.array([-d[1], d[0]])
        if np.dot(mid - centre, normal) < 0:
            normal = -normal  # outward
        best = None
        for alt in alts:
            for k in range(4):
                q0, q1 = alt[k], alt[(k + 1) % 4]
                e = (q1 - q0) / np.linalg.norm(q1 - q0)
                if abs(e[0] * d[1] - e[1] * d[0]) > np.sin(np.radians(10)):
                    continue  # not this side's direction
                if np.linalg.norm((q0 + q1) / 2 - mid) > 0.25 * np.linalg.norm(p1 - p0):
                    continue  # not this side's place
                # how far out each end of the alternative sits from this side
                outs = [float(np.dot(pt - p0, normal)) for pt in (q0, q1)]
                if max(outs) < -SIDE_SWAP_INSIDE_MM * ppmm:
                    continue  # wholly inside: a frame line, not the edge
                # backed between this outline's own neighbouring sides: the
                # runner-up's corners can run well past the card (a hand-held
                # Pikachu, 2026-12-02: the right bottom line, but its corner
                # out on the fingers, which hid the line's backing)
                trial = [(quad[j], quad[(j + 1) % 4] - quad[j]) for j in range(4)]
                trial[i] = (q0, q1 - q0)
                corners = [_intersect(trial[j - 1], trial[j]) for j in range(4)]
                if any(c is None for c in corners):
                    continue
                backing = _edge_backing(lab, np.array(corners))[i]
                if backing < SIDE_STRONG:
                    continue
                if best is None or backing > best[0]:
                    best = (backing, (q0, q1 - q0))
        if best is not None:
            lines[i] = best[1]
            swapped.append(i)
    if not swapped:
        return quad, []
    new = []
    for i in range(4):
        c = _intersect(lines[i - 1], lines[i])
        new.append(quad[i] if c is None else c)
    new = np.array(new)
    if _quad_shape(new)[0] > LOCATED_ASPECT_TOL or min(_edge_backing(lab, new)) <= min(sup):
        return quad, []
    return new, swapped


def locate_card(bgr: np.ndarray) -> dict:
    """Find the card in a phone photo: refined full-resolution corners, ordered
    so the card reads portrait (tl, tr, br, bl), plus diagnostics.

    The straight-line finder (_line_quads) only joins in when the blob finders
    come back with nothing card-shaped: on a plain background they are better
    at the cut edge, while a line pair can be a strong printed line inside the
    card (a banner, the text box) too far in for refine_quad to reach out of.
    """
    memo: dict = {}  # the blob candidates, judged once and reused by the second try
    first = _locate_card(bgr, with_lines=False, memo=memo)
    if first["quad"] is not None and first["aspectErr"] <= LOCATED_ASPECT_TOL:
        return first
    second = _locate_card(bgr, with_lines=True, memo=memo)
    if second["quad"] is not None and (first["quad"] is None
                                       or second["aspectErr"] <= LOCATED_ASPECT_TOL):
        return second
    return first


def _locate_card(bgr: np.ndarray, with_lines: bool, memo: dict | None = None) -> dict:
    memo = {} if memo is None else memo
    h, w = bgr.shape[:2]
    scale = LOCATE_LONG_SIDE / max(h, w)
    if "small" not in memo:
        small = cv2.resize(bgr, (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                           interpolation=cv2.INTER_AREA)
        grad = _colour_gradient(small, 1.0)
        memo.update(small=small, grad=grad, gnorm=float(np.percentile(grad, 97)))
    small, grad, gnorm = memo["small"], memo["grad"], memo["gnorm"]

    def judge(cands):
        # Snap every candidate to the real edges nearby before judging it: a
        # contour's corners are rough (rounded card corners, glare gaps), and a
        # side a few pixels off its edge scores as if there were no edge at all.
        out = []
        for name, q in cands:
            if not _plausible(q, aspect_tol=0.22, angle_tol=28.0):
                continue
            q, _ = refine_quad(small, q, passes=((2.5, 2.5), (1.0, 1.0)), polish=False)
            s = _score_quad(q, grad, gnorm, small.shape[:2])
            if s > 0:
                out.append((s, name, q))
        return out

    if "blobs" not in memo:
        # k-means and GrabCut start from random seeds, and on a busy background
        # (woven fabric) one seed in three or so settles on a skewed outline for
        # both at once. Pooling a few fixed seeds makes a miss on every one
        # unlikely, and makes the answer repeatable: Re-detect on the same photo
        # gives the same result instead of a coin flip.
        cands = []
        for seed in LOCATE_SEEDS:
            cv2.setRNGSeed(seed)
            cands += _candidate_quads(small)
        memo["blobs"] = judge(cands)
    scored = list(memo["blobs"])
    if with_lines:
        scored += judge(_line_quads(small, grad, gnorm))  # no random seed, so once is enough
    scored.sort(key=lambda c: -c[0])
    if not scored or scored[0][0] < 0.25:
        return {"quad": None, "reason": "no card-shaped outline found in the photo",
                "candidates": len(scored)}
    score, source, quad = scored[0]

    # The card's printed frame is a strong rectangle of nearly the same shape
    # as its cut edge, a border's width inside it -- and on a card back or a
    # yellow-bordered card it can be the stronger of the two. When a
    # well-supported candidate encloses the winner by about one border width
    # (not a toploader's much wider gap), the enclosing one is the cut edge.
    _, side = _quad_shape(quad)
    best_outer = None
    for s, name, q in scored[1:]:
        _, side_q = _quad_shape(q)
        ratio = side / side_q
        if not (0.86 <= ratio <= 0.985) or s < 0.5 * score:
            continue
        if not _plausible(q, aspect_tol=0.08):
            continue
        poly = q.astype(np.float32).reshape(-1, 1, 2)
        if all(cv2.pointPolygonTest(poly, (float(x), float(y)), False) >= 0 for x, y in quad):
            if best_outer is None or s > best_outer[0]:
                best_outer = (s, name, q)
    if best_outer is not None:
        score, source, quad = best_outer
        source += "+outer"

    lab_full = []

    def full_lab():
        if not lab_full:
            lab_full.append(cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32), (0, 0), 0.8))
        return lab_full[0]

    def finish(score, source, quad, refine_info=None):
        if refine_info is None:
            quad, refine_info = refine_quad(bgr, quad / scale)
        quad, loose = _loose_sleeve_step_in(full_lab(), quad)
        if loose:
            refine_info["looseSleeveStepIn"] = loose
        # portrait: the long sides run top-to-bottom; which end is the top is
        # left to detect.py's printing check, as for a scan
        tl, tr, br, bl = quad
        if np.linalg.norm(tr - tl) + np.linalg.norm(br - bl) > np.linalg.norm(bl - tl) + np.linalg.norm(br - tr):
            quad = np.roll(quad, -1, axis=0)
        aspect_err, _ = _quad_shape(quad)
        tl, tr, br, bl = quad
        top, bottom = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
        left, right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
        keystone = max(abs(top - bottom) / max(top, bottom), abs(left - right) / max(left, right))
        return {"quad": quad, "source": source, "score": round(float(score), 3),
                "areaFrac": round(float(cv2.contourArea(quad.astype(np.float32)) / (h * w)), 3),
                "keystone": round(float(keystone), 3), "aspectErr": round(float(aspect_err), 3),
                "edgeFit": refine_info}

    # The top score is judged on the small copy, so a candidate with one side
    # latched onto a fabric fold or a shadow can still win there and only show
    # it's not card-shaped once refined at full size. GrabCut and k-means
    # start from random seeds, so that happens on some runs and not others --
    # the same photo would locate on one Re-detect and fall through to the
    # whole-image fallback on the next. So when the winner fails the shape
    # check, refine every runner-up at full size too and re-judge them all on
    # their refined outline. Aspect alone can't do that judging -- a skewed
    # quad can average out to a card's proportions -- so each is re-scored
    # on how well real edges back up all four refined sides, keystone counted
    # against it, and the best that is card-shaped wins.
    first = finish(score, source, quad)
    if first["aspectErr"] <= LOCATED_ASPECT_TOL:
        if min(_edge_backing(full_lab(), first["quad"])) >= SIDE_WEAK:
            return first
        # a side with next to no edge under it: see whether a runner-up has
        # the real one there (_swap_weak_sides). Runner-ups repeat across
        # seeds, so each distinct outline is refined at full size once.
        alts, seen = [], [quad]
        for s, name, q in scored:
            if len(alts) >= 4:
                break
            if any(np.abs(q - o).max() < 2.0 for o in seen):
                continue
            seen.append(q)
            alts.append(finish(s, name, q)["quad"])
        swapped_quad, swapped = _swap_weak_sides(full_lab(), first["quad"], alts)
        if not swapped:
            return first
        info = dict(first["edgeFit"])
        info["weakSideSwapped"] = swapped
        info.pop("looseSleeveStepIn", None)
        return finish(first["score"], first["source"] + "+swap", swapped_quad, info)
    def rejudge(cands, skip_edge_to_edge):
        best, best_s = None, -1.0
        for s, name, q in cands:
            alt = finish(s, name + "+fallback", q)
            if alt["aspectErr"] > LOCATED_ASPECT_TOL:
                continue
            # An outline running edge to edge across the photo is the holder,
            # not a card lying in it: a PSA slab cropped to its own width has
            # a body that refines card-shaped (Untitled.jpg, 4 Dec 2026), and
            # analyse_photo's toploader/slab handling should get it instead.
            xs = alt["quad"][:, 0]
            if skip_edge_to_edge and xs.min() < 0.01 * w and xs.max() > 0.99 * w:
                continue
            rescore = _score_quad(alt["quad"] * scale, grad, gnorm, small.shape[:2]) - alt["keystone"]
            if rescore > best_s:
                best, best_s = alt, rescore
        return best, best_s

    best, best_s = rejudge(scored[:8], skip_edge_to_edge=False)
    if best is None:
        # Nothing card-shaped among the top eight. Blob candidates repeat once
        # per seed and line boxes come in near-copies, so those eight can be
        # four outlines twice over, with a card-shaped runner-up just below
        # (the Mega Rayquaza in a Card Saver, 4 Dec 2026). Look further
        # down, one try per distinct outline. Only here, so a photo the top
        # eight already settle keeps exactly the outline it had.
        distinct = []
        for c in scored:
            if all(np.abs(c[2] - o[2]).max() >= 2.0 for o in distinct):
                distinct.append(c)
        tried = scored[:8]
        rest = [c for c in distinct if all(np.abs(c[2] - t[2]).max() >= 2.0 for t in tried)]
        best, best_s = rejudge(rest[:LOCATE_REJUDGE - 8], skip_edge_to_edge=True)
    if best is not None:
        best["score"] = round(float(best_s), 3)
        return best
    return first


def find_inner_quad(bgr: np.ndarray, area_frac_range=(0.15, 0.85), aspect_tol=0.08):
    """Find the card's own rectangle nested inside an already-corrected, oversized crop.

    Used when the outer trace turned out to be a toploader rather than the
    card: the toploader's own outline was already used to perspective-correct
    the photo, so the card inside it is now close to axis-aligned too, and
    shows up as its own clean, near-63x88mm rectangle -- no more corners or
    angle to solve, only which contour is the real one.
    """
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    smooth = cv2.bilateralFilter(gray, 9, 60, 60)
    edges = cv2.Canny(smooth, 20, 70)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_area = h * w
    target = CARD_LONG_MM / CARD_SHORT_MM

    candidates = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if not (img_area * area_frac_range[0] <= area <= img_area * area_frac_range[1]):
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        quad = _order_quad(approx.reshape(4, 2).astype(np.float64))
        tl, tr, br, bl = quad
        top, bottom = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
        left, right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
        aspect = ((left + right) / 2) / ((top + bottom) / 2)
        aspect_err = min(abs(aspect - target), abs(aspect - 1 / target)) / target
        if aspect_err > aspect_tol:
            continue
        candidates.append((aspect_err, area, cnt))

    if not candidates:
        return None
    candidates.sort(key=lambda c: (c[0], -c[1]))  # closest to true card proportions, then largest
    best_cnt = candidates[0][2]
    # approxPolyDP's 4 corners are a coarse simplification, and a card's own
    # rounded corners throw them off further -- each by a few pixels, enough
    # to tilt the whole rectangle a degree or so. minAreaRect fits the entire
    # contour's point cloud instead, which is far less sensitive to that.
    box = cv2.boxPoints(cv2.minAreaRect(best_cnt))
    return _order_quad(box.astype(np.float64))


def known_rect_for_size(w: int, h: int, ppmm: float, margin_mm: float = MARGIN_MM):
    """Where the card's own edge sits in a crop of this size, at this margin.

    Depends only on the crop's own orientation (portrait or landscape), not
    on any tracing -- so it's exactly as valid after a 90 degree rotation
    (which swaps w and h) as it was before, just recomputed for the new size
    rather than carried over as fixed coordinates that no longer apply.
    """
    m = margin_mm * ppmm
    portrait = h >= w
    card_w_mm, card_h_mm = (CARD_SHORT_MM, CARD_LONG_MM) if portrait else (CARD_LONG_MM, CARD_SHORT_MM)
    card_w_px, card_h_px = card_w_mm * ppmm, card_h_mm * ppmm
    return (int(round(m)), int(round(m)),
            int(round(m + card_w_px)), int(round(m + card_h_px)))


def warp_card(bgr: np.ndarray, quad: np.ndarray, ppmm: float = OUTPUT_PPMM,
              margin_mm: float = MARGIN_MM, fill=None):
    """Perspective-correct the quad onto an upright rectangle, background kept around it.

    The margin is not padding added after the fact -- the destination
    rectangle is simply drawn larger than the quad, so warpPerspective samples
    a bit further out along the same homography and pulls in real background
    pixels from just outside the card in the original photo. That gives
    detect.py's tracing the same kind of background margin a scanner crop has.
    """
    tl, tr, br, bl = quad
    top, bottom = np.linalg.norm(tr - tl), np.linalg.norm(br - bl)
    left, right = np.linalg.norm(bl - tl), np.linalg.norm(br - tr)
    w_px, h_px = (top + bottom) / 2, (left + right) / 2
    portrait = h_px >= w_px
    short_mm, long_mm = CARD_SHORT_MM, CARD_LONG_MM
    card_w_mm, card_h_mm = (short_mm, long_mm) if portrait else (long_mm, short_mm)

    m = margin_mm * ppmm
    card_w_px, card_h_px = card_w_mm * ppmm, card_h_mm * ppmm
    out_w, out_h = int(round(card_w_px + 2 * m)), int(round(card_h_px + 2 * m))
    dst = np.array([[m, m], [m + card_w_px, m], [m + card_w_px, m + card_h_px],
                    [m, m + card_h_px]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
    # Past the photo's own edge there is nothing to sample. Replicating the
    # last row smears it into streaks that a tracer reads as edges; a flat
    # fill in the background colour (when the caller knows it) reads as the
    # plain margin it stands in for.
    if fill is None:
        warped = cv2.warpPerspective(bgr, matrix, (out_w, out_h), flags=cv2.INTER_LANCZOS4,
                                      borderMode=cv2.BORDER_REPLICATE)
    else:
        warped = cv2.warpPerspective(bgr, matrix, (out_w, out_h), flags=cv2.INTER_LANCZOS4,
                                      borderMode=cv2.BORDER_CONSTANT,
                                      borderValue=tuple(float(v) for v in fill))
    # the quad's own corners land exactly here, by construction of the warp --
    # a caller that trusts this contour more than any colour search can treat
    # it as the known, precise cut edge rather than re-deriving it.
    known_rect = known_rect_for_size(out_w, out_h, ppmm, margin_mm)
    return warped, ppmm, known_rect, matrix


BEND_PROFILES = 24           # places along each side the real edge is read
BEND_REACH_MM = 1.2          # how far either side of the guide the real edge is looked for
BEND_ALONG_MM = 1.5          # each reading averages this far along the edge either way (cloth texture)
BEND_WARN_MM = 0.25          # an edge straying this far from its straight guide gets a warning
BEND_STRAY_MM = 0.12         # a reading this far off the smooth curve is a stray (glint, speck)
BEND_MIN_SHARE = 0.75        # share of readings that must sit on the curve to judge a side at all
CCW_TURN = {"top": "left", "left": "bottom", "bottom": "right", "right": "top"}


def _edge_readings(bgr: np.ndarray, rect, ppmm: float) -> dict:
    """The real cut edge, read at BEND_PROFILES places along each side's middle
    stretch: {crop side: (positions 0..1 along the side, mm outside the guide)},
    or None for a side whose background and border are too alike to read
    (silver on grey).

    A reading is the point where the colour, coming in from the background,
    gets halfway to the card's. A soft shadow along a side can drag single
    readings out, and the sleeve or a lit rim can split one edge into two
    close steps; edge_bend only trusts readings that line up on a smooth curve.
    Positions a reading couldn't be made at are NaN.
    """
    lab = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32), (0, 0), 0.8)
    x0, y0, x1, y1 = rect
    reach = max(4, int(round(BEND_REACH_MM * ppmm)))
    deep = reach + max(3, int(round(0.6 * ppmm)))
    across = max(2, int(round(BEND_ALONG_MM * ppmm)))
    ends = {"left": ((x0, y0), (x0, y1), (-1.0, 0.0)), "right": ((x1, y0), (x1, y1), (1.0, 0.0)),
            "top": ((x0, y0), (x1, y0), (0.0, -1.0)), "bottom": ((x0, y1), (x1, y1), (0.0, 1.0))}
    t = np.linspace(0.12, 0.88, BEND_PROFILES)
    offs = np.arange(-deep, deep + 1)
    out = {}
    for side, (p0, p1, normal) in ends.items():
        p0, p1, normal = np.array(p0, float), np.array(p1, float), np.array(normal)
        d = p1 - p0
        prof = _sample_profiles(lab, p0[None] + t[:, None] * d[None], normal, d / np.linalg.norm(d),
                                deep, deep, across=across)
        # background beyond the search window outside, card beyond it inside
        bg = np.median(prof[:, offs > reach].reshape(-1, 3), axis=0)
        card = np.median(prof[:, offs < -reach].reshape(-1, 3), axis=0)
        if float(np.linalg.norm(card - bg)) < POLISH_MIN_CONTRAST:
            out[side] = None
            continue
        # the point where the colour, coming in from the background, is
        # halfway to the card's -- once the stretch it reaches stays on the
        # card side for a quarter of a millimetre, so one dark row of a
        # ribbed mat can't stop it early
        s_ = (prof - bg) @ (card - bg) / float(np.dot(card - bg, card - bg))
        run = max(3, int(round(0.25 * ppmm)))
        dev = []
        for row in s_:
            hit = np.nan
            for k in range(len(offs) - 1, run, -1):  # outside -> inside
                if row[k] < 0.5 <= row[k - 1] and np.all(row[k - run:k] >= 0.5):
                    frac = (0.5 - row[k]) / max(1e-6, row[k - 1] - row[k])
                    hit = (offs[k] - frac) / ppmm
                    break
            dev.append(hit if abs(hit) <= BEND_REACH_MM else np.nan)
        out[side] = (t, np.array(dev))
    return out


def edge_bend(bgr: np.ndarray, rect, ppmm: float) -> dict:
    """How far the card's real cut edge strays from the straight cut guide, per side.

    The warp maps the four corners onto a perfect 63 x 88 mm rectangle, and
    the guides are straight lines on it -- both assume the card lay flat. A
    card bowed in its sleeve, or curled, doesn't: lifted toward the camera,
    part of an edge lands outside where a straight line through the corners
    puts it, and no straightening can fix that (it keeps straight lines
    straight). So each side's real edge is read along its length
    (_edge_readings) and compared with the guide.

    A bowed or tilted edge is a smooth curve; a glint, a speck or a sleeve
    crease is one reading off on its own. So a parabola is fitted and
    readings far off it dropped, and a side is only judged when most of its
    readings sit on that curve. Returns {crop side: mm} -- the furthest the
    curve wanders from its own middle along the side -- with None for a side that couldn't be read
    or whose readings don't settle on a curve. Sides are
    named in the warped crop's own orientation, before any quarter turn.
    """
    out = {}
    for side, got in _edge_readings(bgr, rect, ppmm).items():
        if got is None:
            out[side] = None
            continue
        tt, dev = got
        ok = ~np.isnan(dev)
        tt, dev = tt[ok], dev[ok]
        keep = np.ones(len(dev), bool)
        for _ in range(3):
            if keep.sum() < BEND_MIN_SHARE * BEND_PROFILES:
                break
            coef = np.polyfit(tt[keep], dev[keep], 2)
            keep = np.abs(dev - np.polyval(coef, tt)) <= BEND_STRAY_MM
        # A real bend or tilt is smooth, so nearly every reading sits on the
        # curve. Readings that jump between two lines (an edge and its
        # shadow's rim, say) leave many off it: that side can't be judged,
        # and gets no warning rather than a false one.
        if keep.sum() < BEND_MIN_SHARE * BEND_PROFILES:
            out[side] = None
            continue
        coef = np.polyfit(tt[keep], dev[keep], 2)
        curve = np.polyval(coef, np.linspace(tt[keep].min(), tt[keep].max(), 50))
        # How much the edge wanders along its length, not where it sits on
        # average: a steady offset is a shadow's even width (the corner fit
        # already placed the guide past it), and only a change along the
        # side -- a bow or a tilt -- is something a straight guide can't follow.
        out[side] = round(float(np.abs(curve - np.median(curve)).max()), 3)
    return out


def bent_sides(card: dict) -> dict:
    """{upright side: mm} for the sides whose real edge strays past BEND_WARN_MM
    from its guide, mapped through the card's quarter turns."""
    bend = ((card.get("localization") or {}).get("edgeBendMm")) or {}
    out = {}
    for side, mm in bend.items():
        if mm is None or mm < BEND_WARN_MM:
            continue
        for _ in range((card.get("quarterTurns") or 0) % 4):
            side = CCW_TURN[side]
        out[side] = mm
    return out


_CACHE: dict[str, dict] = {}  # path -> {"crop": pre-rotation PIL image, "bg": colour, "ppmm": float}


def get_cached(path: str) -> dict | None:
    """The pre-rotation crop, background colour, and scale for re-rendering or re-rotating."""
    return _CACHE.get(os.path.abspath(path))


LOCATED_ASPECT_TOL = 0.035  # a 63x88 card; a toploader (~76x101) reads ~0.047
FALLBACK_ASPECT_TOL = 0.08  # past this, find_card_quad's outline is neither card nor holder
FRAME_SEARCH_MM = (0.7, 6.0)  # how far in from the cut edge a printed frame can sit
FRAME_MIN_SUPPORT = 0.55      # fraction of a side's profiles that must agree on the line


def frame_line(rgb: np.ndarray, cut: dict, side: str, ppmm: float) -> float | None:
    """The printed frame on one side of an upright, rectified card crop.

    Once the photo has been warped from the refined cut edge, the frame is an
    exactly straight, axis-aligned line a few mm inside it -- the first
    strong step from border to artwork. The same vote used for the cut edge
    finds it: every colour step on every profile counts, and of the lines
    most of the side agrees on, the one nearest the cut edge wins -- unless
    a line further in is much stronger (prefer_strong), because on a
    borderless card a thin rim just inside the cut edge runs the whole side
    too. Text and art that happen to cross a profile don't line up along the
    whole side; the frame does. Returns a position in crop pixels, or None
    if no line is backed by enough of the side.
    """
    lab = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32), (0, 0), 0.8)
    x0, x1, y0, y1 = cut["left"], cut["right"], cut["top"], cut["bottom"]
    if side == "left":
        p0, p1, normal = np.array([x0, y0]), np.array([x0, y1]), np.array([-1.0, 0.0])
    elif side == "right":
        p0, p1, normal = np.array([x1, y0]), np.array([x1, y1]), np.array([1.0, 0.0])
    elif side == "top":
        p0, p1, normal = np.array([x0, y0]), np.array([x1, y0]), np.array([0.0, -1.0])
    else:
        p0, p1, normal = np.array([x0, y1]), np.array([x1, y1]), np.array([0.0, 1.0])
    d = p1 - p0
    length = float(np.linalg.norm(d))
    tangent = d / length
    box = max(2, int(round(0.25 * ppmm)))
    lo, hi = FRAME_SEARCH_MM
    # profiles run from deep inside the card out to just inside the cut edge;
    # "outermost" in the vote is then the line closest to the cut edge
    inward = int(round(hi * ppmm)) + box
    outward = -int(round(lo * ppmm)) + box
    n = REFINE_PROFILES
    t = np.linspace(0.12, 0.88, n)
    centres = p0[None] + t[:, None] * d[None]
    prof = _sample_profiles(lab, centres, normal, tangent, inward, outward)
    g = _box_step(prof, box)
    # The line nearest the cut edge is kept only if it has at least this share
    # of the strongest line's strength: on a borderless card a thin light rim
    # just inside the cut edge runs the whole side at about a third of the
    # frame's strength, and would otherwise win.
    pts = _outermost_line(g, t, inward, tol=max(0.8, 0.06 * ppmm), prof=None,
                          max_tilt=max(2.0, 0.004 * length), blur=box + 1.0,
                          prefer_strong=0.6)
    if len(pts) < FRAME_MIN_SUPPORT * n:
        return None
    off = float(np.median([o for _, o in pts]))  # negative: inside the cut edge
    depth_mm = -off / ppmm
    if not (lo <= depth_mm <= hi):
        return None
    pos = {"left": x0, "top": y0}.get(side)
    return pos - off if pos is not None else {"right": x1, "bottom": y1}[side] + off


def _fill_frame_sides(crop: Image.Image, result: dict, ppmm: float) -> None:
    """Fill frame sides detect.py's colour tracer left empty, in place."""
    frame = dict(result.get("frame") or {s: None for s in detect.SIDES})
    missing = [s for s in detect.SIDES if frame.get(s) is None]
    if not missing:
        return
    upright = crop
    for _ in range(result.get("quarterTurns", 0) % 4):
        upright = upright.transpose(Image.ROTATE_90)
    if abs(result.get("skewDeg", 0.0)) > 0.01:
        upright = upright.rotate(result["skewDeg"], resample=Image.BICUBIC, fillcolor=(255, 255, 255))
    rgb = np.asarray(upright.convert("RGB"))
    filled = []
    for side in missing:
        pos = frame_line(rgb, result["cut"], side, ppmm)
        if pos is not None:
            frame[side] = round(float(pos), 2)
            filled.append(side)
            (result.get("frameGuess") or {}).pop(side, None)
    if not filled:
        return
    result["frame"] = frame
    result["frameFromLineFit"] = filled
    flags = result["flags"]
    for f in ("no-print-frame-found",):
        if f in flags:
            flags.remove(f)
    if all(frame[s] is not None for s in detect.SIDES) and "frame-only-partly-found" in flags:
        flags.remove("frame-only-partly-found")
    flags.append("frame-sides-from-photo-line-fit")


def _analyse_located(path: str, bgr: np.ndarray, located: dict, progress=None) -> dict:
    """Measure a card whose cut edge locate_card has already pinned down.

    The four refined corners are the cut edge, measured on the full photo to
    a fraction of a pixel -- better than any colour search on the warped copy
    can re-derive it, especially against a background close to the border
    colour (silver on grey) or with a shadow along one side. So the warp maps
    those corners exactly onto a 63x88 mm rectangle, detect.py is told that
    rectangle is the cut edge, and only the printed frame is searched for.
    """
    if progress:
        progress("correcting the camera angle")
    fill = _sample_background(bgr)
    margin = 6.0
    warped, ppmm, known_rect, _ = warp_card(bgr, located["quad"], margin_mm=margin, fill=fill)
    rgb = cv2.cvtColor(warped, cv2.COLOR_BGR2RGB)
    crop = Image.fromarray(rgb)
    base_w, base_h = crop.size
    bg = _sample_background(warped, patch=int(margin * ppmm * 0.8))
    _CACHE.clear()
    _CACHE[os.path.abspath(path)] = {"crop": crop, "bg": bg, "ppmm": ppmm,
                                      "knownRectMarginMm": margin, "refineKnownRect": False}
    result = detect._analyse_crop(crop, ppmm, quarter_turns=None, upright_prior=True, bg=bg, lenient=True,
                                   known_rect=known_rect, refine_known_rect=False,
                                   progress=progress)
    if result.get("complete"):
        _fill_frame_sides(crop, result, ppmm)
    if result.get("frame"):
        result["measurement"] = detect.measure(result["cut"], result["frame"], ppmm)
    localization = {k: located[k] for k in ("source", "score", "areaFrac", "keystone", "aspectErr")}
    localization["edgeFit"] = located["edgeFit"]
    localization["edgeBendMm"] = edge_bend(warped, known_rect, ppmm)
    result.update({
        "index": 0, "box": [0, 0, base_w, base_h], "cropBox": [0, 0, base_w, base_h],
        "dpi": None, "photo": True, "localization": localization,
    })
    return result


def analyse_photo(path: str, progress=None) -> dict:
    """The photo-mode equivalent of detect.analyse_sheet, for a single card."""
    if progress:
        progress("reading the photo and finding the card in it")
    bgr = cv2.imread(path)
    if bgr is None:
        return {"error": f"could not read {path} as an image"}

    located = locate_card(bgr)
    if located["quad"] is not None and located["aspectErr"] <= LOCATED_ASPECT_TOL:
        return _analyse_located(path, bgr, located, progress)

    # Fall back to the original single-contour finder: an image cropped tight
    # to the card with no background at all, or an outline whose proportions
    # say toploader rather than card (handled below by looking inside it).
    found = find_card_quad(bgr)
    if found["quad"] is None:
        return {"error": found["reason"]}

    # The single-contour finder takes the largest four-cornered outline it
    # sees, card-shaped or not -- on a patterned mat that can be a skewed box
    # cutting across the card. Warping that onto an upright rectangle doesn't
    # straighten the card, it tilts it, and the keystone it reports is the
    # bad box's, not the camera's. A toploader or sleeve reads ~5% off a
    # card's proportions; anything well past that isn't the card or its
    # holder, so fall back to locate_card's outline if that one is close,
    # and otherwise say so rather than measure a tilted card.
    if not found.get("wholeImage") and found["aspectErr"] > FALLBACK_ASPECT_TOL:
        if located["quad"] is not None and located["aspectErr"] <= FALLBACK_ASPECT_TOL:
            found = {"quad": located["quad"], "areaFrac": located["areaFrac"],
                     "keystone": located["keystone"], "aspectErr": located["aspectErr"]}
        else:
            return {"error": "couldn't find the card's edges in this photo -- try a plainer "
                             "background, or a flatbed scan"}

    localization = {"areaFrac": found["areaFrac"], "keystone": found["keystone"],
                     "aspectErr": found["aspectErr"]}

    if found.get("wholeImage"):
        # No real background exists anywhere in this image, so a colour-vs-
        # background search has nothing to find -- go straight to trusting
        # the image's own bounds, refined the same precise way a toploader's
        # inner card edge is: a narrow-band scanline search, not colour
        # matching against a background that was never photographed.
        if progress:
            progress("no background margin found; trusting the image's own edges")
        warped, ppmm, known_rect, _ = warp_card(bgr, found["quad"], margin_mm=6.0)
        rgb = cv2.cvtColor(warped, cv2.COLOR_BGR2RGB)
        crop = Image.fromarray(rgb)
        base_w, base_h = crop.size
        bg = _sample_background(warped)
        _CACHE.clear()
        _CACHE[os.path.abspath(path)] = {"crop": crop, "bg": bg, "ppmm": ppmm, "knownRectMarginMm": 6.0}
        # This kind of image can have a real margin, even a very thin and
        # asymmetric one, on some sides and none at all on others -- trace_card
        # now only accepts a refined side when it fits confidently, and falls
        # back to the flat assumption per side otherwise, so a genuinely
        # margin-less side can't be dragged off by internal print detail or
        # compression noise the way an all-or-nothing toggle would allow.
        result = detect._analyse_crop(crop, ppmm, quarter_turns=None, upright_prior=True, bg=bg, lenient=True,
                                       known_rect=known_rect, progress=progress)
        result["flags"].append("photo-had-no-background-margin")
        if result.get("frame"):
            result["measurement"] = detect.measure(result["cut"], result["frame"], ppmm)
        result.update({
            "index": 0, "box": [0, 0, base_w, base_h], "cropBox": [0, 0, base_w, base_h],
            "dpi": None, "photo": True, "localization": localization,
        })
        return result

    if progress:
        progress("correcting the camera angle")
    bg = _sample_background(bgr)
    warped, ppmm, _, matrix1 = warp_card(bgr, found["quad"])
    rgb = cv2.cvtColor(warped, cv2.COLOR_BGR2RGB)
    crop = Image.fromarray(rgb)
    base_w, base_h = crop.size
    _CACHE.clear()  # one photo at a time, same spirit as detect.get_sheet's cache
    _CACHE[os.path.abspath(path)] = {"crop": crop, "bg": bg, "ppmm": ppmm, "knownRectMarginMm": None}

    # warp_card keeps whichever orientation the card had in-frame (portrait or
    # landscape); let _analyse_crop auto-detect and turn it upright, same as a scan.
    # lenient=True lets a real edge fit survive glare on individual scanlines,
    # rather than giving up whenever any single scanline shows no margin.
    result = detect._analyse_crop(crop, ppmm, quarter_turns=None, upright_prior=True, bg=bg, lenient=True,
                                   extra_depths=TOPLOADER_DEPTHS_MM, progress=progress)

    if "outer-trace-may-be-a-sleeve" in result.get("flags", []):
        if progress:
            progress("outer trace looks oversized, looking for the card inside it")
        inner = find_inner_quad(warped)
        if inner is not None:
            # inner's corners were found in the *first* warp's pixel grid.
            # Warping from there again would compound two resamplings, each
            # with its own small geometric error -- enough, on a hard photo,
            # to tilt the result by a degree or more. Mapping back through the
            # first warp's own homography and correcting straight from the
            # original photo keeps this to one resampling, one source of truth.
            inner_orig = cv2.perspectiveTransform(
                inner.reshape(-1, 1, 2).astype(np.float64), np.linalg.inv(matrix1)
            ).reshape(-1, 2)
            # the margin around this tighter crop is toploader interior/plastic,
            # not the original photo's background -- sample it fresh, from the
            # new crop's own corners, not the outer crop's. And when a toploader
            # sits nearly flush against the card, that margin can be too thin for
            # any colour search to use -- known_rect trusts this contour's own
            # geometry for the cut edge instead of re-deriving it, and only
            # searches for the frame inside it.
            warped2, ppmm2, known_rect2, _ = warp_card(bgr, inner_orig, margin_mm=6.0)
            bg2 = _sample_background(warped2)
            rgb2 = cv2.cvtColor(warped2, cv2.COLOR_BGR2RGB)
            crop2 = Image.fromarray(rgb2)
            refined = detect._analyse_crop(crop2, ppmm2, quarter_turns=0, bg=bg2,
                                            lenient=True, known_rect=known_rect2,
                                            progress=progress)
            refined["refinedFromOversizedTrace"] = True
            result, ppmm = refined, ppmm2
            base_w, base_h = crop2.size
            _CACHE[os.path.abspath(path)] = {"crop": crop2, "bg": bg2, "ppmm": ppmm2,
                                              "knownRectMarginMm": 6.0}

    if result.get("frame"):
        result["measurement"] = detect.measure(result["cut"], result["frame"], ppmm)
    result.update({
        "index": 0, "box": [0, 0, base_w, base_h], "cropBox": [0, 0, base_w, base_h],
        "dpi": None, "photo": True, "localization": localization,
    })
    return result


if __name__ == "__main__":
    import json
    import sys

    r = analyse_photo(sys.argv[1])
    print(json.dumps({k: v for k, v in r.items() if k not in ("corners", "edgeWhitening")},
                      indent=1))

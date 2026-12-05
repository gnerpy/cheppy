"""Jobs: one upload, measured in a worker process, kept on disk for a while.

Hosted, the bench serves many people at once with no accounts. Each upload
becomes a job folder named by a random id -- the id is the only key to it, and
nothing lists jobs -- holding:

    meta.json       when it was made, file name, size, who uploaded it
    original.<ext>  the upload itself
    status.json     queued / running / done / error
    stage.txt       what the worker is doing right now (written by the worker)
    analysis.json   the measurement, same shape as /api/analyse
    bases.json      what re-measuring a card needs besides its pixels
    base-<i>.png    each card's pre-rotation crop, lossless, for re-measuring
    view-<i>.jpg    each card upright and deskewed, for showing it

Detection runs in a pool of worker *processes*, not threads: it is mostly
NumPy and OpenCV, and separate processes are what actually use every core.
Each job reserves an estimate of its memory (pixels x BYTES_PER_PIXEL) from a
budget before it starts, so a few big scans can't run the server out of
memory -- they wait for room instead, while phone photos, which are cheap,
run side by side.

The worker functions at the top run in the worker processes and import the
heavy modules themselves; the JobManager at the bottom runs in the web server.
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import multiprocessing as mp
import os
import re
import secrets
import shutil
import threading
import time

from PIL import Image

JOB_ID = re.compile(r"^[A-Za-z0-9_-]{22}$")
# Measured 2026-12-01: a 6 MP phone photo peaked ~230 MB, a 62 MP sheet ~1.25 GB,
# a 58 MP single-card scan ~1.85 GB -- roughly 20-37 bytes a pixel.
BYTES_PER_PIXEL = 35
WORKER_BASE_BYTES = 150 * 1024 * 1024  # a worker with NumPy/OpenCV loaded, before any image
VIEW_MAX_WIDTH = 2400                   # the largest /cards/<i>.jpg ever serves

# Photo-quality warnings. They never block a measurement; they say how far to trust it.
ULTRA_WIDE_35MM = 18        # 35 mm-equivalent focal length below this is an ultra-wide lens
STEEP_ANGLE_KEYSTONE = 0.10  # near edge >10% longer than the far one: roughly 15-20 degrees off square


def new_id() -> str:
    return secrets.token_urlsafe(16)  # 22 characters, 128 bits


class JobError(Exception):
    """A job that can't be measured, with a message fit to show the person."""


# -- shared by the worker and the local server --------------------------------

def looks_like_scan(path: str) -> bool:
    """Mostly-blank, near-white background -- a flatbed scan, not a desk or table.

    A real phone photo's background is essentially never this uniformly
    white, even a plain sheet of paper under room light. Cheap on purpose:
    a coarse resize and the same neutral-and-bright test used everywhere
    else in detect.py for platen.
    """
    import numpy as np
    import detect
    try:
        sheet = detect.get_sheet(path)
        small = np.asarray(sheet.image.resize((400, max(1, round(400 * sheet.h / sheet.w)))))
        return float(detect._white_mask(small).mean()) > 0.35
    except Exception:
        return False


def remeasure(base: Image.Image, info: dict, card: dict, index: int, turns: int) -> dict:
    """Measure one card again from its pre-rotation crop with `turns` absolute
    quarter turns. `info` is a photo's cached settings (bg, ppmm, known-rect
    margin) or a sheet card's scale; `card` is the card as it stands."""
    import numpy as np
    import detect
    import photo
    turns %= 4
    ppmm = info["ppmm"]
    if info["kind"] == "photo":
        margin_mm = info.get("knownRectMarginMm")
        refine = info.get("refineKnownRect", True)
        w0, h0 = base.size
        # a quarter turn swaps width and height; known_rect is orientation-specific,
        # so it has to be recomputed for the post-rotation size, not reused as-is.
        post_w, post_h = (h0, w0) if turns % 2 else (w0, h0)
        known_rect = (photo.known_rect_for_size(post_w, post_h, ppmm, margin_mm)
                      if margin_mm is not None else None)
        fresh = detect._analyse_crop(base, ppmm, quarter_turns=turns,
                                      bg=np.asarray(info["bg"], dtype=np.float64), lenient=True,
                                      extra_depths=() if known_rect else photo.TOPLOADER_DEPTHS_MM,
                                      known_rect=known_rect, refine_known_rect=refine)
        if known_rect and refine:
            fresh["refinedFromOversizedTrace"] = True
        if not refine and fresh.get("complete"):
            photo._fill_frame_sides(base, fresh, ppmm)
        # box/cropBox describe a region of the pre-rotation crop, which rendering
        # crops before applying quarterTurns -- so they stay in that space.
        fresh.update({"index": index, "box": [0, 0, w0, h0], "cropBox": [0, 0, w0, h0],
                      "dpi": None, "photo": True, "localization": card.get("localization")})
    else:
        # the same as detect.analyse_card, from the card's own crop of the sheet
        fresh = detect._analyse_crop(base, ppmm, turns, off_sheet=None)
        fresh.update({"index": index, "box": card["box"], "cropBox": card["cropBox"],
                      "dpi": info.get("dpi")})
    if fresh.get("frame"):
        fresh["measurement"] = detect.measure(fresh["cut"], fresh["frame"], ppmm)
    return fresh


def render(base: Image.Image, card: dict) -> Image.Image:
    """A card upright and deskewed, from its pre-rotation crop."""
    crop = base
    for _ in range(card["quarterTurns"] % 4):
        crop = crop.transpose(Image.ROTATE_90)
    if abs(card["skewDeg"]) > 0.01:
        crop = crop.rotate(card["skewDeg"], resample=Image.BICUBIC, fillcolor=(255, 255, 255))
    return crop


# -- worker side: runs in a separate process ----------------------------------

def _write_json(path: str, data) -> None:
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, default=_plain)
    os.replace(tmp, path)


def _plain(value):
    """NumPy scalars and arrays that slip into a result, as plain JSON."""
    if hasattr(value, "tolist"):
        return value.tolist()
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


def _read_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def _save_view(job_dir: str, index: int, base: Image.Image, card: dict) -> None:
    view = render(base, card)
    if view.size[0] > VIEW_MAX_WIDTH:
        view = view.resize((VIEW_MAX_WIDTH, max(1, round(view.size[1] * VIEW_MAX_WIDTH / view.size[0]))),
                           Image.LANCZOS)
    tmp = os.path.join(job_dir, f".view-{index}.jpg")
    view.convert("RGB").save(tmp, "JPEG", quality=92)
    os.replace(tmp, os.path.join(job_dir, f"view-{index}.jpg"))


def photo_warnings(original: str, data: dict, is_scan: bool) -> list[dict]:
    """What about how the photo was taken might throw the ratio off.

    photo.py undoes camera angle exactly (a homography), but not lens
    curvature, so an ultra-wide lens is the one to warn about hardest. Nor
    can it flatten a card that bowed (card-not-flat): straight guides can't
    follow a curved edge."""
    if is_scan:
        return []
    found = []
    try:
        exif = Image.open(original).getexif().get_ifd(0x8769)  # the Exif sub-IFD
        f35 = exif.get(0xA405)                                  # FocalLengthIn35mmFilm
        lens = str(exif.get(0xA434) or "")                      # LensModel
    except Exception:
        f35, lens = None, ""
    lens_l = lens.lower()
    if (isinstance(f35, (int, float)) and 0 < f35 < ULTRA_WIDE_35MM) \
            or "ultra wide" in lens_l or "ultrawide" in lens_l or "ultra-wide" in lens_l:
        found.append({"code": "ultra-wide-lens",
                      "message": "Taken with the 0.5× lens; edges may bend. Retake at 1× or 2×.",
                      "focal35mm": f35, "lens": lens or None})
    import photo
    for card in data.get("cards", []):
        keystone = (card.get("localization") or {}).get("keystone")
        if isinstance(keystone, (int, float)) and keystone > STEEP_ANGLE_KEYSTONE:
            found.append({"code": "steep-angle", "card": card.get("index"),
                          "message": "Shot at a steep angle; the far edge is blurrier. "
                                     "Retake more square-on.",
                          "keystone": keystone})
        bent = photo.bent_sides(card)
        if bent:
            found.append({"code": "card-not-flat", "card": card.get("index"),
                          "message": not_flat_message(bent), "sides": bent})
    return found


def not_flat_message(bent: dict) -> str:
    """The warning for sides whose real edge bows away from its straight guide."""
    names = sorted(bent, key=lambda s: -bent[s])
    which = names[0] if len(names) == 1 else " and ".join(names)
    edge = "edge isn't" if len(names) == 1 else "edges aren't"
    return (f"The {which} {edge} straight (up to {max(bent.values()):.1f} mm), so the card "
            f"may not be lying flat; a sleeve can bow it. Retake it flat for a firm number.")


def analyse_job(job_dir: str, original: str) -> dict:
    """Measure a job's upload and write everything later requests need."""
    import detect
    import photo
    stage_path = os.path.join(job_dir, "stage.txt")

    def report(label: str) -> None:
        with open(stage_path, "w", encoding="utf-8") as fh:
            fh.write(label)

    def as_scan():
        data = detect.analyse_sheet(original, progress=report)
        # A "card" whose cut edge wasn't traced on any side is the scan reader
        # taking the whole picture for one card (a phone photo whose card the
        # photo path couldn't find lands here as the fallback). Measuring it
        # would hand back a finished job with nothing real in it, so drop it
        # and let the photo path's own explanation reach the person.
        data["cards"] = [c for c in data["cards"]
                         if any(v is not None for v in (c.get("cut") or {}).values())]
        if not data["cards"]:
            raise JobError("no cards found on the scan")
        sheet = detect.get_sheet(original)
        bases = []
        for card in data["cards"]:
            base = sheet.image.crop(tuple(card["cropBox"]))
            base.save(os.path.join(job_dir, f"base-{card['index']}.png"), "PNG", compress_level=1)
            bases.append({"kind": "sheet", "ppmm": sheet.px_per_mm, "dpi": sheet.dpi})
        detect._CACHE.clear()  # the whole sheet isn't needed past this point
        return data, bases

    def as_photo():
        card = photo.analyse_photo(original, progress=report)
        if "error" in card:
            if card["error"].startswith("no card-shaped outline"):
                raise JobError("Couldn’t find the card in this photo. Try a plain background, "
                               "fingers off the card, and a steady hand.")
            raise JobError(card["error"])
        cached = photo.get_cached(original)
        cached["crop"].save(os.path.join(job_dir, "base-0.png"), "PNG", compress_level=1)
        bases = [{"kind": "photo", "ppmm": cached["ppmm"],
                  "bg": [float(v) for v in cached["bg"]],
                  "knownRectMarginMm": cached.get("knownRectMarginMm"),
                  "refineKnownRect": cached.get("refineKnownRect", True)}]
        return {"sheet": {"dpi": None}, "cards": [card]}, bases

    try:
        report("reading the picture")
        # The white-background test is a good first guess, not a sure one: a scan
        # packed edge to edge with cards (samples/sheet-4-cards.jpg) shows little
        # white. So if the first way finds no card, try the other before giving up.
        is_scan = looks_like_scan(original)
        attempts = [(True, as_scan), (False, as_photo)]
        if not is_scan:
            attempts.reverse()
        first_error = None
        for kind_is_scan, attempt in attempts:
            try:
                data, bases = attempt()
                is_scan = kind_is_scan
                break
            except Exception as exc:
                # keep the first explanation fit to show the person
                if first_error is None or (isinstance(exc, JobError)
                                           and not isinstance(first_error, JobError)):
                    first_error = exc
                detect._CACHE.clear()
                photo._CACHE.clear()
        else:
            raise first_error
        report("preparing the card images")
        for card, info in zip(data["cards"], bases):
            with Image.open(os.path.join(job_dir, f"base-{card['index']}.png")) as base:
                _save_view(job_dir, card["index"], base.convert("RGB"), card)
        # never hand a visitor the server's own file paths
        meta = _read_json(os.path.join(job_dir, "meta.json"), {})
        data["sheet"] = {**{k: v for k, v in data["sheet"].items() if k != "path"},
                         "name": meta.get("name") or os.path.basename(original),
                         "kind": "scan" if is_scan else "photo"}
        data["warnings"] = photo_warnings(original, data, is_scan)
        _write_json(os.path.join(job_dir, "bases.json"), bases)
        _write_json(os.path.join(job_dir, "analysis.json"), data)
        return {"cards": len(data["cards"])}
    finally:
        detect._CACHE.clear()
        photo._CACHE.clear()


def rotate_job(job_dir: str, index: int, turns: int) -> dict:
    """Re-measure one card of a finished job in a new orientation."""
    analysis_path = os.path.join(job_dir, "analysis.json")
    data = _read_json(analysis_path)
    bases = _read_json(os.path.join(job_dir, "bases.json"))
    if not data or not bases or not 0 <= index < len(data["cards"]):
        raise JobError("that card isn't in this job")
    with Image.open(os.path.join(job_dir, f"base-{index}.png")) as im:
        base = im.convert("RGB")
    fresh = remeasure(base, bases[index], data["cards"][index], index, turns)
    data["cards"][index] = fresh
    _save_view(job_dir, index, base, fresh)
    _write_json(analysis_path, data)
    return fresh


# -- server side ---------------------------------------------------------------

def _memory_bytes() -> int:
    """RAM this process may use: a container's limit if it has one, else the machine's."""
    try:
        with open("/sys/fs/cgroup/memory.max") as fh:  # cgroup v2 (Docker today)
            value = fh.read().strip()
        if value != "max":
            return int(value)
    except (OSError, ValueError):
        pass
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):
        return 4 * 1024 ** 3  # Windows, at home: assume a modest machine


def _cpu_count() -> int:
    """Cores this process may use: a container's CPU quota if it has one."""
    try:
        cores = len(os.sched_getaffinity(0))
    except AttributeError:
        cores = os.cpu_count() or 2
    try:
        with open("/sys/fs/cgroup/cpu.max") as fh:  # "400000 100000" = 4 CPUs; "max ..." = none
            quota, period = fh.read().split()[:2]
        if quota != "max":
            cores = min(cores, max(1, int(int(quota) / int(period))))
    except (OSError, ValueError):
        pass
    return cores


class JobManager:
    """Job folders, the worker pool and the memory budget, in the web server."""

    def __init__(self, root: str, ttl_hours: float = 24, workers: int | None = None,
                 budget_bytes: int | None = None):
        self.root = root
        self.ttl = ttl_hours * 3600
        self.workers = workers or min(8, _cpu_count())
        self.budget = budget_bytes or int(_memory_bytes() * 0.75)
        self._free = self.budget
        self._cond = threading.Condition()
        self._waiting: set[str] = set()   # job ids (or rotations) waiting for memory
        self._active: set[str] = set()    # job ids queued or running in this process
        self._rotating: dict[str, threading.Lock] = {}
        self._pool: cf.ProcessPoolExecutor | None = None
        self._lock = threading.Lock()
        os.makedirs(root, exist_ok=True)
        threading.Thread(target=self._sweep_forever, daemon=True, name="job-sweeper").start()

    # pool and budget ----------------------------------------------------------

    def _executor(self) -> cf.ProcessPoolExecutor:
        with self._lock:
            if self._pool is None:
                # spawn, not fork: forking a threaded web server is unsafe. A worker
                # is replaced after a few jobs so no long-lived process creeps upward.
                self._pool = cf.ProcessPoolExecutor(
                    max_workers=self.workers, mp_context=mp.get_context("spawn"),
                    max_tasks_per_child=10)
            return self._pool

    def estimate(self, pixels: int) -> int:
        return WORKER_BASE_BYTES + pixels * BYTES_PER_PIXEL

    def _run(self, tag: str, need: int, fn, *args):
        """Wait until `need` bytes fit in the budget, run fn in a worker, give them back.
        A job bigger than the whole budget still runs -- alone, when nothing else is."""
        need = min(need, self.budget)
        with self._cond:
            self._waiting.add(tag)
            try:
                while need > self._free:
                    self._cond.wait()
            finally:
                self._waiting.discard(tag)
            self._free -= need
        try:
            return self._executor().submit(fn, *args).result()
        finally:
            with self._cond:
                self._free += need
                self._cond.notify_all()

    def waiting_count(self) -> int:
        with self._cond:
            return len(self._waiting)

    # job folders --------------------------------------------------------------

    def path(self, job_id: str) -> str | None:
        """The folder for a well-formed id that exists, else None."""
        if not JOB_ID.match(job_id or ""):
            return None
        folder = os.path.join(self.root, job_id)
        return folder if os.path.isdir(folder) else None

    def create(self, name: str, owner: bool) -> tuple[str, str]:
        job_id = new_id()
        folder = os.path.join(self.root, job_id)
        os.makedirs(folder)
        _write_json(os.path.join(folder, "meta.json"),
                    {"created": time.time(), "name": name, "owner": owner})
        return job_id, folder

    def update_meta(self, folder: str, **values) -> None:
        path = os.path.join(folder, "meta.json")
        _write_json(path, {**_read_json(path, {}), **values})

    def original(self, folder: str) -> str | None:
        return next((os.path.join(folder, f) for f in os.listdir(folder)
                     if f.startswith("original.")), None)

    def _set_status(self, folder: str, **status) -> None:
        _write_json(os.path.join(folder, "status.json"), {**status, "updated": time.time()})

    def start(self, job_id: str, pixels: int) -> None:
        """Queue a job's analysis in the background."""
        folder = os.path.join(self.root, job_id)
        with self._lock:
            if job_id in self._active:
                return
            self._active.add(job_id)
        self._set_status(folder, state="queued")

        def go():
            try:
                original = self.original(folder)
                need = self.estimate(pixels)
                with self._cond:
                    room = need <= self._free
                if room:
                    self._set_status(folder, state="running")
                result = self._run(job_id, need, _analyse_entry, folder, original)
                self._set_status(folder, state="done", **result)
            except JobError as exc:
                self._set_status(folder, state="error", error=str(exc))
            except Exception as exc:  # a crash in detection, a killed worker...
                print(f"[job] {job_id} failed: {type(exc).__name__}: {exc}", flush=True)
                self._set_status(folder, state="error",
                                 error="Something went wrong measuring this picture.")
            finally:
                with self._lock:
                    self._active.discard(job_id)

        threading.Thread(target=go, daemon=True, name=f"job-{job_id[:6]}").start()

    def status(self, job_id: str) -> dict | None:
        folder = self.path(job_id)
        if not folder:
            return None
        status = _read_json(os.path.join(folder, "status.json"), {"state": "queued"})
        with self._lock:
            active = job_id in self._active
        if status["state"] in ("queued", "running"):
            if not active:
                # the server restarted while this job was waiting or running: start it again
                pixels = _read_json(os.path.join(folder, "meta.json"), {}).get("pixels", 0)
                self.start(job_id, pixels)
                status = {"state": "queued"}
            else:
                with self._cond:
                    waiting = job_id in self._waiting
                status["state"] = "waiting" if waiting else "running"
                try:
                    with open(os.path.join(folder, "stage.txt"), encoding="utf-8") as fh:
                        status["stage"] = fh.read()
                except OSError:
                    pass
        if status["state"] == "done":
            status["analysis"] = _read_json(os.path.join(folder, "analysis.json"))
        return status

    def rotate(self, job_id: str, index: int, turns: int) -> dict:
        folder = self.path(job_id)
        if not folder:
            raise JobError("that job has expired or doesn't exist")
        try:
            with Image.open(os.path.join(folder, f"base-{index}.png")) as im:
                pixels = im.size[0] * im.size[1]
        except OSError:
            raise JobError("that card isn't in this job")
        # rotate_job rewrites analysis.json, so two rotations of one job run in turn
        with self._lock:
            job_lock = self._rotating.setdefault(job_id, threading.Lock())
        with job_lock:
            return self._run(f"{job_id}:rotate:{index}", self.estimate(pixels) // 2,
                             _rotate_entry, folder, index, turns)

    def delete(self, job_id: str) -> bool:
        folder = self.path(job_id)
        if not folder:
            return False
        with self._lock:
            if job_id in self._active:
                return False  # let it finish; the sweeper or a later delete gets it
        shutil.rmtree(folder, ignore_errors=True)
        return True

    def _sweep_forever(self) -> None:
        while True:
            try:
                self.sweep()
            except Exception as exc:
                print(f"[job] sweep failed: {exc}", flush=True)
            time.sleep(600)

    def sweep(self) -> int:
        """Delete jobs older than the TTL. Returns how many went."""
        cutoff, gone = time.time() - self.ttl, 0
        for job_id in os.listdir(self.root):
            folder = os.path.join(self.root, job_id)
            if not JOB_ID.match(job_id) or not os.path.isdir(folder):
                continue
            with self._lock:
                if job_id in self._active:
                    continue
            created = _read_json(os.path.join(folder, "meta.json"), {}).get("created")
            if created is None:
                created = os.path.getmtime(folder)
            if created < cutoff:
                shutil.rmtree(folder, ignore_errors=True)
                with self._lock:
                    self._rotating.pop(job_id, None)
                gone += 1
        return gone


# Entry points the pool pickles by name. JobError has to cross the process
# boundary as itself, so the person sees its message rather than a generic one.
def _analyse_entry(folder: str, original: str) -> dict:
    return analyse_job(folder, original)


def _rotate_entry(folder: str, index: int, turns: int) -> dict:
    return rotate_job(folder, index, turns)

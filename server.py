"""Web service for the centering bench.

Locally it runs on this machine only and reads scans straight from disk:

    centering-bench\\.venv\\Scripts\\python.exe centering-bench\\server.py

Hosted (see the Dockerfile and README), BENCH_DATA points at a persistent
folder that holds everything the bench reads and writes. Anyone can measure a
picture through the job endpoints (/api/jobs, see jobs.py), with limits on
size and rate; the owner signs in once at /owner with BENCH_OWNER_KEY to lift
the limits, feed the tuning data, and use the server-side Library.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
import statistics
import sys
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime

from flask import Flask, jsonify, redirect, request, send_file, send_from_directory
from PIL import Image, ImageOps
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

import detect
import jobs
import photo

PORT = int(os.environ.get("BENCH_PORT", "8787"))
HERE = os.path.dirname(os.path.abspath(__file__))
# Hosted, everything the bench writes lives under one folder on a persistent
# disk, and "scans" is a folder inside it you copy scans into, instead of the
# folder above the code. Unset, nothing changes from running it at home.
DATA = os.path.abspath(os.environ["BENCH_DATA"]) if os.environ.get("BENCH_DATA") else None
_BASE = DATA or HERE
SCANS = os.path.abspath(os.environ.get(
    "BENCH_SCANS", os.path.join(DATA, "scans") if DATA else os.path.dirname(HERE)))
SAMPLES = os.path.join(HERE, "samples")     # ships with the repo, so a fresh
RESULTS = os.path.join(_BASE, "results")    # clone has something to open
UPLOADS = os.path.join(_BASE, "uploads")    # dropped in through the upload modal
HOSTED = DATA is not None
# The owner key lifts visitor limits, is the only way into tuning data, and
# opens the server-side Library. A hosted bench won't start without one.
OWNER_KEY = os.environ.get("BENCH_OWNER_KEY", "")
if HOSTED and not OWNER_KEY:
    raise SystemExit("BENCH_DATA is set (hosted mode) but BENCH_OWNER_KEY is not -- "
                     "set an owner key before putting the bench on a network.")
if HOSTED:
    os.makedirs(SCANS, exist_ok=True)
JOBS_DIR = os.path.join(_BASE, "jobs")


def _env_num(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


# Limits for visitors without the owner key. The owner (and anyone running the
# bench at home) gets the global 300 MB cap and no pixel or rate limit.
VISITOR_MAX_BYTES = int(_env_num("BENCH_VISITOR_MAX_MB", 20) * 1024 * 1024)
VISITOR_MAX_PIXELS = int(_env_num("BENCH_VISITOR_MAX_MP", 50) * 1_000_000)
VISITOR_JOBS_PER_HOUR = int(_env_num("BENCH_VISITOR_JOBS_PER_HOUR", 10))
MAX_WAITING_JOBS = int(_env_num("BENCH_MAX_WAITING", 20))  # past this, "busy, try again"
JOB_TTL_HOURS = _env_num("BENCH_JOB_TTL_HOURS", 24)
SUFFIXES = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp")

# What you did to each sheet -- guides, rotations, which cards are confirmed --
# one small JSON per sheet. Tracked by git like the CSVs, so the Library is the
# same on both machines. This is what tells the Scan inbox a sheet is finished.
STATE_DIR = os.path.join(RESULTS, "sheets")
# Thumbnails are cheap to rebuild and are images, so they stay out of git.
THUMBS = os.path.join(_BASE, ".thumbs")
CARD_THUMBS = os.path.join(THUMBS, "cards")

# Fine-tuning: every confirmed card appends a record here (see /api/calibration),
# and /api/tuning mines it for a better starting guess than these hardcoded
# numbers -- see calibrationRow() in static/index.html for what a record holds
# and why only some sides in it are usable evidence.
CALIBRATION_PATH = os.path.join(RESULTS, "calibration.jsonl")
FALLBACK_INSET_MM = {"full-art": 1.3, "no-frame": 2.4, "unreadable": 2.4, "bordered": 2.4}
MIN_TUNING_SAMPLES = 3   # below this, one odd correction could swing the guess too far
# A traced side corrected by more than this was a trace of the wrong thing --
# a sleeve, a shadow -- not a slightly-off trace of the right one, so it says
# nothing about how far off a good trace usually sits.
MAX_TRACE_MISS_MM = 1.0
MAX_TRACE_BIAS_MM = 0.4  # never let the learned shift move a trace further than this

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024  # a phone photo batch, not a mistake
if os.environ.get("BENCH_BEHIND_PROXY") == "1":
    # Behind Caddy: trust its X-Forwarded-For (for per-visitor limits) and
    # X-Forwarded-Proto (so the owner cookie is marked Secure). Only behind a
    # proxy -- otherwise anyone could claim any address.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
_analysis: dict[str, dict] = {}
_progress: dict[str, str] = {}
_jobs: jobs.JobManager | None = None
_jobs_lock = threading.Lock()


def _job_manager() -> jobs.JobManager:
    """Made on first use, so importing server.py (as a worker process does on
    Windows) never starts a pool or a sweeper thread."""
    global _jobs
    with _jobs_lock:
        if _jobs is None:
            _jobs = jobs.JobManager(JOBS_DIR, ttl_hours=JOB_TTL_HOURS)
        return _jobs


# -- the owner ----------------------------------------------------------------

OWNER_COOKIE = "bench_owner"


def _owner_token() -> str:
    # the cookie holds a keyed hash, never the key itself
    return hmac.new(OWNER_KEY.encode(), b"centering-bench-owner-v1", hashlib.sha256).hexdigest()


def _is_owner() -> bool:
    """At home there's only the owner. Hosted, it's whoever holds the cookie."""
    if not HOSTED:
        return True
    given = request.cookies.get(OWNER_COOKIE, "")
    return bool(given) and hmac.compare_digest(given, _owner_token())


# The server-side Library and the path-based measuring endpoints read and
# write one shared set of files, so hosted they belong to the owner alone.
# Visitors measure through /api/jobs and keep their Library in their browser.
_OWNER_ONLY = ("/api/inbox", "/api/thumb", "/api/sheet-state", "/api/dismiss",
               "/api/library", "/api/upload", "/api/progress", "/api/analyse",
               "/api/card.jpg", "/api/rotate", "/api/export")


@app.before_request
def _owner_only_routes():
    if HOSTED and request.path.startswith(_OWNER_ONLY) and not _is_owner():
        return jsonify({"error": "That part of the bench needs the owner key."}), 403
    return None


_OWNER_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Owner sign-in</title>
<style>body{{font:16px system-ui,sans-serif;background:#2a1f2b;color:#f4e9ef;display:grid;
place-items:center;min-height:100vh;margin:0}}form{{display:grid;gap:12px;width:min(320px,90vw)}}
input,button{{font:inherit;padding:10px 12px;border-radius:10px;border:1px solid #6b4a63;
background:#3a2838;color:inherit}}button{{background:#c86e95;color:#1d141c;border:0;cursor:pointer}}
p{{margin:0;color:#d9a7bd}}</style></head><body>
<form method="post" action="/owner"><h1 style="margin:0;font-size:22px">{title}</h1>
<p>{note}</p>{field}</form></body></html>"""


@app.get("/owner")
def owner_page():
    if _is_owner():
        return _OWNER_PAGE.format(
            title="Signed in as owner",
            note="Limits are lifted on this browser, and your confirmations tune the guesses.",
            field='<a href="/" style="color:#f4e9ef">Back to the bench</a>'
                  '<a href="/owner/sign-out" style="color:#d9a7bd">Sign out</a>')
    return _OWNER_PAGE.format(
        title="Owner sign-in", note="Only needed by the person running this bench.",
        field='<input type="password" name="key" placeholder="Owner key" autofocus '
              'autocomplete="current-password" required><button>Sign in</button>')


_owner_attempts: dict[str, deque] = {}


@app.post("/owner")
def owner_sign_in():
    if not HOSTED:
        return redirect("/")
    if not _allow(_owner_attempts, request.remote_addr or "?", 10, 3600):
        return "Too many tries. Wait an hour and try again.", 429
    given = request.form.get("key", "")
    if not hmac.compare_digest(given.encode(), OWNER_KEY.encode()):
        return _OWNER_PAGE.format(
            title="Owner sign-in", note="That key isn't right.",
            field='<input type="password" name="key" placeholder="Owner key" autofocus '
                  'autocomplete="current-password" required><button>Sign in</button>'), 401
    resp = redirect("/")
    resp.set_cookie(OWNER_COOKIE, _owner_token(), max_age=365 * 24 * 3600,
                    secure=request.is_secure, httponly=True, samesite="Lax")
    return resp


@app.get("/owner/sign-out")
def owner_sign_out():
    resp = redirect("/")
    resp.delete_cookie(OWNER_COOKIE)
    return resp


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/api/mode")
def mode():
    """Which Library the page should use. The owner keeps the server's
    (results/, the scans folder); everyone else keeps one in their own browser
    and measures through /api/jobs."""
    owner = _is_owner()
    return jsonify({"owner": owner, "hosted": HOSTED,
                    "library": "server" if owner else "browser",
                    "jobTtlHours": JOB_TTL_HOURS,
                    "maxUploadMb": None if owner else VISITOR_MAX_BYTES // (1024 * 1024)})


# -- visitor limits -----------------------------------------------------------

_job_starts: dict[str, deque] = {}
_limits_lock = threading.Lock()


def _allow(log: dict[str, deque], who: str, limit: int, window_s: float) -> bool:
    """A sliding-window rate limit: True, and counted, if `who` is under `limit`."""
    now = time.time()
    with _limits_lock:
        hits = log.setdefault(who, deque())
        while hits and hits[0] < now - window_s:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        if len(log) > 10_000:  # forget visitors who've gone quiet
            for key in [k for k, v in log.items() if not v or v[-1] < now - window_s]:
                del log[key]
        return True


@app.errorhandler(Exception)
def _api_crash(exc):
    """An unexpected crash in an /api route answers in JSON, not Flask's HTML
    500 page -- otherwise the page can't parse the reply and wrongly says the
    server can't be reached, when it is running and just hit a bug."""
    from werkzeug.exceptions import HTTPException
    if isinstance(exc, HTTPException):
        return exc
    app.logger.exception("Unhandled error on %s", request.path)
    if request.path.startswith("/api/"):
        return jsonify({"error": f"The server hit an error: {type(exc).__name__}: {exc}"}), 500
    return "Internal server error", 500


def _roots() -> list[tuple[str, str]]:
    """Folders scans may be read from, as (label, path)."""
    found = [("scans", SCANS)]
    if os.path.isdir(SAMPLES) and os.path.abspath(SAMPLES) != SCANS:
        found.append(("samples", SAMPLES))
    if os.path.abspath(UPLOADS) != SCANS:
        found.append(("uploads", UPLOADS))
    return found


def _safe(path: str) -> str:
    """Keep file access inside a folder we are meant to be reading."""
    full = os.path.abspath(path)
    for _, root in _roots():
        try:
            if os.path.commonpath([full, root]) == os.path.abspath(root):
                return full
        except ValueError:
            continue  # different drive
    raise ValueError("that file is outside the scans and samples folders")


def _looks_like_scan(path: str) -> bool:
    """A flatbed scan rather than a photo -- see jobs.looks_like_scan."""
    return jobs.looks_like_scan(path)


SCANNER_MIN_DPI = 300  # scanners write 600/1200/2400; phones write none, or 72


def _scanner_dpi(path: str) -> bool:
    """Whether the file records a scanner's resolution. Read from the header
    only, so it's cheap even on a 100 MB scan."""
    try:
        with Image.open(path) as im:
            dpi = im.info.get("dpi")
    except Exception:
        return False
    return bool(dpi) and min(float(dpi[0]), float(dpi[1])) >= SCANNER_MIN_DPI


_photo_kind: dict[tuple[str, int, int], bool] = {}


def _is_photo(path: str) -> bool:
    """Phone photos get perspective-corrected; flatbed scans get the multi-card
    sheet path.

    Uploads are judged on the image alone: a scan dropped through the modal
    shows the scanner's white platen. A file in the scans or samples folder is
    a scan unless it looks nothing like one *and* carries no scanner
    resolution. Without that second test a sheet packed with cards (little
    platen left showing) would read as a photo; without the first, a phone
    photo saved next to the scans goes down the sheet path, which takes the
    desk or table as one giant card running off every edge -- "Cut off".

    Cached by path, size and mtime: this runs on every render, and the
    platen check loads the whole image."""
    try:
        stat = os.stat(path)
    except OSError:
        return False
    full = os.path.abspath(path)
    tag = (full, stat.st_size, stat.st_mtime_ns)
    if tag not in _photo_kind:
        if _in_uploads(full):
            _photo_kind[tag] = not _looks_like_scan(full)
        else:
            _photo_kind[tag] = not _scanner_dpi(full) and not _looks_like_scan(full)
    return _photo_kind[tag]


def _in_uploads(path: str) -> bool:
    uploads = os.path.abspath(UPLOADS)
    try:
        return os.path.commonpath([os.path.abspath(path), uploads]) == uploads
    except ValueError:  # a different drive
        return False


def _remember_kind(path: str, is_photo: bool) -> None:
    """Record how a file was actually measured, when _analyse had to fall back
    from its first guess, so rendering and rotating use the same path."""
    stat = os.stat(path)
    _photo_kind[(os.path.abspath(path), stat.st_size, stat.st_mtime_ns)] = is_photo


def _analyse(path: str, refresh: bool = False) -> dict:
    key = _safe(path)
    if refresh or key not in _analysis:
        def report(label: str) -> None:
            _progress[key] = label
            print(f"[analyse] {os.path.basename(key)}: {label}", flush=True)

        def as_photo() -> dict:
            card = photo.analyse_photo(key, progress=report)
            if "error" in card:
                raise ValueError(card["error"])
            return {"sheet": {"path": key, "name": os.path.basename(key), "dpi": None},
                    "cards": [card]}

        # Uploads only get a second try: the scans folder always held scans,
        # and an empty sheet there should stay an empty sheet, as before.
        retry = _in_uploads(key)

        def as_scan() -> dict:
            result = detect.analyse_sheet(key, progress=report)
            if retry:
                # A "card" with no cut edge traced on any side is the scan
                # reader taking the whole picture for one card -- a phone photo
                # whose card the photo path couldn't find lands here as the
                # fallback, and shows up as the whole photo, often upside down
                # (the Mega Rayquaza in a Card Saver, 4 Dec 2026). Drop it, as
                # jobs.py does for visitors, so the photo path's error shows.
                result["cards"] = [c for c in result["cards"]
                                   if any(v is not None for v in (c.get("cut") or {}).values())]
            return result

        start = time.perf_counter()
        try:
            looks_photo = _is_photo(key)
            first, second = (as_photo, as_scan) if looks_photo else (as_scan, as_photo)
            try:
                result = first()
                if retry and not result["cards"]:
                    raise ValueError("no cards found on the scan")
            except ValueError as first_error:
                # The guess was wrong -- most often an upload packed edge to edge
                # with cards (little white platen showing), which reads as a photo.
                if not retry:
                    raise
                try:
                    result = second()
                except Exception:
                    raise first_error
                if not result["cards"]:
                    raise first_error
                _remember_kind(key, not looks_photo)
                print(f"[analyse] {os.path.basename(key)}: measured as a "
                      f"{'scan' if looks_photo else 'photo'} after all", flush=True)
            _analysis[key] = result
        finally:
            _progress.pop(key, None)
        print(f"[analyse] {os.path.basename(key)} done in "
              f"{time.perf_counter() - start:.2f}s", flush=True)
    return _analysis[key]


def _render(base_image: Image.Image, card: dict) -> Image.Image:
    """The exact upright, deskewed crop that the card's coordinates describe."""
    crop = base_image.crop(tuple(card["cropBox"]))
    for _ in range(card["quarterTurns"] % 4):
        crop = crop.transpose(Image.ROTATE_90)
    if abs(card["skewDeg"]) > 0.01:
        crop = crop.rotate(card["skewDeg"], resample=Image.BICUBIC,
                           fillcolor=(255, 255, 255))
    return crop


def _turn_card(key: str, data: dict, index: int, turns: int) -> dict:
    """Measure one card again with `turns` absolute quarter turns, in place."""
    card = data["cards"][index]
    if _is_photo(key):
        cached = photo.get_cached(key)
        base = cached["crop"]
        info = {"kind": "photo", "ppmm": cached["ppmm"], "bg": cached["bg"],
                "knownRectMarginMm": cached.get("knownRectMarginMm"),
                "refineKnownRect": cached.get("refineKnownRect", True)}
    else:
        sheet = detect.get_sheet(key)
        base = sheet.image.crop(tuple(card["cropBox"]))
        info = {"kind": "sheet", "ppmm": sheet.px_per_mm, "dpi": sheet.dpi}
    fresh = jobs.remeasure(base, info, card, index, turns)
    data["cards"][index] = fresh
    return fresh


def _card_jpeg(key: str, index: int, width: int) -> Image.Image:
    data = _analyse(key)
    card = data["cards"][index]
    base = photo.get_cached(key)["crop"] if _is_photo(key) else detect.get_sheet(key).image
    im = _render(base, card)
    return im.resize((width, max(1, round(im.size[1] * width / im.size[0]))), Image.LANCZOS)


# -- where a sheet lives, and what's been done to it ------------------------

def _identify(full: str) -> tuple[str, str]:
    """(source label, file name) -- a sheet's identity, stable across machines.

    The name alone isn't enough: the same file name can sit in both the scans
    folder and uploads/, and they are different sheets.
    """
    folder = os.path.dirname(os.path.abspath(full))
    for label, root in _roots():
        if os.path.abspath(root) == folder:
            return label, os.path.basename(full)
    raise ValueError("that file is not in a folder the bench reads from")


def _root_for(label: str) -> str | None:
    return next((root for lab, root in _roots() if lab == label), None)


def _state_stem(label: str, name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", f"{label}__{name}")


def _state_path(label: str, name: str) -> str:
    return os.path.join(STATE_DIR, _state_stem(label, name) + ".json")


def _load_state(label: str, name: str) -> dict | None:
    path = _state_path(label, name)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def _write_state(label: str, name: str, state: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    path = _state_path(label, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1)
    os.replace(tmp, path)  # never leave a half-written file for git to pick up


def _all_states() -> list[dict]:
    if not os.path.isdir(STATE_DIR):
        return []
    found = []
    for fname in sorted(os.listdir(STATE_DIR)):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(STATE_DIR, fname), encoding="utf-8") as fh:
                found.append(json.load(fh))
        except (OSError, json.JSONDecodeError):
            continue
    return found


def _progress_of(state: dict | None) -> dict:
    """How far through a sheet you are. Done = every card that can be
    confirmed is confirmed; a card cut off by the platen edge can't be, so
    it never holds a sheet back."""
    if not state or not state.get("cards"):  # dismissed-and-restored is still new
        return {"status": "new", "confirmed": 0, "complete": None}
    cards = state.get("cards") or []
    confirmed = sum(1 for c in cards if c.get("confirmed") and c.get("complete", True))
    complete = state.get("completeCount")
    if complete and confirmed >= complete:
        status = "done"
    elif confirmed:
        status = "progress"
    else:
        status = "started"
    return {"status": status, "confirmed": confirmed, "complete": complete}


_content_ids: dict[tuple[str, int, int], str] = {}
_STATUS_RANK = {"done": 3, "progress": 2, "started": 1, "new": 0}
_SOURCE_RANK = {"scans": 0, "uploads": 1, "samples": 2}


def _content_id(full: str, stat: os.stat_result) -> str:
    """A hash of the file's bytes, so the same picture is recognised under any
    name or folder. Cached by path, size and mtime: scans run to 100 MB."""
    key = (full, stat.st_size, stat.st_mtime_ns)
    if key not in _content_ids:
        digest = hashlib.sha1()
        with open(full, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
        _content_ids[key] = digest.hexdigest()
    return _content_ids[key]


def _sheet_files() -> list[tuple[str, str, str, os.stat_result]]:
    """Every image the bench can read, as (source label, name, path, stat)."""
    found = []
    for label, root in _roots():
        if not os.path.isdir(root):
            continue
        for name in os.listdir(root):
            full = os.path.join(root, name)
            if name.lower().endswith(SUFFIXES) and os.path.isfile(full):
                found.append((label, name, full, os.stat(full)))
    return found


def _same_picture(size: int, digest: str) -> tuple[str, str] | None:
    """(source label, name) of a file already on disk with exactly these bytes."""
    for label, name, full, stat in _sheet_files():
        if stat.st_size == size and _content_id(full, stat) == digest:
            return label, name
    return None


def _keep_order(row: dict) -> tuple:
    """Which of several identical copies stands for the picture: the one you've
    got furthest with, then the scans-folder original, then the plainest name
    (img.png over the img-1.png a repeat upload made)."""
    return (-_STATUS_RANK[row["status"]], _SOURCE_RANK.get(row["source"], 9),
            len(row["name"]), row["name"])


def _card_thumb_path(label: str, name: str, index: int) -> str:
    return os.path.join(CARD_THUMBS, f"{_state_stem(label, name)}__{index}.jpg")


def _save_card_thumb(key: str, index: int) -> None:
    label, name = _identify(key)
    os.makedirs(CARD_THUMBS, exist_ok=True)
    _card_jpeg(key, index, 360).save(_card_thumb_path(label, name, index), "JPEG", quality=85)


# --------------------------------------------------------------------------

@app.get("/")
def index():
    return send_from_directory(os.path.join(HERE, "static"), "index.html")


@app.get("/static/<path:name>")
def static_file(name):
    return send_from_directory(os.path.join(HERE, "static"), name)


# The installable app (PLAN-public.md phase 3). Both live at the root: a
# service worker only controls pages at or below its own path, and browsers
# look for the manifest by the link in index.html. no-cache makes the browser
# check for a new service worker on every visit, so a deploy reaches phones.
@app.get("/sw.js")
def service_worker():
    resp = send_from_directory(os.path.join(HERE, "static"), "sw.js", mimetype="text/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/manifest.webmanifest")
def web_manifest():
    resp = send_from_directory(os.path.join(HERE, "static"), "manifest.webmanifest",
                               mimetype="application/manifest+json")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/api/inbox")
def inbox():
    """Every image the bench can read that isn't finished yet, newest first.

    Finished sheets drop out (their cards are in the Library), and so do ones
    you dismissed -- those come back with ?dismissed=1 so they can be restored.

    Byte-identical copies (a scan uploaded as well as sitting in the scans
    folder, or uploaded twice) are one picture and get one tile, shown as the
    copy you've got furthest with -- see _keep_order.
    """
    files = _sheet_files()
    size_count: dict[int, int] = {}
    for *_, stat in files:
        size_count[stat.st_size] = size_count.get(stat.st_size, 0) + 1
    pictures: dict[str, list[dict]] = {}
    for label, name, full, stat in files:
        state = _load_state(label, name)
        row = {
            "name": name,
            "path": full,
            "source": label,
            "sizeMb": round(stat.st_size / 1e6, 1),
            "mtime": stat.st_mtime,
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%d %b %Y"),
            "dismissed": bool(state and state.get("dismissed")),
            **_progress_of(state),
        }
        # only a file that shares its size with another can be a copy, so
        # only those are worth hashing
        key = _content_id(full, stat) if size_count[stat.st_size] > 1 else full
        pictures.setdefault(key, []).append(row)
    rows, dismissed, done = [], [], 0
    for copies in pictures.values():
        row = min(copies, key=_keep_order)
        if row["status"] == "done":
            done += 1
            continue
        (dismissed if row.pop("dismissed") else rows).append(row)
    order = lambda r: (r["source"] == "samples", -r["mtime"])
    rows.sort(key=order)
    dismissed.sort(key=order)
    return jsonify({"folder": SCANS, "sheets": rows,
                    "dismissed": dismissed if request.args.get("dismissed") == "1" else [],
                    "dismissedCount": len(dismissed), "doneCount": done})


@app.get("/api/thumb")
def file_thumb():
    """A small preview of a whole scan or photo, cached so the inbox is quick
    after the first look -- a 1200 dpi scan is far too big to send as-is."""
    try:
        full = _safe(request.args.get("path", ""))
        stat = os.stat(full)
    except (ValueError, OSError):
        return jsonify({"error": "no such file"}), 404
    tag = hashlib.sha1(f"{full}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()[:20]
    out = os.path.join(THUMBS, tag + ".jpg")
    if not os.path.isfile(out):
        os.makedirs(THUMBS, exist_ok=True)
        with Image.open(full) as im:
            im.draft("RGB", (800, 800))  # JPEG decodes at a fraction of full size
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((480, 480), Image.LANCZOS)
            im.save(out + ".tmp", "JPEG", quality=82)
        os.replace(out + ".tmp", out)
    resp = send_file(out, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "max-age=86400"
    return resp


@app.get("/api/sheet-state")
def get_sheet_state():
    try:
        label, name = _identify(_safe(request.args.get("path", "")))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_load_state(label, name) or {})


@app.post("/api/sheet-state")
def put_sheet_state():
    """Save what's been done to a sheet. `thumbs` names cards just confirmed,
    whose upright crop is saved for the Library so it never has to re-measure
    a sheet just to show you a picture of a card."""
    body = request.get_json(force=True)
    try:
        key = _safe(body["path"])
        label, name = _identify(key)
    except (KeyError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    prior = _load_state(label, name) or {}
    state = {
        "sheet": name,
        "source": label,
        "updated": datetime.now().isoformat(timespec="seconds"),
        "dismissed": bool(prior.get("dismissed")) and not body.get("cards"),
        "cardCount": body.get("cardCount", prior.get("cardCount")),
        "completeCount": body.get("completeCount", prior.get("completeCount")),
        "cards": body.get("cards", prior.get("cards", [])),
    }
    _write_state(label, name, state)
    for index in body.get("thumbs", []):
        try:
            _save_card_thumb(key, int(index))
        except Exception as exc:  # a missing thumbnail is cosmetic; the state is saved
            print(f"[thumb] {name} card {index}: {exc}", flush=True)
    return jsonify({"saved": True, **_progress_of(state)})


@app.post("/api/dismiss")
def dismiss():
    """Hide a sheet from the Scan inbox (a blurry photo you'll never finish),
    or bring it back. Nothing is deleted."""
    body = request.get_json(force=True)
    try:
        label, name = _identify(_safe(body["path"]))
    except (KeyError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    state = _load_state(label, name) or {"sheet": name, "source": label, "cards": []}
    state["dismissed"] = bool(body.get("dismissed", True))
    state["updated"] = datetime.now().isoformat(timespec="seconds")
    _write_state(label, name, state)
    return jsonify({"dismissed": state["dismissed"]})


def _library_rows() -> list[dict]:
    rows = []
    for state in _all_states():
        label, name = state.get("source"), state.get("sheet")
        if not label or not name:
            continue
        root = _root_for(label)
        full = os.path.join(root, name) if root else None
        here = bool(full and os.path.isfile(full))
        for card in state.get("cards") or []:
            if not card.get("confirmed"):
                continue
            readout = card.get("readout") or {}
            rows.append({
                "sheet": name, "source": label, "path": full if here else None,
                "index": card.get("index"), "confirmedAt": card.get("confirmedAt"),
                "kind": card.get("kind"), **readout,
                # edited since it was confirmed; the readout above is still the confirmed one
                "changed": bool(card.get("changed")),
            })
    rows.sort(key=lambda r: r.get("confirmedAt") or "", reverse=True)
    return rows


@app.get("/api/library")
def library():
    return jsonify({"cards": _library_rows()})


@app.get("/api/library/thumb")
def library_thumb():
    """The upright crop saved when a card was confirmed. On a machine that
    never saw it confirmed (the state came over through git, the image
    didn't), it's rebuilt once from the scan -- slow, but only the first time."""
    label, name = request.args.get("source", ""), request.args.get("sheet", "")
    index = int(request.args.get("index", "0"))
    out = _card_thumb_path(label, name, index)
    if not os.path.isfile(out):
        root = _root_for(label)
        state = _load_state(label, name)
        if not root or not state or not os.path.isfile(os.path.join(root, name)):
            return jsonify({"error": "scan not on this machine"}), 404
        try:
            key = _safe(os.path.join(root, name))
            data = _analyse(key)
            saved = next((c for c in state.get("cards", []) if c.get("index") == index), {})
            turns = saved.get("quarterTurns")
            if turns is not None and data["cards"][index]["quarterTurns"] != turns:
                _turn_card(key, data, index, turns)
            _save_card_thumb(key, index)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 404
    resp = send_file(_trimmed_to_card(out, label, name, index), mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "no-cache"  # re-confirming after a rotate replaces it
    return resp


def _trimmed_to_card(path: str, label: str, name: str, index: int):
    """The saved thumbnail is the whole working crop, scanner bed and all.
    The Library shows just the card, so trim it to the confirmed cut edges
    (the snapshot taken at Confirm, so a Changed card still shows what was
    confirmed). Falls back to the untrimmed file if there's nothing to go on."""
    state = _load_state(label, name) or {}
    card = next((c for c in state.get("cards", []) if c.get("index") == index), {})
    snap = card.get("snapshot") or card
    g, size = snap.get("g") or {}, snap.get("cropSize")
    try:
        cw, ch = float(size[0]), float(size[1])
        box = [g["ol"] / cw, g["ot"] / ch, g["or"] / cw, g["ob"] / ch]
    except (TypeError, KeyError, IndexError, ValueError, ZeroDivisionError):
        return path
    with Image.open(path) as im:
        w, h = im.size
        # a hair inside the cut edge, so no sliver of scanner bed survives rounding
        inset = 0.004
        left, top = max(0, (box[0] + inset) * w), max(0, (box[1] + inset) * h)
        right, bottom = min(w, (box[2] - inset) * w), min(h, (box[3] - inset) * h)
        if right - left < w * 0.3 or bottom - top < h * 0.3:
            return path
        buf = io.BytesIO()
        im.convert("RGB").crop((round(left), round(top), round(right), round(bottom))).save(
            buf, "JPEG", quality=88)
    buf.seek(0)
    return buf


@app.post("/api/library/export")
def library_export():
    rows = _library_rows()
    os.makedirs(RESULTS, exist_ok=True)
    out = os.path.join(RESULTS, "library-centering.csv")
    cols = ["sheet", "source", "card", "pairing", "lr", "tb", "leftMm", "rightMm", "topMm",
            "bottomMm", "worst", "ceiling", "kind", "confirmedAt", "flags"]
    with open(out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return jsonify({"written": out, "rows": len(rows)})


CAPTURES = os.path.join(RESULTS, "captures")  # how the in-app camera took each upload
CAPTURE_MAX_BYTES = 16 * 1024                  # a capture record is a few hundred bytes


def _capture_field() -> dict | None:
    """The in-app camera's record of how a photo was taken (static/camera.js
    `info`), sent alongside it as JSON, or None if absent or not a JSON object.
    It only ever describes the photo; nothing reads it but a person debugging."""
    raw = request.form.get("capture") or ""
    if not raw or len(raw) > CAPTURE_MAX_BYTES:
        return None
    try:
        value = json.loads(raw)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _keep_capture(saved_name: str, capture: dict) -> None:
    os.makedirs(CAPTURES, exist_ok=True)
    path = os.path.join(CAPTURES, _state_stem("uploads", saved_name) + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(capture, fh, indent=1)
    os.replace(tmp, path)


@app.post("/api/upload")
def upload():
    """Save picked or dropped photos into the uploads folder, from this machine only.

    A file whose bytes are already in the scans folder or uploads/ isn't saved
    again -- a second copy would just be a second tile for the same picture.
    """
    os.makedirs(UPLOADS, exist_ok=True)
    saved, skipped, already = [], [], []
    captures = _capture_field() or {}   # {sent file name: capture record}
    for file in request.files.getlist("files"):
        name = secure_filename(file.filename or "")
        if not name or not name.lower().endswith(SUFFIXES):
            skipped.append(file.filename or "(unnamed)")
            continue
        # land it under a name the inbox ignores until we know it's new
        tmp = os.path.join(UPLOADS, f".incoming-{time.time_ns()}.part")
        digest, size = hashlib.sha1(), 0
        with open(tmp, "wb") as out:
            for chunk in iter(lambda: file.stream.read(1 << 20), b""):
                digest.update(chunk)
                out.write(chunk)
                size += len(chunk)
        twin = _same_picture(size, digest.hexdigest())
        if twin:
            os.remove(tmp)
            already.append({"name": file.filename or name, "source": twin[0], "existing": twin[1]})
            continue
        stem, ext = os.path.splitext(name)
        dest = os.path.join(UPLOADS, name)
        n = 1
        while os.path.exists(dest):
            dest = os.path.join(UPLOADS, f"{stem}-{n}{ext}")
            n += 1
        os.replace(tmp, dest)
        saved.append(os.path.basename(dest))
        capture = captures.get(file.filename or "")
        if isinstance(capture, dict):
            try:
                _keep_capture(os.path.basename(dest), capture)
            except OSError:
                pass  # a lost debugging note never fails an upload
    if not saved and not already:
        return jsonify({"error": "none of those looked like image files", "skipped": skipped}), 400
    return jsonify({"saved": saved, "skipped": skipped, "already": already})


@app.get("/api/progress")
def progress():
    try:
        key = _safe(request.args.get("path", ""))
    except ValueError:
        return jsonify({"stage": ""})
    return jsonify({"stage": _progress.get(key, "")})


@app.get("/api/analyse")
def analyse():
    path = request.args.get("path", "")
    try:
        data = _analyse(path, request.args.get("refresh") == "1")
    except (ValueError, FileNotFoundError, OSError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(data)


@app.get("/api/card.jpg")
def card_image():
    path = request.args.get("path", "")
    index = int(request.args.get("index", "0"))
    width = max(100, min(2400, int(request.args.get("w", "900"))))
    im = _card_jpeg(_safe(path), index, width)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    buf.seek(0)
    return send_file(buf, mimetype="image/jpeg")


@app.post("/api/rotate")
def rotate():
    """Turn one card by a quarter and measure it again in its new orientation.

    `to` sets an absolute orientation instead -- used to put a card back the
    way it was saved when a sheet is reopened."""
    body = request.get_json(force=True)
    path, index = body["path"], int(body["index"])
    key = _safe(path)
    data = _analyse(key)
    card = data["cards"][index]
    turns = int(body["to"]) if "to" in body else card["quarterTurns"] + int(body.get("turns", 1))
    return jsonify(_turn_card(key, data, index, turns))


@app.post("/api/export")
def export():
    body = request.get_json(force=True)
    path = _safe(body["path"])
    rows = body.get("rows", [])
    fmt = body.get("format", "csv")
    # Results live inside the repo so a measured sheet travels with the code.
    os.makedirs(RESULTS, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(RESULTS, f"{stem}-centering.{'json' if fmt == 'json' else 'csv'}")
    if fmt == "json":
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"sheet": os.path.basename(path), "cards": rows}, fh, indent=1)
    else:
        cols = ["card", "label", "pairing", "lr", "tb", "leftMm", "rightMm", "topMm", "bottomMm",
                "worst", "ceiling", "confirmed", "flags"]
        with open(out, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    return jsonify({"written": out, "rows": len(rows)})


@app.post("/api/calibration")
def calibration():
    """Append confirmed-card records (or retractions) for /api/tuning to learn from.

    Only the owner's confirmations count: tuning moves everyone's starting
    guesses, so one careless visitor mustn't be able to drag it off. A
    visitor's records are accepted and dropped, so the page needs no special case."""
    if not _is_owner():
        return jsonify({"written": 0, "ignored": "only the owner's confirmations tune the bench"}), 202
    body = request.get_json(force=True)
    rows = body.get("rows", [])
    if not rows:
        return jsonify({"written": 0})
    os.makedirs(RESULTS, exist_ok=True)
    stamp = datetime.now().isoformat(timespec="seconds")
    with open(CALIBRATION_PATH, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps({**row, "loggedAt": stamp}) + "\n")
    return jsonify({"written": len(rows)})


def _read_calibration() -> list[dict]:
    if not os.path.isfile(CALIBRATION_PATH):
        return []
    records = []
    with open(CALIBRATION_PATH, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # a half-written line from a crashed append; skip it
    return records


def _current_records(records: list[dict]) -> list[dict]:
    """The latest record per sheet + card, minus ones that were retracted.

    The log is append-only (it's tracked by git, and appends merge cleanly
    across machines), so a card confirmed, adjusted and confirmed again shows
    up more than once; only its last reading is evidence. An un-confirm
    appends a `retracted` record, which withdraws the card entirely.
    """
    latest: dict[tuple, dict] = {}
    for i, record in enumerate(records):
        key = (record.get("sheet"), record.get("cardIndex"))
        if None in key:
            key = ("", i)  # can't tell which card it was; let it stand alone
        latest[key] = record
    return [r for r in latest.values() if not r.get("retracted")]


def _compute_trace_bias(records: list[dict]) -> tuple[dict, dict]:
    """How far a traced frame edge typically sits from where you put it, per `kind`.

    The other half of the blind-guess tuning below: that one learns only from
    sides with no trace, this one only from sides that had one. Each traced
    side gives (confirmed border width - border width the trace started at);
    the median of those, once there are enough, is added to every future
    trace of that kind. Positive means the trace sits too far out (the border
    you confirm is wider than the trace said).

    A side left alone on a confirmed card counts as a difference of zero --
    you looked and agreed with the trace, which is evidence too. The start
    is `traceInsetMm`, the raw trace before any learned shift; records from
    before that field existed had no shift applied, so their autoInsetMm is
    the raw trace already.
    """
    by_kind: dict[str, list[float]] = {}
    for record in records:
        placed = record.get("placedByTrace") or {}
        raw = record.get("traceInsetMm") if "traceInsetMm" in record else record.get("autoInsetMm")
        raw = raw or {}
        confirmed = record.get("confirmedInsetMm") or {}
        for side in ("l", "r", "t", "b"):
            start, end = raw.get(side), confirmed.get(side)
            if not placed.get(side) or not isinstance(start, (int, float)) \
                    or not isinstance(end, (int, float)):
                continue
            miss = float(end) - float(start)
            if abs(miss) <= MAX_TRACE_MISS_MM:
                by_kind.setdefault(record.get("kind"), []).append(miss)

    bias, counts = {}, {}
    for kind, misses in by_kind.items():
        counts[kind] = len(misses)
        if len(misses) >= MIN_TUNING_SAMPLES:
            value = max(-MAX_TRACE_BIAS_MM, min(MAX_TRACE_BIAS_MM, statistics.median(misses)))
            bias[kind] = round(value, 3)
    return bias, counts


def _compute_tuning() -> dict:
    """Median confirmed border width per card `kind`, from real corrections only.

    A side only counts here if it started as a flat kind-level guess --
    placedByTrace false -- so a good trace's own accuracy never gets mixed
    into the number meant to replace a guess where there was no trace at all.
    It also has to have been placed by hand (placedByUser): confirming a card
    whose side guides were never touched leaves them on the guess, and
    counting those would "learn" the guess from itself. Records from before
    placedByUser existed don't carry it and are taken as they are.
    """
    records = _current_records(_read_calibration())
    by_kind: dict[str, list[float]] = {}
    for record in records:
        kind = record.get("kind")
        placed = record.get("placedByTrace") or {}
        by_user = record.get("placedByUser")
        confirmed = record.get("confirmedInsetMm") or {}
        for side in ("l", "r", "t", "b"):
            if placed.get(side) or (by_user is not None and not by_user.get(side)):
                continue
            value = confirmed.get(side)
            if isinstance(value, (int, float)) and 0.3 <= value <= 8.0:
                by_kind.setdefault(kind, []).append(float(value))

    inset, counts = {}, {}
    for kind, values in by_kind.items():
        counts[kind] = len(values)
        if len(values) >= MIN_TUNING_SAMPLES:
            inset[kind] = round(statistics.median(values), 2)
    bias, bias_counts = _compute_trace_bias(records)
    return {
        "insetMmByKind": inset,
        "counts": counts,
        "traceBiasMmByKind": bias,
        "traceCounts": bias_counts,
        "fallback": FALLBACK_INSET_MM,
        "totalRecords": len(records),
        "minSamples": MIN_TUNING_SAMPLES,
    }


@app.get("/api/tuning")
def tuning():
    return jsonify(_compute_tuning())


# -- jobs: measuring for anyone, no accounts (see jobs.py) ---------------------

def _job_error(message: str, status: int):
    return jsonify({"error": message}), status


@app.post("/api/jobs")
def create_job():
    """Upload one picture and start measuring it. Answers {id} straight away;
    poll GET /api/jobs/<id> for progress and the result."""
    owner = _is_owner()
    limit = app.config["MAX_CONTENT_LENGTH"] if owner else VISITOR_MAX_BYTES
    if request.content_length and request.content_length > limit:
        return _job_error(f"That file is too big -- the limit is {limit // (1024 * 1024)} MB. "
                          "A phone photo is plenty.", 413)
    manager = _job_manager()
    if not owner:
        if manager.waiting_count() >= MAX_WAITING_JOBS:
            return _job_error("The bench is busy right now. Try again in a minute.", 503)
        if not _allow(_job_starts, request.remote_addr or "?", VISITOR_JOBS_PER_HOUR, 3600):
            return _job_error(f"That's {VISITOR_JOBS_PER_HOUR} pictures in the last hour, "
                              "the most for now. Try again a bit later.", 429)
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return _job_error("No picture was sent.", 400)
    name = secure_filename(upload.filename) or "picture"
    ext = os.path.splitext(name)[1].lower()
    if ext not in SUFFIXES:
        return _job_error("That isn't a picture the bench can read (JPEG, PNG, TIFF, WebP).", 415)
    job_id, folder = manager.create(name, owner)
    original = os.path.join(folder, "original" + ext)
    upload.save(original)
    try:
        with Image.open(original) as im:
            width, height = im.size
    except Exception:
        manager.delete(job_id)
        return _job_error("That file couldn't be read as a picture.", 415)
    pixels = width * height
    if not owner and pixels > VISITOR_MAX_PIXELS:
        manager.delete(job_id)
        return _job_error(f"That picture is {pixels / 1e6:.0f} megapixels; the limit is "
                          f"{VISITOR_MAX_PIXELS / 1e6:.0f}. A phone photo is plenty.", 413)
    manager.update_meta(folder, pixels=pixels, bytes=os.path.getsize(original))
    capture = _capture_field()
    if capture is not None:
        manager.update_meta(folder, capture=capture)  # how the in-app camera took it
    manager.start(job_id, pixels)
    return jsonify({"id": job_id, "expiresInHours": JOB_TTL_HOURS}), 201


@app.get("/api/jobs/<job_id>")
def job_status(job_id):
    """{state: queued|waiting|running|done|error, stage?, error?, analysis?}.
    `waiting` means it's held back until there's memory free to measure it."""
    status = _job_manager().status(job_id)
    if status is None:
        return _job_error("That picture has expired or doesn't exist. Upload it again.", 404)
    return jsonify(status)


@app.get("/api/jobs/<job_id>/cards/<int:index>.jpg")
def job_card_image(job_id, index):
    folder = _job_manager().path(job_id)
    view = os.path.join(folder, f"view-{index}.jpg") if folder else None
    if not view or not os.path.isfile(view):
        return _job_error("That card image isn't available.", 404)
    width = max(100, min(jobs.VIEW_MAX_WIDTH, int(request.args.get("w", "900"))))
    with Image.open(view) as im:
        if im.size[0] <= width:
            return send_file(view, mimetype="image/jpeg")
        small = im.resize((width, max(1, round(im.size[1] * width / im.size[0]))), Image.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=88)
    buf.seek(0)
    return send_file(buf, mimetype="image/jpeg")


@app.post("/api/jobs/<job_id>/cards/<int:index>/rotate")
def job_rotate(job_id, index):
    """Turn one card ({"turns": n} relative, or {"to": n} absolute) and measure it again."""
    body = request.get_json(force=True, silent=True) or {}
    manager = _job_manager()
    status = manager.status(job_id)
    if status is None:
        return _job_error("That picture has expired or doesn't exist. Upload it again.", 404)
    if status["state"] != "done":
        return _job_error("That picture is still being measured.", 409)
    cards = status["analysis"]["cards"]
    if not 0 <= index < len(cards):
        return _job_error("That card isn't in this picture.", 404)
    turns = int(body["to"]) if "to" in body else cards[index]["quarterTurns"] + int(body.get("turns", 1))
    try:
        return jsonify(manager.rotate(job_id, index, turns))
    except jobs.JobError as exc:
        return _job_error(str(exc), 404)


@app.delete("/api/jobs/<job_id>")
def job_delete(job_id):
    """Delete a picture now rather than waiting for it to expire."""
    if _job_manager().delete(job_id):
        return jsonify({"deleted": True})
    return _job_error("That picture is still being measured, or is already gone.", 409)


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}/"
    print(f"Centering bench reading scans from {SCANS}")
    print(f"Open {url}")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)

# Handoff — Cheppy (centering bench), 2026-12-05

Cheppy measures Pokémon card centering from scans and phone photos and
predicts the PSA centering ceiling. Python/Flask (`server.py`), detection in
`detect.py` (flatbed scans) and `photo.py` (phone photos), one-page UI in
`static/index.html` (desktop and phone layouts in the same file).

## Where the code is

- Repo: https://github.com/gnerpy/cheppy (it was renamed from Centering-Tool;
  the old URL redirects).
- Working branch: **`hosted-mode-and-fullart`**. It's up to date on GitHub
  (commit `33157db` and later). `main` is behind by 5+ commits and hasn't
  been merged.
- Local checkout: `C:\Users\gavin\Pictures\Cards\centering-bench`; venv at
  `.venv\Scripts\python.exe`.

## Deploying

There are two separate hosted setups.

| | Test link (on this PC) | Production (Cloudflare named tunnel) |
|---|---|---|
| Compose file | `compose.quick.yaml`, project `cheppy-test` | `compose.cloudflare.yaml` |
| Command | `docker compose -f compose.quick.yaml -p cheppy-test up -d --build` | `docker compose -f compose.cloudflare.yaml up -d --build` |
| URL | trycloudflare quick tunnel; **it changes whenever the cloudflared container restarts**. Find the current one with `docker logs -t cheppy-test-cloudflared-1 2>&1 \| grep 'trycloudflare.com ' \| tail -1` | your own domain |
| State | has everything up to `33157db` | **doesn't have this round's work yet** |

To bring production up to date, you don't need patch files, because everything is on
GitHub. On the production machine, run:
`git fetch && git checkout hosted-mode-and-fullart && git pull`, then
`docker compose -f compose.cloudflare.yaml up -d --build`. `.env` there needs
`BENCH_OWNER_KEY` and `CLOUDFLARE_TUNNEL_TOKEN`. Never commit `.env`.

The container bakes the code in at build time, so every code change needs `--build`.
Data lives in the `/data` volume: uploads go in `/data/uploads`, saved guides in
`/data/results/sheets/uploads__<name>.json`, and visitor jobs in `/data/jobs`. The
test container publishes no port. Reach it with
`docker exec cheppy-test-bench-1 python -c ...` against `127.0.0.1:8787`. In
Git Bash, set `MSYS_NO_PATHCONV=1` for docker exec/cp.

## Done this round (all in `33157db`)

- **Two-point guides.**
  - Each guide can tilt: `g.tilt[k]` is the slope, and `g[k]` is the position at the
    middle of the crop.
  - Each side is read at two stations, 15% and 85% along it, and the readout
    shows both readings plus "Art turned X°".
  - There's a Straight | Two-point switch, and the phone has two handles per line.
- **Grade wording** (`tenCall()` in index.html):
  - 0.10 mm or more inside the 55/45 line: PSA 10.
  - Under 0.10 mm inside, or under 0.05 mm past: **Risky 10**.
  - 0.05–0.10 mm past: yellow **PSA 9** (close call).
  - Further past: PSA 9.
  - Two-point: once the worse end is past, the side's average decides.
- **Phone layout.**
  - The arrows keep screen order even with the left-handed dock.
  - The guide caption and Clearest spot sit in a bar below the card.
  - The loupe moves to its new place when the readout opens or closes (ResizeObserver).
- **Scale for files with no scanner DPI** (slab pictures, screenshots).
  - `detect.Sheet.dpi_known`; `analyse_sheet` re-measures at the dpi that makes the
    card 63 × 88 mm.
  - When no card is found, the page takes the scale from the outer guides
    (`syncScale()`, flag `scale-from-card-size`).
- **Full-art frame insets** off-by-one fixed (`_fa_inset` in detect.py). This was
  the left/right lean.
- **`results/graded-validation.md`**: the Mega Rayquaza 138/103 came back **PSA 9**
  even though centering is inside 55/45 on both the raw scan and the slab picture.
  The cause is unknown; the back, surface or edges are likely.

## Known problems / next steps (not started)

1. **Two-point ends are noisy on phone photos.** Each end lands up to about 0.15 mm
   off, because the photo's edges blur over about 0.2 mm.
   - Proposed fix: a **"Snap to edge"** button. It would fit the picked line,
     tilt included, to the photo's colour step along the whole side.
   - There's a working prototype of that fit in Python: chunk the side every 2 mm,
     take the sharpest step within ±0.5 mm, and fit a robust line. It's described
     in `results/graded-validation.md` and wasn't committed as code.
2. **Inner readings are taken beyond the inner handles.** The phone's Inner
   handles sit at 35% and 65% along the side, but readings are taken at 15% and
   85%, so a small tilt error grows. Either read at the handles, or move the
   handles to the stations.
3. **The photo finder can't find a card inside a PSA slab** (`photo.analyse_photo`
   reports "no card-shaped outline"). It falls back to the sheet path with the whole
   image as the card, and the user places the guides by hand. The scale is now right
   (see above), but there's no automatic outline.
4. **The slab card locator boxes the slab window** on some slab photos (an older
   issue).
5. **IMG_2723.jpeg** (a Mega Gengar ex in a toploader, on the test server) was
   never analysed.
6. **Auto-tilt idea:** start the auto guides already tilted to match the photo's
   edges.

## Testing tips

- Phone layout: any viewport under 640 px wide. Prefs live in localStorage
  `cheppy.prefs` (`twoPoint`, `dockLeft`).
- To test against a copy without touching real data, run the server with
  `BENCH_PORT=8805` and `BENCH_SCANS=<a scratch folder>`. Afterwards, delete any
  `results/sheets/scans__*.json` the test created.
- The page's globals (`cards`, `cur`, `paint()`, `tenCall()`) are reachable from the
  browser console, so you can load guides by hand and check the readout.

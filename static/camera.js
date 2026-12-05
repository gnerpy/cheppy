/*
 * Cheppy in-app camera (PLAN-public.md 3c; design: DESIGN.md "In-app camera", the
 * approved camera mock). The phone's own camera app can't be steered, and recent
 * iPhone Pros jump to the ultra-wide (0.5x) lens on their own when held close to a
 * card; that lens bends the edges, which no later correction undoes. So this opens
 * the camera inside the page instead:
 *   - on the MAIN back lens, never the ultra-wide or the self-switching multi-lens
 *   - at 2x zoom where the browser allows it, so people stand back
 *   - with a card-shaped frame, so the card sits mid-view where lenses bend least
 *   - with a bubble level; the shutter turns green within 2 degrees of flat
 *   - a steady shutter: pressing it only arms it, since the press itself rocks the
 *     phone. It fires once the phone has stopped moving (and is level, if it can
 *     get there), then watches a short burst of frames and keeps the sharpest
 *   - Auto (on by default): hands free, it arms itself once the phone is held level and still
 *   - while tilted, a big arrow and "Tilt forward / backward / left / right" say which way to tip it
 * The photo goes back to the page as a JPEG File, through the same upload as any other.
 *
 *   CheppyCamera.supported()                          can this browser do it at all
 *   CheppyCamera.open({onPhoto, onGallery, onClose})  exactly one is called, after closing
 *   CheppyCamera.close()                              same as "< Scan"
 *   CheppyCamera.info                                 what the last session used (debugging)
 *
 * Loaded as a classic <script>; window.CheppyCamera is the only global.
 */
(function () {
  'use strict';

  const LEVEL_DEG = 2;            // within this of flat counts as level
  const FULL_SCALE_DEG = 10;      // the bubble reaches the dial's edge at this tilt
  const BUBBLE_TRAVEL_PX = 11;
  const TIPS_KEY = 'cheppy.cameraTipsSeen';
  // Auto is on unless someone turned it off (user decision 2026-12-02). A new
  // key, so an "off" saved back when it started off doesn't carry over.
  const AUTO_KEY = 'cheppy.cameraAutoOff';
  // the steady shutter
  const STILL_DPS = 6;            // turning slower than this (degrees a second) counts as still
  const STILL_MS = 400;           // ...for this long
  const SETTLE_MS = 300;          // the press shakes the phone: never shoot sooner than this after it
  const LEVEL_WAIT_MS = 2500;     // after this, still is enough even if it never got level
  const ARM_MAX_MS = 6000;        // and after this, shoot anyway: the burst still picks the best frame
  const AUTO_HOLD_MS = 1200;      // Auto: level and still this long, then it arms itself
  const BURST_MS = 500, BURST_MAX = 10;
  const PHOTO_WAIT_MS = 2000;      // a full photo that takes longer than this is dropped
  const PHOTO_GAIN = 1.25;         // and it's only worth waiting for if it's this much bigger than the video
  const SCORE_PX = 900;           // sharpness is judged on the card scaled to at most this
  // Out of focus: the best frame's edge strength over its contrast (sharpness()'s
  // ratio) below this. On the 22 photos this camera had taken by 2 Dec 2026 the
  // two blurry ones read 0.005 and 0.021, the softest good one 0.073.
  const BLUR_RATIO = 0.04;
  const FOCUS_WAIT_MS = 1500;     // a soft burst keeps watching this long for focus to land
  const SOFT_TRIES = 2;           // soft photos turned back per camera session; the next one goes through
  const RES = { width: { ideal: 3840 }, height: { ideal: 2160 } };
  const isIOS = /iP(hone|ad|od)/.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const needsMotionTap = typeof DeviceOrientationEvent !== 'undefined'
    && typeof DeviceOrientationEvent.requestPermission === 'function';

  const CSS = `
html.cc-lock,html.cc-lock body{overflow:hidden}
.cc-root{position:fixed;inset:0;z-index:100;background:#0d080b;color:var(--text);font-family:inherit}
.cc-root button{font-family:inherit}
/* permission / refused */
.cc-perm{position:absolute;inset:0;box-sizing:border-box;background:var(--background);display:flex;flex-direction:column;
  align-items:center;justify-content:center;gap:var(--space-4);padding:var(--space-6) var(--space-5);text-align:center;color:var(--text)}
.cc-perm img{width:130px}
.cc-perm.cc-off img{width:96px;filter:grayscale(.4)}
.cc-perm h2{margin:0;font-size:var(--text-2xl)}
.cc-perm p{margin:0;color:var(--text-secondary);max-width:30ch}
.cc-perm .cc-btns{display:flex;flex-direction:column;gap:var(--space-2);width:100%;max-width:420px;margin-top:var(--space-3)}
.cc-perm .cc-btns button{min-height:52px;font-size:var(--text-base)}
.cc-perm .cc-back{position:absolute;top:calc(env(safe-area-inset-top) + 8px);left:8px;min-height:44px;border:0;background:none;
  color:var(--accent-text);font-weight:600}
.cc-perm ol{margin:0;padding-left:1.2em;text-align:left;color:var(--text);font-size:var(--text-sm);line-height:1.7}
/* live view */
.cc-cam{position:absolute;inset:0;overflow:hidden;color:#fff;background:#0d080b}
.cc-cam video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.cc-frame{position:absolute;left:50%;top:47%;height:60%;aspect-ratio:63/88;max-width:86%;transform:translate(-50%,-50%);
  border-radius:4.76%/3.41%;box-shadow:0 0 0 2000px rgba(13,8,11,.55);pointer-events:none}
.cc-frame i{position:absolute;width:28px;height:28px;border:3px solid var(--cream-1);transition:border-color .15s}
.cc-frame i:nth-child(1){left:-3px;top:-3px;border-right:0;border-bottom:0;border-top-left-radius:14px}
.cc-frame i:nth-child(2){right:-3px;top:-3px;border-left:0;border-bottom:0;border-top-right-radius:14px}
.cc-frame i:nth-child(3){left:-3px;bottom:-3px;border-right:0;border-top:0;border-bottom-left-radius:14px}
.cc-frame i:nth-child(4){right:-3px;bottom:-3px;border-left:0;border-top:0;border-bottom-right-radius:14px}
.cc-level .cc-frame i{border-color:var(--success-9)}
.cc-top{position:absolute;left:0;right:0;top:0;display:flex;align-items:center;justify-content:space-between;
  padding:calc(env(safe-area-inset-top) + 8px) 8px 8px;background:linear-gradient(rgba(0,0,0,.55),transparent)}
.cc-root .cc-x,.cc-root .cc-help{min-height:44px;min-width:44px;padding:0 var(--space-3);border:0;background:none;color:#fff;
  font-weight:600;font-size:var(--text-sm);border-radius:var(--radius-pill)}
.cc-root .cc-help{font-size:var(--text-lg);padding:0}
.cc-root .cc-x:hover,.cc-root .cc-help:hover{background:rgba(255,255,255,.12)}
.cc-lens{display:flex;gap:2px;background:rgba(0,0,0,.45);border-radius:var(--radius-pill);padding:3px}
.cc-root .cc-lens button,.cc-lens span{min-width:40px;height:32px;min-height:32px;padding:0 8px;display:flex;align-items:center;
  justify-content:center;border:0;border-radius:var(--radius-pill);font-size:var(--text-sm);font-weight:600;color:#ddd;background:none}
.cc-root .cc-lens .cc-on{background:rgba(255,255,255,.9);color:#140a0e}
.cc-root .cc-lens button:hover:not(.cc-on){background:rgba(255,255,255,.15)}
.cc-lvl{position:absolute;left:50%;top:calc(47% + 30% + 18px);transform:translateX(-50%);display:flex;align-items:center;
  gap:var(--space-2);background:rgba(0,0,0,.55);border-radius:var(--radius-pill);padding:6px 14px 6px 6px;font-size:var(--text-sm);
  white-space:nowrap}
.cc-dial{width:34px;height:34px;box-sizing:border-box;border-radius:50%;border:2px solid rgba(255,255,255,.7);position:relative;flex:none}
.cc-dial::before,.cc-dial::after{content:"";position:absolute;background:rgba(255,255,255,.45)}
.cc-dial::before{left:50%;top:3px;bottom:3px;width:1px}
.cc-dial::after{top:50%;left:3px;right:3px;height:1px}
.cc-dial b{position:absolute;width:12px;height:12px;border-radius:50%;background:var(--warning-9);left:50%;top:50%;
  transform:translate(-50%,-50%)}
.cc-level .cc-dial{border-color:var(--success-9)}
.cc-level .cc-dial b{background:var(--success-9)}
/* which way to tilt: big, mid-frame, gone once level */
.cc-cue{position:absolute;left:50%;top:47%;transform:translate(-50%,-50%);display:flex;flex-direction:column;align-items:center;
  gap:4px;padding:12px 22px 14px;border-radius:22px;background:rgba(13,8,11,.72);color:#fff;pointer-events:none;text-align:center;
  white-space:nowrap}
.cc-cue b{font-size:64px;line-height:1;font-weight:700;color:var(--warning-9)}
.cc-cue span{font-size:var(--text-xl);font-weight:700}
.cc-cue small{font-size:var(--text-sm);color:#ccc;font-variant-numeric:tabular-nums}
.cc-level .cc-cue{display:none}
.cc-bot{position:absolute;left:0;right:0;bottom:0;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;
  padding:16px 24px calc(env(safe-area-inset-bottom) + 20px);background:linear-gradient(transparent,rgba(0,0,0,.65))}
.cc-root .cc-gal{justify-self:start;display:flex;flex-direction:column;align-items:center;gap:4px;border:0;background:none;
  color:#fff;font-size:var(--text-xs);padding:0;min-height:0}
.cc-gal .cc-t{width:48px;height:48px;box-sizing:border-box;border-radius:12px;border:2px solid rgba(255,255,255,.8);display:flex;
  align-items:center;justify-content:center}
.cc-gal .cc-t svg{width:24px;height:24px}
.cc-root .cc-shutter{width:76px;height:76px;min-height:0;border-radius:50%;padding:0;border:4px solid rgba(255,255,255,.85);
  background:transparent;position:relative}
.cc-root .cc-shutter:hover:not(:disabled),.cc-root .cc-shutter:disabled{background:transparent}
.cc-shutter::after{content:"";position:absolute;inset:6px;border-radius:50%;background:rgba(255,255,255,.35)}
.cc-level .cc-shutter{border-color:var(--success-9)}
.cc-level .cc-shutter::after{background:var(--success-9)}
.cc-ring{position:absolute;inset:-4px;width:calc(100% + 8px);height:calc(100% + 8px);transform:rotate(-90deg);pointer-events:none}
.cc-ring circle{fill:none;stroke:var(--success-9);stroke-width:4;stroke-linecap:round;transition:stroke-dasharray .08s linear}
.cc-armed .cc-shutter::after,.cc-taking .cc-shutter::after{animation:cc-breathe 1s ease-in-out infinite}
@keyframes cc-breathe{50%{transform:scale(.82)}}
.cc-tr{display:flex;align-items:center;gap:4px}
.cc-root .cc-auto{min-height:32px;height:32px;padding:0 12px;border:0;border-radius:var(--radius-pill);background:rgba(0,0,0,.45);
  color:#ddd;font-weight:600;font-size:var(--text-sm)}
.cc-root .cc-auto[aria-pressed=true]{background:var(--success-9);color:#0d080b}
.cc-hint{justify-self:end;font-size:var(--text-xs);text-align:right;max-width:90px;color:#eee}
.cc-flash{position:absolute;inset:0;background:#fff;opacity:0;pointer-events:none;transition:opacity .25s}
.cc-flash.cc-go{opacity:.8;transition:none}
/* tips sheet */
.cc-sheetWrap{position:absolute;inset:0;z-index:5}
.cc-scrim{position:absolute;inset:0;background:var(--sheet-scrim)}
.cc-sheet{position:absolute;left:0;right:0;bottom:0;max-width:560px;margin:0 auto;background:var(--sheet-bg);color:var(--text);
  border-radius:var(--sheet-radius) var(--sheet-radius) 0 0;box-shadow:var(--sheet-shadow);
  padding:var(--space-5) var(--space-5) calc(env(safe-area-inset-bottom) + var(--space-5));display:flex;flex-direction:column;gap:var(--space-3)}
.cc-sheet h3{margin:0;font-size:var(--text-xl)}
.cc-tip{display:grid;grid-template-columns:40px 1fr;gap:var(--space-3);align-items:center;font-size:var(--text-base)}
.cc-tip .cc-ic{width:40px;height:40px;border-radius:12px;background:var(--accent-bg-subtle);display:flex;align-items:center;
  justify-content:center;font-size:20px}
.cc-tip small{display:block;color:var(--text-secondary);font-size:var(--text-sm)}
.cc-sheet .cc-note{font-size:var(--text-xs);color:var(--text-secondary);margin:0}
.cc-sheet button.primary{min-height:52px;font-size:var(--text-base)}
.cc-mascotRow{display:flex;align-items:center;gap:var(--space-3)}
.cc-mascotRow img{width:56px}
`;

  const MASCOT = '/static/brand/cheppy-mascot.png';
  const GALLERY_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">'
    + '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-5 4 4 3-3 4 4"/></svg>';

  let root = null, opts = null, stream = null, track = null, video = null;
  let listeners = [], levelTimer = null, capturing = false, live = false, gen = 0;
  let motionAsk = null;           // iOS motion permission promise, asked on the Allow tap
  let filt = { b: null, g: null };
  // motion: how fast the phone is turning, smoothed, and since when it has been still
  let mot = { last: null, spd: null, stillAt: 0, level: false, heard: false };
  let armedAt = 0, armedAuto = false, loopId = 0, auto = false, softTries = 0;
  const info = {};

  // -- small helpers ----------------------------------------------------------
  function on(target, type, fn, opt) { target.addEventListener(type, fn, opt); listeners.push([target, type, fn, opt]); }
  const $ = (sel) => root && root.querySelector(sel);
  function store(get, value, key) {
    key = key || TIPS_KEY;
    try { if (get) return localStorage.getItem(key); localStorage.setItem(key, value); } catch (e) { /* private mode */ }
    return null;
  }
  function injectCss() {
    if (document.getElementById('cheppyCameraCss')) return;
    const st = document.createElement('style'); st.id = 'cheppyCameraCss'; st.textContent = CSS;
    document.head.appendChild(st);
  }
  function stamp() {
    const d = new Date(), p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
  }
  function stopStream() {
    gen++;                         // anything still starting from before is now stale
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null; track = null;
    if (video) video.srcObject = null;
  }

  // -- open / close -----------------------------------------------------------
  function supported() {
    return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  }

  function open(o) {
    if (root) return;
    opts = o || {};
    injectCss();
    root = document.createElement('div');
    root.className = 'cc-root';
    root.setAttribute('role', 'dialog'); root.setAttribute('aria-modal', 'true'); root.setAttribute('aria-label', 'Camera');
    document.body.appendChild(root);
    document.documentElement.classList.add('cc-lock');
    on(document, 'keydown', (e) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      const tips = $('.cc-sheetWrap');
      if (tips && !tips.hidden) hideTips(); else finish('close');
    });
    on(document, 'visibilitychange', () => {
      if (document.hidden) { disarm(); stopStream(); }
      else if (live) startCamera();
    });
    begin();
  }

  // The permission screen comes first unless the camera is already allowed. On
  // iOS it always does: motion needs a tap to be allowed, and that tap is Allow.
  async function begin() {
    let granted = false;
    if (!needsMotionTap) {
      try { granted = (await navigator.permissions.query({ name: 'camera' })).state === 'granted'; } catch (e) { /* unsupported */ }
    }
    if (!root) return;
    if (granted) showLive(); else showPerm();
  }

  function finish(kind, file) {
    if (!root) return;
    stopStream();
    live = false;
    clearTimeout(levelTimer);
    cancelAnimationFrame(loopId); armedAt = 0;
    listeners.forEach(([t, ty, fn, op]) => t.removeEventListener(ty, fn, op));
    listeners = [];
    root.remove(); root = null; video = null; capturing = false;
    document.documentElement.classList.remove('cc-lock');
    const o = opts; opts = null;
    // called inside the tap that chose it, so the gallery picker may still open
    if (kind === 'photo') o.onPhoto && o.onPhoto(file);
    else if (kind === 'gallery') o.onGallery && o.onGallery();
    else o.onClose && o.onClose();
  }

  // -- permission and refused screens ---------------------------------------------
  function showPerm() {
    live = false;
    root.innerHTML = `<div class="cc-perm">
      <button type="button" class="cc-back">&lsaquo; Scan</button>
      <img src="${MASCOT}" alt="">
      <h2>Camera and level</h2>
      <p>Cheppy uses the camera to frame the card and the tilt sensor to tell you when the phone is flat.</p>
      <div class="cc-btns"><button type="button" class="primary cc-allow">Allow camera</button>
        <button type="button" class="cc-galBtn">Choose from gallery</button></div></div>`;
    $('.cc-back').onclick = () => finish('close');
    $('.cc-galBtn').onclick = () => finish('gallery');
    $('.cc-allow').onclick = () => {
      // iOS only grants motion from inside a tap, so ask now and don't wait on it
      if (needsMotionTap && !motionAsk) {
        motionAsk = Promise.all([
          DeviceOrientationEvent.requestPermission().catch(() => 'denied'),
          (typeof DeviceMotionEvent !== 'undefined' && DeviceMotionEvent.requestPermission)
            ? DeviceMotionEvent.requestPermission().catch(() => 'denied') : 'n/a',
        ]);
      }
      showLive();
    };
    $('.cc-allow').focus();
  }

  function showRefused(errName) {
    live = false;
    stopStream();
    const missing = errName === 'NotFoundError' || errName === 'OverconstrainedError' || errName === 'NotReadableError';
    const how = isIOS
      ? '<p>To turn it on:</p><ol><li>Settings &rsaquo; Safari &rsaquo; Camera &rsaquo; Allow</li><li>Come back and tap Try again</li></ol>'
      : '<p>Allow the camera for this site in your browser’s settings, then tap Try again.</p>';
    root.innerHTML = `<div class="cc-perm cc-off">
      <button type="button" class="cc-back">&lsaquo; Scan</button>
      <img src="${MASCOT}" alt="">
      <h2>${missing ? 'No camera found' : 'Camera is off'}</h2>
      ${missing ? '<p>This device has no camera the browser can use, or another app is using it. Choose a photo from the gallery instead.</p>' : how}
      <div class="cc-btns"><button type="button" class="primary cc-galBtn">Choose from gallery</button>
        <button type="button" class="cc-retry">Try again</button></div></div>`;
    $('.cc-back').onclick = () => finish('close');
    $('.cc-galBtn').onclick = () => finish('gallery');
    $('.cc-retry').onclick = () => showLive();
    $('.cc-galBtn').focus();
  }

  // -- the live view ----------------------------------------------------------
  function showLive() {
    live = true;
    root.innerHTML = `<div class="cc-cam">
      <video playsinline muted autoplay></video>
      <div class="cc-frame"><i></i><i></i><i></i><i></i></div>
      <div class="cc-top">
        <button type="button" class="cc-x">&lsaquo; Scan</button>
        <div class="cc-lens" title="Main back camera"><span class="cc-on">1&times;</span></div>
        <div class="cc-tr">
          <button type="button" class="cc-auto" aria-pressed="false" hidden title="Shoot on its own when the phone is level and still">Auto</button>
          <button type="button" class="cc-help" aria-label="Tips">?</button>
        </div>
      </div>
      <div class="cc-cue" hidden aria-live="polite"><b></b><span></span><small></small></div>
      <div class="cc-lvl" hidden><span class="cc-dial"><b></b></span><span class="cc-lvlTxt">Level</span></div>
      <div class="cc-bot">
        <button type="button" class="cc-gal"><span class="cc-t">${GALLERY_ICON}</span>Gallery</button>
        <button type="button" class="cc-shutter" aria-label="Take photo"><svg class="cc-ring" viewBox="0 0 84 84" aria-hidden="true"><circle cx="42" cy="42" r="40" pathLength="100" stroke-dasharray="0 100"/></svg></button>
        <span class="cc-hint" aria-live="polite">Card inside the frame</span>
      </div>
      <div class="cc-flash"></div>
      <div class="cc-sheetWrap" hidden>
        <div class="cc-scrim"></div>
        <div class="cc-sheet" role="dialog" aria-label="Tips">
          <div class="cc-mascotRow"><img src="${MASCOT}" alt=""><h3>For a sharp, true photo</h3></div>
          <div class="cc-tip"><span class="cc-ic">&#9645;</span><span>Lay the card flat<small>on a plain, dark surface</small></span></div>
          <div class="cc-tip"><span class="cc-ic">&#10005;</span><span>Out of curved toploaders<small>a penny sleeve is fine</small></span></div>
          <div class="cc-tip"><span class="cc-ic">&#9728;</span><span>Avoid glare<small>light from the side, not above</small></span></div>
          <div class="cc-tip"><span class="cc-ic">&#9673;</span><span>Hold it flat and still<small>follow the arrow until it’s level; Auto shoots on its own and keeps the sharpest frame</small></span></div>
          <div class="cc-tip"><span class="cc-ic">1&times;</span><span>Use 1&times; or 2&times;, never 0.5&times;<small>the wide lens bends the edges</small></span></div>
          ${window.ImageCapture ? '' : '<p class="cc-note">On this phone the in-app camera takes a smaller photo than the Camera app. For the finest reading, use a flatbed scan or choose from gallery.</p>'}
          <button type="button" class="primary cc-gotIt">Got it</button>
        </div>
      </div></div>`;
    video = $('video');
    $('.cc-x').onclick = () => finish('close');
    $('.cc-gal').onclick = () => finish('gallery');
    $('.cc-shutter').onclick = () => (armedAt ? disarm() : arm(false));
    auto = store(true, null, AUTO_KEY) !== '1';
    $('.cc-auto').setAttribute('aria-pressed', String(auto));
    $('.cc-auto').onclick = () => {
      auto = !auto; store(false, auto ? '0' : '1', AUTO_KEY);
      $('.cc-auto').setAttribute('aria-pressed', String(auto));
      if (!auto && armedAuto) disarm();
      hint();
    };
    $('.cc-help').onclick = showTips;
    $('.cc-gotIt').onclick = hideTips;
    $('.cc-scrim').onclick = hideTips;
    if (!store(true)) showTips(); else $('.cc-shutter').focus();
    mot = { last: null, spd: null, stillAt: 0, level: false, heard: false, gyro: false, hist: null };
    armedAt = 0; softTries = 0; noticeUntil = 0;
    delete info.softTries;
    startLevel();
    startCamera();
    cancelAnimationFrame(loopId); loopId = requestAnimationFrame(loop);
  }

  function showTips() { const w = $('.cc-sheetWrap'); if (!w) return; w.hidden = false; $('.cc-gotIt').focus(); }
  function hideTips() {
    const w = $('.cc-sheetWrap'); if (!w) return;
    w.hidden = true; store(false, '1');
    const s = $('.cc-shutter'); if (s) s.focus();
  }

  async function startCamera() {
    stopStream();
    const mine = gen;
    const stale = () => !root || !live || mine !== gen;
    let s;
    try {
      s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, ...RES } });
      if (stale()) { s.getTracks().forEach((t) => t.stop()); return; }
      // labels only become readable once a camera has been allowed, so pick now
      const want = await mainBackCamera();
      const have = s.getVideoTracks()[0].getSettings().deviceId;
      if (want && want !== have) {
        s.getTracks().forEach((t) => t.stop());
        s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { deviceId: { exact: want }, ...RES } });
      }
      if (stale()) { s.getTracks().forEach((t) => t.stop()); return; }
    } catch (e) {
      if (!stale()) showRefused(e && e.name);
      return;
    }
    stream = s; track = s.getVideoTracks()[0];
    video.srcObject = s;
    try { await video.play(); } catch (e) { /* autoplay+muted normally plays; a tap will if not */ }
    const st = track.getSettings ? track.getSettings() : {};
    Object.assign(info, { label: track.label || null, deviceId: st.deviceId || null, width: st.width || null, height: st.height || null });
    setUpZoom();
    // keep refocusing on its own where the browser lets us say so (Chrome on Android)
    try {
      const fm = (track.getCapabilities ? track.getCapabilities() : {}).focusMode || [];
      if (fm.includes('continuous')) track.applyConstraints({ advanced: [{ focusMode: 'continuous' }] }).catch(() => {});
    } catch (e) { /* not offered */ }
  }

  // The main back lens. iPhone names it exactly "Back Camera"; "Back Dual Wide
  // Camera" and "Back Triple Camera" are virtual devices that switch to the
  // ultra-wide on their own up close, so they're avoided. Android names lenses
  // "camera2 0, facing back" and the lowest number is the main one. With no
  // readable labels, keep whatever facingMode gave.
  async function mainBackCamera() {
    let cams = [];
    try { cams = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput' && d.label); } catch (e) { return null; }
    const back = cams.filter((d) => /back|rear|environment/i.test(d.label));
    const plain = back.filter((d) => !/ultra|wide|dual|triple|tele|macro|depth|infrared/i.test(d.label));
    if (!plain.length) return null;
    const num = (d) => { const m = d.label.match(/(\d+)/); return m ? +m[1] : 99; };
    plain.sort((a, b) => num(a) - num(b));
    return plain[0].deviceId;
  }

  // 1x / 2x. Only where the browser exposes zoom (Chrome on Android); elsewhere
  // a plain "1x" label, and never a 0.5x.
  function setUpZoom() {
    const lens = $('.cc-lens'); if (!lens || !track) return;
    const caps = track.getCapabilities ? track.getCapabilities() : {};
    const z = caps.zoom;
    info.zoomRange = z ? [z.min, z.max] : null;
    info.zoom = 1;
    if (!z || !(z.max >= 2)) { lens.innerHTML = '<span class="cc-on">1&times;</span>'; return; }
    lens.innerHTML = '<button type="button" data-z="1">1&times;</button><button type="button" data-z="2">2&times;</button>';
    lens.onclick = (e) => { const b = e.target.closest('button'); if (b) setZoom(+b.dataset.z); };
    setZoom(2);
  }
  function setZoom(z) {
    if (!track || !info.zoomRange) return;
    const v = Math.min(info.zoomRange[1], Math.max(info.zoomRange[0], z));
    track.applyConstraints({ advanced: [{ zoom: v }] }).then(() => {
      info.zoom = v;
      root && root.querySelectorAll('.cc-lens button').forEach((b) => b.classList.toggle('cc-on', +b.dataset.z === z));
    }).catch(() => { /* this camera refused it; stay as it was */ });
  }

  // -- the bubble level ---------------------------------------------------------
  // Pointing down at a card on a table, the phone lies flat: beta (front-back
  // tilt) and gamma (left-right) are both about 0. Their combined size is the
  // tilt; a light low-pass filter keeps the bubble from jittering.
  function startLevel() {
    filt = { b: null, g: null };
    let heard = false;
    on(window, 'deviceorientation', (e) => {
      if (e.beta == null || e.gamma == null || !root) return;
      heard = true; info.levelSensor = true;
      if (!mot.heard) { mot.heard = true; const a = $('.cc-auto'); if (a) a.hidden = false; }
      trackMotion(e);
      filt.b = filt.b == null ? e.beta : filt.b * 0.75 + e.beta * 0.25;
      filt.g = filt.g == null ? e.gamma : filt.g * 0.75 + e.gamma * 0.25;
      showTilt(filt.b, filt.g);
    });
    // the gyroscope reports how fast the phone turns directly, with far less
    // jitter than working it out from the angles, so it is used when present
    on(window, 'devicemotion', (e) => {
      const r = e.rotationRate;
      if (!r || r.alpha == null || r.beta == null || r.gamma == null || !root) return;
      mot.gyro = true; info.stillSensor = 'gyro';
      feedSpeed(Math.hypot(r.alpha, r.beta, r.gamma), 0.3);
    });
    // no sensor (a laptop), or motion refused: no level, and a neutral shutter
    const giveUp = () => {
      clearTimeout(levelTimer);
      levelTimer = setTimeout(() => {
        if (heard || !root) return;
        info.levelSensor = false;
        const l = $('.cc-lvl'); if (l) l.hidden = true;
        hint();
      }, 1500);
    };
    if (motionAsk) motionAsk.then(giveUp); else giveUp();   // iOS: time it from the answer
  }

  function showTilt(b, g) {
    const cam = $('.cc-cam'); if (!cam) return;
    const tilt = Math.hypot(b, g), level = tilt <= LEVEL_DEG;
    let x = g / FULL_SCALE_DEG * BUBBLE_TRAVEL_PX, y = b / FULL_SCALE_DEG * BUBBLE_TRAVEL_PX;
    const r = Math.hypot(x, y);
    if (r > BUBBLE_TRAVEL_PX) { x *= BUBBLE_TRAVEL_PX / r; y *= BUBBLE_TRAVEL_PX / r; }
    $('.cc-lvl').hidden = false;
    $('.cc-dial b').style.transform = `translate(calc(-50% + ${x.toFixed(1)}px), calc(-50% + ${y.toFixed(1)}px))`;
    cam.classList.toggle('cc-level', level);
    cam.classList.toggle('cc-tilted', !level);
    mot.level = level;
    const d = tiltWay(b, g);
    const cue = $('.cc-cue');
    cue.hidden = level;
    if (!level) {
      cue.querySelector('b').textContent = d.arrow;
      cue.querySelector('span').textContent = d.label;
      cue.querySelector('small').textContent = `${Math.round(tilt)}° off flat`;
    }
    $('.cc-lvlTxt').textContent = !level ? `${d.arrow} ${d.label}`
      : `Level · ${tilt.toFixed(1)}° · ${mot.stillAt ? 'steady' : 'moving'}`;
    hint();
  }

  // Which way to tip the phone to bring it flat, in plain words (user decision
  // 2026-12-02: "tilt forward, tilt backward, tilt left, tilt right").
  // Held over a card in portrait: beta > 0 means the top edge is raised, so it
  // needs tipping forward (top away from you); gamma > 0 means the right edge is
  // down, so it needs tipping left. The bigger axis always shows; the other only
  // when it is a real part of the tilt, so the cue doesn't flicker between words.
  function tiltWay(b, g) {
    const big = Math.max(Math.abs(b), Math.abs(g));
    const need = Math.max(1, big * 0.4);
    const fb = Math.abs(b) >= need ? (b > 0 ? 'forward' : 'backward') : '';
    const lr = Math.abs(g) >= need ? (g > 0 ? 'left' : 'right') : '';
    const ARROWS = { forward: '↑', backward: '↓', left: '←', right: '→',
      'forward left': '↖', 'forward right': '↗', 'backward left': '↙', 'backward right': '↘' };
    const key = [fb, lr].filter(Boolean).join(' ');
    return { arrow: ARROWS[key] || '', label: 'Tilt ' + [fb, lr].filter(Boolean).join(' & ') };
  }

  // Without a gyroscope: how fast the phone is turning, from how far its angles
  // moved over the last quarter second. Comparing back-to-back readings
  // instead (60 a second) turns each reading's small jitter into a large
  // speed, and a hand-held phone would never count as still.
  // Rocking (beta, gamma) and twisting flat on the spot (alpha) both smear the
  // picture, so all three count.
  function trackMotion(e) {
    if (mot.gyro) return;
    const t = performance.now(), hist = mot.hist || (mot.hist = []);
    hist.push({ t, a: e.alpha, b: e.beta, g: e.gamma });
    while (hist.length > 2 && t - hist[1].t >= 250) hist.shift();
    const L = hist[0], dt = t - L.t;
    if (dt < 120) return;
    const da = (e.alpha != null && L.a != null) ? ((e.alpha - L.a + 540) % 360) - 180 : 0;
    info.stillSensor = 'angles';
    feedSpeed(Math.hypot(e.beta - L.b, e.gamma - L.g, da) / dt * 1000, 0.5);
  }
  function feedSpeed(v, k) {
    mot.spd = mot.spd == null ? v : mot.spd * (1 - k) + v * k;
    info.speed = Math.round(mot.spd * 10) / 10;
    const t = performance.now();
    if (mot.watch) mot.peak = Math.max(mot.peak, mot.spd);
    if (mot.spd >= STILL_DPS) mot.stillAt = 0;
    else if (!mot.stillAt) mot.stillAt = t;
  }
  const stillFor = (now) => (mot.stillAt ? now - mot.stillAt : 0);

  // a message that outlasts the hint's own updates for a while (a soft photo)
  let noticeText = '', noticeUntil = 0;
  function notice(text, ms) {
    noticeText = text; noticeUntil = performance.now() + ms;
    hint();
    setTimeout(hint, ms + 20);
  }
  function hint() {
    const h = $('.cc-hint'); if (!h || capturing) return;   // capture() says its own
    if (performance.now() < noticeUntil) { h.textContent = noticeText; return; }
    const still = !!mot.stillAt;
    h.textContent = armedAt ? (mot.heard && !mot.level ? 'Hold it flat…' : 'Hold still…')
      : !mot.heard ? 'Card inside the frame'
      : auto ? (!mot.level ? 'Hold level · shoots on its own' : still ? 'Keep holding…' : 'Hold still to shoot')
      : (mot.level ? 'Ready' : 'Hold level to shoot');
  }
  function ring(p) {
    const c = root && root.querySelector('.cc-ring circle'); if (!c) return;
    const v = Math.max(0, Math.min(100, p * 100));
    c.setAttribute('stroke-dasharray', `${v.toFixed(1)} 100`);
  }

  // -- the steady shutter -------------------------------------------------------
  function arm(byAuto) {
    if (armedAt || capturing || !track || !video) return;
    armedAt = performance.now(); armedAuto = !!byAuto;
    const cam = $('.cc-cam'); if (cam) cam.classList.add('cc-armed');
    $('.cc-shutter').setAttribute('aria-label', 'Waiting for the phone to be still. Tap to cancel');
    hint();
  }
  function disarm() {
    armedAt = 0; armedAuto = false;
    if (!root) return;
    const cam = $('.cc-cam'); if (cam) cam.classList.remove('cc-armed');
    const s = $('.cc-shutter'); if (s) s.setAttribute('aria-label', 'Take photo');
    ring(0); hint();
  }

  // One loop for the live view: fills the ring, fires an armed shutter once
  // the phone settles, and arms it on its own in Auto.
  function loop() {
    if (!root || !live) return;
    loopId = requestAnimationFrame(loop);
    if (capturing) return;
    const now = performance.now(), sensor = mot.heard;
    const sheet = $('.cc-sheetWrap'), tipsOpen = !!(sheet && !sheet.hidden);
    if (!armedAt) {
      if (auto && sensor && mot.level && !tipsOpen && track) {
        const p = stillFor(now) / AUTO_HOLD_MS;
        ring(p);
        if (p >= 1) arm(true);
      } else ring(0);
      return;
    }
    const since = now - armedAt;
    let ready, p;
    if (!sensor) {                       // no sensor to ask: just let the press settle
      p = since / (SETTLE_MS + 200); ready = p >= 1;
    } else {
      p = Math.min(since / SETTLE_MS, stillFor(now) / STILL_MS);
      ready = since >= SETTLE_MS && stillFor(now) >= STILL_MS && (mot.level || since >= LEVEL_WAIT_MS);
    }
    if (since >= ARM_MAX_MS) ready = true;
    ring(ready ? 1 : Math.min(p, 0.95));
    if (ready) capture();
  }

  // -- taking the photo ---------------------------------------------------------
  // The burst comes first, always: it starts the moment the phone is still and
  // is over in half a second. A full photo (ImageCapture) is only tried after it,
  // and only where it is clearly bigger than the video (Chrome on Android) --
  // on an iPhone it comes back the same size as the video, and a beat late. It
  // is kept only if it arrived quickly and the phone didn't move while it was
  // being taken; otherwise the burst's sharpest frame is used. The flash and
  // "Got it" come at the very end, so nobody moves the phone too early.
  async function capture() {
    if (capturing || !track || !video) return;
    capturing = true;
    const t0 = performance.now();
    info.armedMs = armedAt ? Math.round(t0 - armedAt) : 0;
    info.auto = armedAuto;
    const shutter = $('.cc-shutter'); shutter.disabled = true;
    const cam = $('.cc-cam'); if (cam) cam.classList.add('cc-taking');
    const h = $('.cc-hint'); if (h) h.textContent = 'Hold still…';
    let blob = null;
    info.focusWaitMs = 0; info.soft = false;
    let shot = video.videoWidth ? await sharpestFrame(BURST_MS) : null;
    // Still and level isn't the same as in focus: a phone keeps refocusing its
    // video, and if it's hunting through the whole burst, every frame is soft
    // (the blurry Mega Dragonite, 2 Dec 2026). Give focus a moment to land.
    if (shot && shot.canvas && shot.ratio < BLUR_RATIO) {
      if (h) h.textContent = 'Focusing…';
      const tf = performance.now();
      shot = await sharpestFrame(FOCUS_WAIT_MS, shot);
      info.focusWaitMs = Math.round(performance.now() - tf);
    }
    info.burstMs = Math.round(performance.now() - t0);
    if (!root) return;
    if (shot && shot.canvas && shot.ratio < BLUR_RATIO) {
      info.soft = true;
      if (softTries < SOFT_TRIES) {
        // back to the live view to try again, rather than measure a blur. Only a
        // couple of times: a card with very little detail on it can read soft
        // however sharp it is, and must not leave anyone stuck here.
        softTries++;
        info.softTries = softTries;
        capturing = false; shutter.disabled = false;
        if (cam) cam.classList.remove('cc-taking');
        notice(armedAuto ? 'Blurry · trying again' : 'Blurry · tap to try again', 3000);
        disarm();
        return;
      }
    }
    const best = shot && shot.canvas;
    info.capture = null; info.photo = null;
    if (root && await photoIsBigger()) {
      const t1 = performance.now();
      mot.watch = true; mot.peak = mot.spd || 0;
      let photo = null;
      try {
        photo = await Promise.race([new ImageCapture(track).takePhoto(),
          new Promise((res) => setTimeout(() => res(null), PHOTO_WAIT_MS))]);
      } catch (e) { photo = null; }
      mot.watch = false;
      const ms = Math.round(performance.now() - t1), moved = mot.heard && mot.peak >= STILL_DPS * 1.5;
      info.photo = { ms, peak: Math.round(mot.peak * 10) / 10, kept: !!photo && !moved };
      if (photo && !moved) { blob = photo; info.capture = 'takePhoto'; }
    }
    if (!blob && best && root) {
      blob = await new Promise((res) => best.toBlob(res, 'image/jpeg', 0.92));
      info.capture = 'burst';
    }
    info.totalMs = Math.round(performance.now() - t0);
    if (!root) return;
    if (cam) cam.classList.remove('cc-taking');
    if (!blob) { capturing = false; shutter.disabled = false; disarm(); return; }
    // now it's safe to move: say so, then hand the photo over
    const flash = $('.cc-flash'); flash.classList.add('cc-go');
    if (h) h.textContent = 'Got it';
    try { navigator.vibrate && navigator.vibrate(30); } catch (e) { /* no vibration */ }
    await new Promise((res) => setTimeout(res, 180));
    if (!root) return;
    const file = new File([blob], `cheppy-${stamp()}.jpg`, { type: blob.type || 'image/jpeg' });
    // How this photo was taken travels with it, so the bench can keep it next
    // to the picture: a soft or odd photo can then be explained from what the
    // camera did, not guessed at from the pixels. Not the camera's deviceId --
    // a per-site identifier the bench has no use for.
    const capture = JSON.parse(JSON.stringify(info));
    delete capture.deviceId;
    capture.ios = isIOS;
    file.cheppyCapture = capture;
    finish('photo', file);
  }

  // Is a full photo worth waiting for? Only if the browser offers one clearly
  // bigger than the video it is already showing.
  async function photoIsBigger() {
    if (!window.ImageCapture || !track || !video) return false;
    try {
      const pc = await new ImageCapture(track).getPhotoCapabilities();
      const pw = Math.max((pc.imageWidth && pc.imageWidth.max) || 0, (pc.imageHeight && pc.imageHeight.max) || 0);
      const vw = Math.max(video.videoWidth, video.videoHeight);
      info.photoMax = pw || null;
      return pw > vw * PHOTO_GAIN;
    } catch (e) { return false; }
  }

  // Watch frames for `ms` and keep the sharpest. Each is scored on the card
  // only (the framed area), scaled down, by how strong its fine edges are: shake
  // and missed focus both soften them. Only a frame that beats the best so far
  // is copied out at full size. `prev` carries on from an earlier watch, so a
  // longer wait for focus keeps the best frame it already had.
  async function sharpestFrame(ms, prev) {
    const vw = video.videoWidth, vh = video.videoHeight;
    const r = cardRect(vw, vh);
    const k = Math.min(1, SCORE_PX / Math.max(r.w, r.h));
    const sm = document.createElement('canvas');
    sm.width = Math.max(16, Math.round(r.w * k)); sm.height = Math.max(16, Math.round(r.h * k));
    const sx = sm.getContext('2d', { willReadFrequently: true });
    const shot = prev || { canvas: null, score: -1, ratio: 0, scores: [], ratios: [] };
    const most = Math.ceil(BURST_MAX * ms / BURST_MS);
    let n = 0;
    const t0 = performance.now();
    while (n < most && (n === 0 || performance.now() - t0 < ms)) {
      await nextFrame();
      if (!root || !video || !video.videoWidth) return null;
      sx.drawImage(video, r.x, r.y, r.w, r.h, 0, 0, sm.width, sm.height);
      const sc = sharpness(sx.getImageData(0, 0, sm.width, sm.height));
      shot.scores.push(Math.round(sc.score));
      shot.ratios.push(Math.round(sc.ratio * 1000) / 1000);
      if (sc.score > shot.score) {
        shot.score = sc.score; shot.ratio = sc.ratio;
        if (!shot.canvas) { shot.canvas = document.createElement('canvas'); shot.canvas.width = vw; shot.canvas.height = vh; }
        shot.canvas.getContext('2d').drawImage(video, 0, 0, vw, vh);
      }
      n++;
    }
    info.burst = { frames: shot.scores.length, scores: shot.scores, ratios: shot.ratios,
                   best: Math.round(shot.score), bestRatio: Math.round(shot.ratio * 1000) / 1000, size: [vw, vh] };
    return shot;
  }

  // the next new video frame; never waits long, so a stalled camera can't hang the shutter
  function nextFrame() {
    return new Promise((res) => {
      const t = setTimeout(res, 150);
      const done = () => { clearTimeout(t); res(); };
      if (video && video.requestVideoFrameCallback) video.requestVideoFrameCallback(done);
      else requestAnimationFrame(done);
    });
  }

  // score: mean squared brightness step to the right and down neighbour, which
  // ranks frames of one burst. ratio: that over the frame's own brightness
  // variance, so a dull card and a busy one are judged alike -- out of focus is
  // a low ratio whatever is in the frame.
  function sharpness(img) {
    const d = img.data, w = img.width, h = img.height;
    const g = new Float32Array(w * h);
    let mean = 0;
    for (let i = 0, j = 0; j < g.length; i += 4, j++) {
      g[j] = d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114;
      mean += g[j];
    }
    mean /= g.length;
    let sum = 0, vsum = 0;
    for (let y = 0; y < h - 1; y++) {
      const o = y * w;
      for (let x = 0; x < w - 1; x++) {
        const v = g[o + x], dx = g[o + x + 1] - v, dy = g[o + x + w] - v;
        sum += dx * dx + dy * dy;
        vsum += (v - mean) * (v - mean);
      }
    }
    const n = (w - 1) * (h - 1), score = sum / n, variance = vsum / n;
    return { score, ratio: variance >= 1 ? score / variance : 1 };
  }

  // The on-screen card frame, in the video's own pixels (the video fills the
  // screen with object-fit: cover, so part of it is cropped off).
  function cardRect(vw, vh) {
    const fr = $('.cc-frame'), ve = video;
    if (!fr || !ve) return { x: 0, y: 0, w: vw, h: vh };
    const f = fr.getBoundingClientRect(), v = ve.getBoundingClientRect();
    const s = Math.max(v.width / vw, v.height / vh);
    const ox = v.left + (v.width - vw * s) / 2, oy = v.top + (v.height - vh * s) / 2;
    let x = (f.left - ox) / s, y = (f.top - oy) / s;
    const x2 = Math.min(vw, x + f.width / s), y2 = Math.min(vh, y + f.height / s);
    x = Math.max(0, x); y = Math.max(0, y);
    const w = x2 - x, h = y2 - y;
    if (!(w > 32 && h > 32)) return { x: 0, y: 0, w: vw, h: vh };
    return { x, y, w, h };
  }

  window.CheppyCamera = { supported, open, close: () => finish('close'), info };
})();

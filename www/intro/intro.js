/* Saks Art introduction: a brush paints the logo, then the homepage is revealed.
 * A canvas replay of the site's original Flash intro; the motion, images and music
 * come from that file (see timeline.js and tools/extract_flash_intro.py).
 *
 * Plays once per browser session on the homepage; "#intro" in the URL or
 * SaksIntro.play() replays it. Skipped for visitors who ask for reduced motion.
 */
(function () {
  var data = window.SAKS_INTRO;
  var base = (document.currentScript && document.currentScript.src.replace(/[^\/]*$/, '')) || 'intro/';
  var HOLD = 900;   // ms the finished logo stays before the homepage appears
  var FADE = 900;   // ms cross-fade to the homepage
  var active = null;

  function seen() { try { return sessionStorage.getItem('saksIntroSeen'); } catch (e) { return null; } }
  function markSeen() { try { sessionStorage.setItem('saksIntroSeen', '1'); } catch (e) {} }

  function loadImages(done) {
    var names = {}, left = 0, images = {};
    for (var id in data.chars) if (data.chars[id].img) names[data.chars[id].img] = 1;
    for (var n in names) {
      left++;
      var im = new Image();
      im.onload = im.onerror = function () { if (--left === 0) done(images); };
      im.src = base + n;
      images[n] = im;
    }
  }

  function lerp(a, b, t) { return a + (b - a) * t; }

  // Draw the display list for a fractional frame position, easing between the
  // original 12 fps keyframes so the brush moves smoothly.
  function draw(ctx, images, pos, scale) {
    var i = Math.min(Math.floor(pos), data.frames.length - 1), t = pos - i;
    var cur = data.frames[i], next = data.frames[Math.min(i + 1, data.frames.length - 1)];
    var nextBy = {};
    for (var k = 0; k < next.length; k++) nextBy[next[k][0]] = next[k];
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, data.width, data.height);

    var clipUntil = 0, clipped = false;
    for (k = 0; k < cur.length; k++) {
      var e = cur[k], depth = e[0], ch = data.chars[e[1]], m = e[2], alpha = e[3];
      var n = nextBy[depth];
      if (n && n[1] === e[1]) {
        m = m.map(function (v, j) { return lerp(v, n[2][j], t); });
        alpha = lerp(alpha, n[3], t);
      }
      if (clipped && depth > clipUntil) { ctx.restore(); clipped = false; }
      if (e[4]) {                       // this rectangle masks everything up to depth e[4]
        ctx.save();
        ctx.transform(m[0], m[1], m[2], m[3], m[4], m[5]);
        ctx.beginPath();
        ctx.rect(ch.x, ch.y, ch.w, ch.h);
        ctx.setTransform(scale, 0, 0, scale, 0, 0);
        ctx.clip();
        clipped = true; clipUntil = e[4];
        continue;
      }
      if (!ch.img || !images[ch.img].naturalWidth) continue;
      ctx.save();
      ctx.transform(m[0], m[1], m[2], m[3], m[4], m[5]);
      ctx.globalAlpha = alpha;
      ctx.drawImage(images[ch.img], ch.x, ch.y, ch.w, ch.h);
      ctx.restore();
    }
    if (clipped) ctx.restore();
  }

  function play(opts) {
    if (active || !data) return;
    opts = opts || {};
    markSeen();

    var overlay = document.createElement('div');
    overlay.id = 'saks-intro';
    overlay.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:1000;background:#fff;' +
      'display:flex;align-items:center;justify-content:center;opacity:1;transition:opacity ' + FADE + 'ms ease;';
    var canvas = document.createElement('canvas');
    var dpr = Math.min(window.devicePixelRatio || 1, 3);
    canvas.width = Math.round(data.width * dpr);
    canvas.height = Math.round(data.height * dpr);
    canvas.style.cssText = 'width:' + data.width + 'px;max-width:100%;height:auto;';
    overlay.appendChild(canvas);

    var linkCss = 'position:absolute;bottom:18px;font:12px Arial,Helvetica,sans-serif;color:#723d38;' +
      'background:none;border:0;padding:4px 8px;cursor:pointer;';
    var skip = document.createElement('button');
    skip.type = 'button';
    skip.textContent = 'Skip introduction';
    skip.style.cssText = linkCss + 'right:18px;';
    var soundHint = document.createElement('button');
    soundHint.type = 'button';
    soundHint.textContent = '♪ Click for music';
    soundHint.style.cssText = linkCss + 'left:18px;display:none;';
    overlay.appendChild(skip);
    overlay.appendChild(soundHint);
    (document.body || document.documentElement).appendChild(overlay);

    var ctx = canvas.getContext('2d');
    var audio = new Audio(base + 'music.mp3');
    audio.preload = 'auto';
    var start = null, raf = null, finished = false;
    var total = (data.frames.length - 1) / data.fps * 1000;

    function elapsed() { return start === null ? 0 : performance.now() - start; }

    // Browsers only allow sound after the visitor has interacted with the page,
    // so the music may need a click; it joins in at the right moment either way.
    function startMusic() {
      try { audio.currentTime = Math.min(elapsed() / 1000, audio.duration || 1e9); } catch (e) {}
      var p = audio.play();
      if (p && p.then) {
        p.then(function () { soundHint.style.display = 'none'; })
         .catch(function () { if (!finished) soundHint.style.display = 'block'; });
      }
    }

    function fadeMusic(ms) {
      var v0 = audio.volume, t0 = performance.now();
      (function step() {
        var k = Math.min(1, (performance.now() - t0) / ms);
        audio.volume = v0 * (1 - k);
        if (k < 1) requestAnimationFrame(step); else audio.pause();
      })();
    }

    function finish(skipped) {
      if (finished) return;
      finished = true;
      cancelAnimationFrame(raf);
      skip.style.display = soundHint.style.display = 'none';
      overlay.style.pointerEvents = 'none';
      overlay.style.transitionDuration = (skipped ? 300 : FADE) + 'ms';
      overlay.style.opacity = '0';
      if (skipped) fadeMusic(300);        // otherwise the music plays out its last few seconds
      setTimeout(function () {
        if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
        active = null;
      }, (skipped ? 300 : FADE) + 50);
    }

    function tick() {
      var ms = elapsed();
      draw(ctx, images, Math.min(ms, total) / 1000 * data.fps, dpr);
      if (ms >= total + HOLD) { finish(false); return; }
      raf = requestAnimationFrame(tick);
    }

    var images;
    overlay.addEventListener('click', function (ev) {
      if (ev.target === skip) { finish(true); return; }
      if (audio.paused && !finished) startMusic();
    });
    document.addEventListener('keydown', function onKey(ev) {
      if (ev.key === 'Escape') { finish(true); document.removeEventListener('keydown', onKey); }
    });

    active = { finish: finish };
    loadImages(function (loaded) {
      images = loaded;
      if (finished) return;
      if (typeof opts.frame === 'number') {      // still frame, for testing
        draw(ctx, images, opts.frame, dpr);
        return;
      }
      start = performance.now();
      startMusic();
      tick();
    });
  }

  window.SaksIntro = { play: play };

  var forced = /(^|[#&?])intro\b/.test(location.hash + location.search);
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var m = /[?&]introframe=([\d.]+)/.exec(location.search);
  if (m) play({ frame: parseFloat(m[1]) });
  else if (forced || (!seen() && !reduced)) play();
})();

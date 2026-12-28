/* Pinout: Kiteline from behind, the right way up, drawn from the enclosure's own 3D model. It turns a little with the pointer.
   The flat drawing in the page shows until this is ready, wherever this cannot run, and on paper.
   Needs three.js r128: the copy beside the page, or jsDelivr's where there is none (this file opened by itself).
   Millimetres throughout: the unit stands on the table (y = 0) with its socket facing +z; x = 0 is the middle of the socket.
   src/check.py sets window.__klTest: no opening move, one screen pixel per pixel, and KLPin.view.frame() to ask for a given frame. */
window.KLPin = (function () {
  'use strict';
  const LOCAL = 'three.min.js', CDN = 'https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js';
  const SRI = 'sha384-CI3ELBVUz9XQO+97x6nwMDPosPR5XvsxW2ua7N1Xeygeh1IxtgqtCkGfQY9WWdHu';
  const SIGNAL = ['VBAT', 'GND', 'RX', 'CTS', 'unused', 'GND', 'TX', 'RTS'];
  const quiet = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const api = { onpick: null, start: start, light: light, warm: warm };
  const SLOW = 6000;                     // a wait longer than this many milliseconds gets the flat drawing after all
  let asked = false, view = null, lit = '', can, loading = null;

  function script(src, sri) {
    return new Promise(function (ok, no) {
      const tag = document.createElement('script');
      tag.src = src; if (sri) { tag.integrity = sri; tag.crossOrigin = 'anonymous'; }
      tag.onload = function () { if (window.THREE) ok(window.THREE); else no(new Error('three.js did not start')); };
      tag.onerror = function () { tag.remove(); no(new Error('three.js did not load')); };
      document.head.appendChild(tag);
    });
  }
  function three() { return window.THREE ? Promise.resolve(window.THREE) : script(LOCAL).catch(function () { return script(CDN, SRI); }); }

  /* For each of four meshes: two 32-bit counts (corners, triangles); the corners' x, y and z as 16-bit steps from the corner before,
     in hundredths of a millimetre; then one number per triangle corner, 7 bits to a byte: 0 takes the next unused corner,
     n the corner n places back from the newest one used so far. Where the top bit of the triangle count is set, one more byte
     per corner follows: its shade, from 0 (shut in) to 255 (open to the sky). */
  function unpack(text) {
    const bin = atob(text.replace(/\s+/g, '')), bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer().then(function (buffer) {
      const data = new DataView(buffer), out = {}; let at = 0;
      ['top', 'bottom', 'hdrBody', 'hdrPins'].forEach(function (name) {
        const corners = data.getUint32(at, true); let triangles = data.getUint32(at + 4, true); const shaded = triangles >= 0x80000000;
        if (shaded) triangles -= 0x80000000;
        const pos = new Float32Array(corners * 3), idx = new Uint16Array(triangles * 3); let newest = -1;
        at += 8;
        for (let axis = 0; axis < 3; axis++) for (let k = 0, sum = 0; k < corners; k++, at += 2) { sum += data.getInt16(at, true); pos[k * 3 + axis] = sum / 100; }
        for (let k = 0; k < triangles * 3; k++) {
          let n = 0, shift = 0, byte;
          do { byte = data.getUint8(at++); n |= (byte & 127) << shift; shift += 7; } while (byte & 128);
          idx[k] = n ? newest + 1 - n : ++newest;
        }
        out[name] = { pos: pos, idx: idx };
        if (shaded) { out[name].shade = new Uint8Array(buffer.slice(at, at + corners)); at += corners; }
      });
      return out;
    });
  }

  function canDraw() {
    try {
      const gl = document.createElement('canvas').getContext('webgl2') || document.createElement('canvas').getContext('webgl');
      if (!gl) return false;
      const give = gl.getExtension('WEBGL_lose_context'); if (give) give.loseContext();
      return true;
    } catch (e) { return false; }
  }

  function able() { if (can === undefined) can = !!window.DecompressionStream && canDraw(); return can; }      // nothing is fetched where it could not be shown
  // The library and the unpacked model, fetched once. A failed try is forgotten, so the next call tries again.
  function ready() {
    const data = document.getElementById('kl-model');
    if (!loading) { loading = Promise.all([three(), unpack(data.textContent)]); loading.catch(function () { loading = null; }); }
    return loading;
  }
  // Called once the page has settled: Pinout is the page most readers come for, so what its picture needs is fetched ahead of the click.
  function warm() { if (!view && !asked && document.getElementById('kl-model') && able()) ready().catch(function () {}); }

  // Called each time the Pinout page is shown. The first call fetches and builds; later ones only redraw.
  // While the picture loads, its place stays empty: the flat drawing would only flash by. It shows where 3D cannot be drawn,
  // if the fetch fails, or if the wait gets long.
  function start() {
    const fig = document.getElementById('rear'), data = document.getElementById('kl-model');
    if (view) { view.resize(); return; }
    if (asked || !fig || !data) return;
    asked = true;
    if (!able()) return;
    fig.classList.add('wait');
    const flat = function () { fig.classList.remove('wait'); }, late = setTimeout(flat, SLOW);
    ready().then(function (got) {
      // the page itself is painted first, so the click answers at once; the picture is built in the frame after
      requestAnimationFrame(function () { setTimeout(function () {
        try { view = build(got[0], got[1], fig); } catch (e) { view = null; }
        clearTimeout(late);
        if (view) { fig.classList.add('live'); view.light(lit); if (window.__klTest) api.view = view; }
        flat();
      }, 0); });
    }).catch(function () { clearTimeout(late); flat(); });
  }
  function light(n) { lit = n || ''; if (view) view.light(lit); }

  function build(THREE, model, fig) {
    const root = fig.querySelector('.rear3d');
    const canvas = document.createElement('canvas'), names = document.createElement('div');
    canvas.setAttribute('aria-hidden', 'true'); names.className = 'pins3d';
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true, preserveDrawingBuffer: !!window.__klTest }); } catch (e) { return null; }
    root.appendChild(canvas); root.appendChild(names);

    const lin = hex => new THREE.Color(hex).convertSRGBToLinear();
    const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
    const ease = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
    const V = (x, y, z) => new THREE.Vector3(x, y, z), RAD = Math.PI / 180;
    const MM = 1.6 / 74.65;                       // millimetres to scene units: the studio keeps the scale of the other Kiteline scenes

    // ---------- renderer and studio, as in the product page's scenes. The page shows through wherever nothing is drawn. ----------
    renderer.setPixelRatio(window.__klTest ? 1 : Math.min(window.devicePixelRatio || 1, 2)); renderer.setClearColor(0x000000, 0);
    renderer.outputEncoding = THREE.sRGBEncoding; renderer.toneMapping = THREE.NoToneMapping;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
    const scene = new THREE.Scene(), FOV = 24;
    const camera = new THREE.PerspectiveCamera(FOV, 4 / 3, 0.05, 80);
    scene.add(new THREE.HemisphereLight(lin(0xFFFBF5), lin(0xEFB78E), 0.55));
    const sun = new THREE.DirectionalLight(lin(0xFFF3E4), 0.95);
    sun.position.set(-3.4, 6.2, 4.4); sun.target.position.set(0, 0, -0.2); scene.add(sun.target);
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -1.9, right: 1.9, top: 1.9, bottom: -1.9, near: 0.5, far: 18 });
    sun.shadow.radius = 4; sun.shadow.bias = -0.0003; sun.shadow.normalBias = 0.004; scene.add(sun);
    const fill = new THREE.DirectionalLight(lin(0xFFE4CC), 0.32); fill.position.set(3, 1.6, 2.5); scene.add(fill);
    {
      const pmrem = new THREE.PMREMGenerator(renderer), env = new THREE.Scene();
      env.add(new THREE.Mesh(new THREE.SphereGeometry(30, 32, 16), new THREE.MeshBasicMaterial({ color: lin(0xF3E4D4).multiplyScalar(0.4), side: THREE.BackSide })));
      const soft = (w, h, pos, col, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(col).multiplyScalar(k), side: THREE.DoubleSide })); m.position.copy(pos); m.lookAt(0, 0, 0); env.add(m); };
      soft(7, 5, V(-6, 8, 5), 0xffffff, 3.6); soft(6, 4, V(8, 5, -4), 0xFFE0C2, 1.8); soft(10, 3, V(0, 2, -12), 0xFFF6EE, 0.9); soft(8, 3, V(2, 3, 12), 0xFFF2E6, 1.2);
      scene.environment = pmrem.fromScene(env, 0.04).texture; pmrem.dispose();
    }
    // the table is the page itself: all that is drawn of it is the shadow that falls on it
    { const m = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), new THREE.ShadowMaterial({ color: lin(0x8A552F), opacity: 0.3, transparent: true })); m.rotation.x = -Math.PI / 2; m.position.y = 0.0004; m.receiveShadow = true; scene.add(m); }

    // ---------- Kiteline: the enclosure's two shells and the socket's header, from the STEP model ----------
    const geo = (m, floor = 0.1) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(m.pos, 3)); g.setIndex(new THREE.BufferAttribute(m.idx, 1)); g.computeVertexNormals();
      if (m.shade) { const c = new Float32Array(m.shade.length * 3); for (let i = 0; i < m.shade.length; i++) c[i * 3] = c[i * 3 + 1] = c[i * 3 + 2] = floor + (1 - floor) * m.shade[i] / 255; g.setAttribute('color', new THREE.BufferAttribute(c, 3)); }
      return g; };
    const unit = new THREE.Group(); unit.scale.setScalar(MM); unit.position.y = 0.001; scene.add(unit);
    const solid = (g, mat) => { const m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true; unit.add(m); return m; };
    const WHITE = new THREE.MeshStandardMaterial({ color: lin(0xADB3B6), roughness: 0.9, metalness: 0, envMapIntensity: 1, vertexColors: true });
    solid(geo(model.top, 0.3), WHITE); solid(geo(model.bottom, 0.3), WHITE);
    solid(geo(model.hdrBody), new THREE.MeshStandardMaterial({ color: new THREE.Color(0.016, 0.016, 0.019), roughness: 0.45, metalness: 0, envMapIntensity: 0.6 }));
    solid(geo(model.hdrPins), new THREE.MeshStandardMaterial({ color: new THREE.Color(0.83, 0.62, 0.22), roughness: 0.3, metalness: 0.75, envMapIntensity: 1 }));

    // ---------- the eight pins: where each pocket is, its light, and its name ----------
    // Circuits 1 to 4 are the row next to the board, which is the upper row with the unit the right way up; the latch is underneath.
    const SY = 5.885, FACE = 29.11, MOUTH = 28.45, WIDE = 12.9;             // the socket's middle height, the enclosure's rear face, the header's own face, the mouth's width
    const RING = new THREE.RingGeometry(1.2 * Math.SQRT2, 1.5 * Math.SQRT2, 4, 1, Math.PI / 4), VEIL = new THREE.PlaneGeometry(2.4, 2.4), APRICOT = lin(0xF7C28F);
    const PINS = [1, 2, 3, 4, 5, 6, 7, 8].map(function (n) {
      const p = { n: n, x: [-4.5, -1.5, 1.5, 4.5][(n - 1) % 4], y: SY + (n < 5 ? 1.5 : -1.5), upper: n < 5, glow: 0 };
      // its light: a frame round the pocket's mouth and a veil over it, both in the page's highlight colour
      p.lamp = new THREE.Group(); p.lamp.position.set(p.x, p.y, MOUTH + 0.04); p.lamp.visible = false; unit.add(p.lamp);
      p.ring = new THREE.MeshBasicMaterial({ color: APRICOT, transparent: true, opacity: 0, toneMapped: false, depthWrite: false });
      p.veil = new THREE.MeshBasicMaterial({ color: APRICOT, transparent: true, opacity: 0, toneMapped: false, depthWrite: false });
      p.lamp.add(new THREE.Mesh(RING, p.ring), new THREE.Mesh(VEIL, p.veil));
      p.mouth = V(p.x, p.y, FACE); p.at = V(p.x, p.upper ? SY + 4.75 : -0.35, FACE);
      p.el = document.createElement('button'); p.el.type = 'button'; p.el.className = 'pn'; p.el.setAttribute('data-pin', n);
      p.el.setAttribute('aria-label', 'Pin ' + n + ', ' + SIGNAL[n - 1]); p.el.innerHTML = '<b>' + n + '</b><span>' + SIGNAL[n - 1] + '</span>';
      const pick = function () { if (api.onpick) api.onpick(String(n)); };
      p.el.addEventListener('mouseenter', pick); p.el.addEventListener('focus', pick); p.el.addEventListener('click', pick);
      names.appendChild(p.el);
      return p;
    });

    // ---------- camera: first the whole unit from behind and above, then close on the socket. After that it follows the pointer. ----------
    const REST = { yaw: 0, pitch: 13 }, REACH = { yaw: 27, up: 15, down: 9 };
    const FAR = { look: V(0, 8, -2), dist: 250, yaw: 18, pitch: 26 }, NEAR = V(0, SY + 2.2, FACE - 2);
    const cur = { yaw: REST.yaw, pitch: REST.pitch }, aim = { yaw: REST.yaw, pitch: REST.pitch };
    const INTRO = quiet || window.__klTest ? 0 : 1.7;
    let w = 0, h = 0, T = INTRO ? 0 : 1, t0 = 0, last = 0, running = false, gone = false, held = false, posed = false, scale = 1;
    const look = V(0, 0, 0), spot = V(0, 0, 0);
    function frameCamera() {
      const k = ease(T), half = Math.tan(FOV * RAD / 2);
      // close enough that the socket's mouth is a good third of the picture, and never too small to read
      const near = h / (2 * half * (Math.max(0.36 * w, 168) / WIDE)), far = Math.max(FAR.dist, 62 / (half * (w / h)));
      const dist = lerp(far, near, k), yaw = lerp(FAR.yaw, cur.yaw, k) * RAD, pitch = lerp(FAR.pitch, cur.pitch, k) * RAD;
      scale = h / (2 * half * near);                                      // pixels to a millimetre at the socket, once the camera is home
      // the socket sits a little below the middle, so the lid shows above it; in a small picture, no lower than leaves room for the bottom row's names
      NEAR.y = Math.min(SY + 2.2, (h / 2 - 48) / scale - 0.35);
      look.lerpVectors(FAR.look, NEAR, k);
      camera.position.set(look.x + dist * Math.sin(yaw) * Math.cos(pitch), look.y + dist * Math.sin(pitch), look.z + dist * Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(MM);
      camera.lookAt(look.x * MM, look.y * MM, look.z * MM); camera.updateMatrixWorld(); camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
    }
    function place() {
      const show = clamp((T - 0.72) / 0.28), size = clamp(scale * 3 * 0.3, 11, 15);
      names.style.fontSize = size + 'px';
      for (const p of PINS) {
        spot.copy(p.at).multiplyScalar(MM).project(camera);
        p.sx = (spot.x + 1) * w / 2; p.sy = (1 - spot.y) * h / 2;
        p.el.style.transform = 'translate(' + p.sx.toFixed(1) + 'px,' + p.sy.toFixed(1) + 'px) translate(-50%,' + (p.upper ? '-100%' : '0') + ')';
        p.el.style.opacity = show;
        spot.copy(p.mouth).multiplyScalar(MM).project(camera); p.mx = (spot.x + 1) * w / 2; p.my = (1 - spot.y) * h / 2;
      }
    }
    function size() {
      w = root.clientWidth; h = root.clientHeight; if (!w || !h) return false;
      renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); return true;
    }
    function draw() { if (!w || !h) return; frameCamera(); place(); renderer.render(scene, camera); }      // nothing to draw while the page is put away
    function loop(now) {
      if (gone) return;
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016); last = now;
      if (T < 1 && !posed) T = Math.min(1, (now - t0) / 1000 / INTRO);
      const k = 1 - Math.exp(-dt * 9); let busy = T < 1 && !posed;
      for (const key of ['yaw', 'pitch']) { const d = aim[key] - cur[key]; if (Math.abs(d) > 0.02) { cur[key] += d * k; busy = true; } else cur[key] = aim[key]; }
      for (const p of PINS) { const to = lit === String(p.n) ? 1 : 0, d = to - p.glow; if (Math.abs(d) > 0.01) { p.glow += d * Math.min(1, dt * 14); busy = true; } else p.glow = to; shine(p); }
      draw();
      if (busy) requestAnimationFrame(loop); else running = false;
    }
    function shine(p) { p.ring.opacity = p.glow; p.veil.opacity = p.glow * 0.38; p.lamp.visible = p.glow > 0.01; }
    function wake() { if (running || gone || !w) return; running = true; last = performance.now(); requestAnimationFrame(loop); }

    // the pointer: where it is over the picture is where the eye goes, and the pocket under it lights up.
    // Where the reader has asked for less motion the picture keeps still, and the pocket still lights.
    function point(e) {
      if (T < 1) return;
      const r = root.getBoundingClientRect(), nx = clamp((e.clientX - r.left) / r.width * 2 - 1, -1, 1), ny = clamp((e.clientY - r.top) / r.height * 2 - 1, -1, 1);
      if (!quiet) { aim.yaw = REST.yaw + nx * REACH.yaw; aim.pitch = REST.pitch - (ny < 0 ? ny * REACH.up : ny * REACH.down); }
      let best = null, reach = Math.pow(scale * 1.7, 2);
      for (const p of PINS) { const d = Math.pow(e.clientX - r.left - p.mx, 2) + Math.pow(e.clientY - r.top - p.my, 2); if (d < reach) { reach = d; best = p; } }
      if (best && lit !== String(best.n) && api.onpick) api.onpick(String(best.n));
      wake();
    }
    function home() { aim.yaw = REST.yaw; aim.pitch = REST.pitch; wake(); }
    root.addEventListener('pointermove', function (e) { if (e.pointerType === 'mouse' || held) point(e); });
    root.addEventListener('pointerdown', function (e) { if (e.pointerType !== 'mouse') { held = true; point(e); } });
    for (const type of ['pointerup', 'pointercancel', 'pointerleave']) root.addEventListener(type, function (e) { if (e.pointerType !== 'mouse') held = false; if (e.pointerType !== 'mouse' || type === 'pointerleave') home(); });

    canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); gone = true; fig.classList.remove('live'); });
    if (window.ResizeObserver) new ResizeObserver(function () { if (size() && !running) draw(); }).observe(root);
    document.addEventListener('visibilitychange', function () { if (!document.hidden && !gone && size() && !running) draw(); });

    size(); renderer.shadowMap.needsUpdate = true; draw();
    if (INTRO) { t0 = performance.now(); wake(); }
    return {
      resize: function () { if (!gone && size() && !running) draw(); },
      light: function () { for (const p of PINS) p.el.classList.toggle('on', lit === String(p.n)); wake(); },
      frame: function (t, yaw, pitch) { posed = true; T = t; cur.yaw = aim.yaw = yaw || 0; cur.pitch = aim.pitch = pitch === undefined ? REST.pitch : pitch; for (const p of PINS) { p.glow = lit === String(p.n) ? 1 : 0; shine(p); } size(); draw(); }
    };
  }

  return api;
})();

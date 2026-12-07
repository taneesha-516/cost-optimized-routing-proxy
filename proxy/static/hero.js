// =====================================================================
// Hero visual: three wireframe cubes are the three model tiers (small,
// medium, large). Square "tokens" stream in from the left, pass the
// router and fly to a cube. When you send a prompt, the tokens go to the
// tier your prompt was actually routed to, and that cube lights up.
//
// Plain <canvas>, no libraries. Pauses when off screen, and draws a
// still picture when the computer asks for reduced motion.
// =====================================================================

const Hero = (() => {
  const canvas = document.getElementById("hero-canvas");
  if (!canvas) return { waiting() {}, route() {}, setLabels() {} };
  const ctx = canvas.getContext("2d");

  // Where each tier's cube sits (as fractions of the canvas) and how big it is.
  const CUBES = {
    cheap:    { x: 0.47, y: 0.27, size: 0.06,  spin: 0.55, label: "small",  model: "" },
    balanced: { x: 0.60, y: 0.68, size: 0.085, spin: 0.38, label: "medium", model: "" },
    flagship: { x: 0.80, y: 0.33, size: 0.12,  spin: 0.26, label: "large",  model: "" },
  };
  const ROUTER = { x: 0.13, y: 0.52 };
  const IDLE_MIX = [["cheap", 0.6], ["balanced", 0.25], ["flagship", 0.15]]; // ambient traffic

  let W = 0, H = 0, unit = 0, dpr = 1;
  let particles = [];
  let dust = [];
  let state = "idle";             // idle | waiting
  let burst = null;               // { tier, cached, until }
  const glow = { cheap: 0, balanced: 0, flagship: 0, router: 0 };
  let last = performance.now(), spawnClock = 0, running = false;

  function resize() {
    const box = canvas.getBoundingClientRect();
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = box.width; H = box.height; unit = Math.min(W, H * 1.25);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // Floating specks around the cubes, like loose tokens.
    dust = Array.from({ length: 46 }, () => ({
      x: 0.3 + Math.random() * 0.68, y: 0.06 + Math.random() * 0.88,
      s: 1 + Math.random() * 3, p: Math.random() * Math.PI * 2, a: 0.15 + Math.random() * 0.45,
    }));
    if (!running) draw(0); // keep a still frame up to date
  }

  const px = (fx) => fx * W;
  const py = (fy) => fy * H;

  function pickIdleTier() {
    let r = Math.random();
    for (const [t, w] of IDLE_MIX) { if ((r -= w) <= 0) return t; }
    return "cheap";
  }

  // A token travels from the left edge, through the router, to a target.
  function spawn(tier, { strong = false, back = false } = {}) {
    const c = CUBES[tier];
    const startY = py(ROUTER.y) + (Math.random() - 0.5) * H * 0.5;
    const target = back
      ? { x: -10, y: py(ROUTER.y) + (Math.random() - 0.5) * H * 0.3 }               // cache hit: bounce back out
      : { x: px(c.x) + (Math.random() - 0.5) * c.size * unit * 0.9,
          y: py(c.y) + (Math.random() - 0.5) * c.size * unit * 0.9 };
    particles.push({
      t: 0, speed: (strong ? 0.75 : 0.32) + Math.random() * 0.25,
      x0: -6, y0: startY, x1: px(ROUTER.x), y1: py(ROUTER.y), x2: target.x, y2: target.y,
      s: strong ? 2 + Math.random() * 2.5 : 1.5 + Math.random() * 1.5,
      a: strong ? 0.95 : 0.4, tier, back,
    });
  }

  // Position along two joined curves: left edge -> router -> target.
  function posAt(p) {
    if (p.t < 0.4) {
      const u = p.t / 0.4;
      return { x: p.x0 + (p.x1 - p.x0) * u, y: p.y0 + (p.y1 - p.y0) * (u * u * (3 - 2 * u)) };
    }
    const u = (p.t - 0.4) / 0.6;
    const cx = p.x1 + (p.x2 - p.x1) * 0.5, cy = p.y1;
    const x = (1 - u) * (1 - u) * p.x1 + 2 * (1 - u) * u * cx + u * u * p.x2;
    const y = (1 - u) * (1 - u) * p.y1 + 2 * (1 - u) * u * cy + u * u * p.y2;
    return { x, y };
  }

  // Draw a rotating wireframe cube. Lit cubes get faint faces and a nested cube.
  function cube(cx, cy, s, angle, light) {
    const tilt = -0.52;
    const pts = [];
    for (const X of [-1, 1]) for (const Y of [-1, 1]) for (const Z of [-1, 1]) {
      // rotate around the vertical axis, then tilt toward the viewer
      const x1 = X * Math.cos(angle) - Z * Math.sin(angle);
      const z1 = X * Math.sin(angle) + Z * Math.cos(angle);
      const y1 = Y * Math.cos(tilt) - z1 * Math.sin(tilt);
      pts.push([cx + x1 * s, cy + y1 * s]);
    }
    const edges = [[0,1],[0,2],[0,4],[1,3],[1,5],[2,3],[2,6],[3,7],[4,5],[4,6],[5,7],[6,7]];
    if (light > 0.01) {
      ctx.fillStyle = `rgba(255,255,255,${0.07 * light})`;
      for (const f of [[0,1,3,2],[4,5,7,6],[0,1,5,4],[2,3,7,6],[0,2,6,4],[1,3,7,5]]) {
        ctx.beginPath();
        f.forEach((i, k) => (k ? ctx.lineTo(...pts[i]) : ctx.moveTo(...pts[i])));
        ctx.closePath(); ctx.fill();
      }
    }
    ctx.strokeStyle = `rgba(255,255,255,${0.42 + 0.58 * light})`;
    ctx.lineWidth = 1.1 + light * 0.8;
    ctx.beginPath();
    for (const [a, b] of edges) { ctx.moveTo(...pts[a]); ctx.lineTo(...pts[b]); }
    ctx.stroke();
    if (light > 0.05) cube(cx, cy, s * 0.42, -angle * 1.6, 0);
  }

  function draw(dt) {
    ctx.clearRect(0, 0, W, H);
    const now = performance.now() / 1000;

    // Spawn tokens: a slow ambient trickle, a fast stream while waiting, a burst after routing.
    if (running) {
      spawnClock += dt;
      const every = burst && now < burst.until ? 0.018 : state === "waiting" ? 0.05 : 0.16;
      while (spawnClock > every) {
        spawnClock -= every;
        if (burst && now < burst.until) spawn(burst.tier, { strong: true, back: burst.cached });
        else spawn(pickIdleTier());
      }
    }

    // Ease each cube's light toward its target.
    for (const t of Object.keys(CUBES)) {
      const target = burst && !burst.cached && burst.tier === t && now < burst.until + 2.5 ? 1 : 0;
      glow[t] += (target - glow[t]) * Math.min(1, dt * 4);
    }
    const routerTarget = state === "waiting" ? 0.6 + 0.4 * Math.sin(now * 6) : burst && now < burst.until + 1 ? 1 : 0;
    glow.router += (routerTarget - glow.router) * Math.min(1, dt * 6);

    // Specks
    for (const d of dust) {
      const y = py(d.y) + Math.sin(now * 0.6 + d.p) * 6;
      ctx.fillStyle = `rgba(255,255,255,${d.a})`;
      ctx.fillRect(px(d.x), y, d.s, d.s);
    }

    // Cubes and their labels
    for (const [t, c] of Object.entries(CUBES)) {
      const s = c.size * unit;
      cube(px(c.x), py(c.y), s, now * c.spin * (running ? 1 : 0) + 0.6, glow[t]);
      ctx.fillStyle = glow[t] > 0.3 ? "#ffffff" : "#8f8f8f";
      ctx.font = `600 12px Geist, system-ui, sans-serif`;
      ctx.textAlign = "center";
      ctx.fillText(c.label, px(c.x), py(c.y) + s * 1.55 + 10);
      if (c.model) {
        ctx.fillStyle = "#5f5f5f";
        ctx.font = `400 11px Geist, system-ui, sans-serif`;
        ctx.fillText(c.model, px(c.x), py(c.y) + s * 1.55 + 26);
      }
    }

    // Tokens
    particles = particles.filter((p) => p.t < 1);
    for (const p of particles) {
      if (running) p.t += dt * p.speed;
      const { x, y } = posAt(p);
      const fade = p.t > 0.85 ? (1 - p.t) / 0.15 : 1;
      ctx.fillStyle = `rgba(255,255,255,${p.a * fade})`;
      ctx.fillRect(x - p.s / 2, y - p.s / 2, p.s, p.s);
    }

    // Router: a square that pulses while your prompt is being handled
    const rs = 9 + glow.router * 4;
    ctx.strokeStyle = `rgba(255,255,255,${0.5 + glow.router * 0.5})`;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(px(ROUTER.x) - rs, py(ROUTER.y) - rs, rs * 2, rs * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(px(ROUTER.x) - 3, py(ROUTER.y) - 3, 6, 6);
    ctx.fillStyle = "#8f8f8f";
    ctx.font = `600 12px Geist, system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.fillText(burst && burst.cached && now < burst.until + 2 ? "cache hit" : "router", px(ROUTER.x), py(ROUTER.y) + 34);
  }

  function frame(now) {
    if (!running) return;
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    draw(dt);
    requestAnimationFrame(frame);
  }
  function start() {
    if (running || REDUCED_MOTION) return;
    running = true; last = performance.now(); requestAnimationFrame(frame);
  }
  function stop() { running = false; }

  new ResizeObserver(resize).observe(canvas);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => (e.isIntersecting ? start() : stop())).observe(canvas);
  } else start();
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));
  resize();
  if (REDUCED_MOTION) draw(0);

  return {
    // Show the model names under the cubes once the page knows them.
    setLabels(tiers) {
      for (const [t, info] of Object.entries(tiers)) if (CUBES[t]) CUBES[t].model = info.model.replace(/^.*\//, "");
      if (!running) draw(0);
    },
    waiting() { state = "waiting"; burst = null; },
    // Called with the real result: which tier answered, and whether it was a cache hit.
    route(tier, cached) {
      state = "idle";
      burst = { tier: CUBES[tier] ? tier : "balanced", cached, until: performance.now() / 1000 + 1.4 };
      if (!running) { glow[burst.tier] = cached ? 0 : 1; draw(0); }
    },
    idle() { state = "idle"; },
  };
})();

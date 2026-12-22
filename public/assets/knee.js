// Projects hero: running count of projects drawn on the singularity ribbon, zoomable from 25 years to 90 days.
(() => {
  const root = document.querySelector("[data-knee]");
  if (!root) return;
  const svg = root.querySelector("[data-knee-svg]"), bar = root.querySelector("[data-knee-bar]"), picker = root.querySelector("[data-knee-picker]"), tip = root.querySelector("[data-knee-tip]"), bloom = root.querySelector("[data-knee-bloom]"), head = root.querySelector(".knee-head h1");
  const raw = JSON.parse(root.querySelector("[data-knee-data]").textContent);
  const IMG = { w: 1536, h: 1024, ext: 320 }; // singularity-tall.webp = the 1536x1024 artwork plus 320px of extended table below
  // Top edge of the paper ribbon in singularity.webp, traced from its pixels.
  const EDGE = [[0,887],[200,870],[400,857],[600,845],[800,826],[950,806],[1050,786],[1150,752],[1200,730],[1250,694],[1300,629],[1340,560],[1380,488],[1420,371],[1450,232],[1470,101],[1479,0]];
  const STATUS = { active: ["Active", "#2f7d4f"], shipped: ["Shipped", "#2f5fae"], paused: ["Paused", "#c47a12"], archived: ["Archived", "#7d8a95"], exploration: ["Exploration", "#7a4fb0"] };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const pd = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
  const yf = (d) => d.getFullYear() + (d - new Date(d.getFullYear(), 0, 1)) / 31557600000;
  const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const fmtD = (d) => MON[d.getMonth()] + " " + d.getFullYear();
  const P = raw.map((p) => {
    const r = p.ranges.map(([a, b]) => [pd(a), pd(b)]);
    const end = new Date(Math.max(...r.map((x) => +x[1]))), start = new Date(Math.min(...r.map((x) => +x[0])));
    return { ...p, end, start, t: yf(end) };
  }).sort((a, b) => a.end - b.end || a.start - b.start);
  P.forEach((p, i) => (p.rank = i + 1));
  const N = P.length, T0 = Math.min(2000, Math.floor(yf(P[0].start))), TNOW = Math.max(yf(new Date()), P[N - 1].t) + 0.01;
  const col = (p) => (STATUS[p.status] || ["", "#667"])[1];
  root.querySelector("[data-knee-legend]").innerHTML = Object.values(STATUS).map(([l, c]) => `<span><i style="background:${c}"></i>${l}</span>`).join("");
  const PRE = [["25 years", TNOW - T0, "25y"], ["10 years", 10, "10y"], ["2 years", 2, "2y"], ["1 year", 1, "1y"], ["90 days", 0.25, "90d"]];
  const win = root.querySelector("[data-knee-window]");
  win.innerHTML = PRE.map(([l, , sh], i) => `<button type="button" data-z="${i}" aria-pressed="${i === 0}" aria-label="${l}"><span class="knee-long">${l}</span><span class="knee-short" aria-hidden="true">${sh}</span></button>`).join("");
  // Large text or a narrow screen: fall back to short labels when the full ones would spill out of the pill.
  const fitWindow = () => { win.classList.remove("is-compact"); if (win.scrollWidth > win.clientWidth + 1 || [...win.children].some((b) => b.firstElementChild.offsetWidth + 12 > b.clientWidth)) win.classList.add("is-compact"); };
  bar.hidden = false;
  picker.hidden = false;
  fitWindow();
  const MINS = 0.15, MAXS = TNOW - T0, clampS = (s) => Math.min(Math.max(s, MINS), MAXS);
  let span = MAXS, anim = 0, geom = [], extra = 0;
  const art = svg.querySelector(".knee-art");
  // The original artwork fills the hero above a band for the controls; the extended table fills the band.
  function edgeAt(W, H, band) {
    const s = Math.max(W / IMG.w, (H - band) / IMG.h), ox = W - IMG.w * s, oy = H - band - IMG.h * s;
    art.setAttribute("x", ox); art.setAttribute("y", oy); art.setAttribute("width", IMG.w * s); art.setAttribute("height", (IMG.h + IMG.ext) * s); art.setAttribute("preserveAspectRatio", "none");
    const pts = EDGE.map(([x, y]) => [ox + x * s, oy + y * s]);
    const yAtX = (X) => { for (let i = 1; i < pts.length; i++) if (pts[i][0] >= X) { const a = pts[i - 1], b = pts[i]; return a[1] + ((b[1] - a[1]) * (X - a[0])) / (b[0] - a[0] || 1); } return pts[pts.length - 1][1]; };
    const xAtY = (Y) => { for (let i = pts.length - 1; i > 0; i--) if (pts[i - 1][1] >= Y) { const a = pts[i - 1], b = pts[i]; return a[0] + ((b[0] - a[0]) * (a[1] - Y)) / (a[1] - b[1] || 1); } return pts[0][0]; };
    return { s, yAtX, xAtY };
  }
  function tickPlan(sp) {
    if (sp > 12) return { st: 5, f: (t) => String(Math.round(t)) };
    if (sp > 4) return { st: 1, f: (t) => String(Math.round(t)) };
    const st = sp > 1.5 ? 0.25 : sp > 0.5 ? 1 / 12 : 1 / 24;
    return { st, f: (t) => { const yr = Math.floor(t + 1e-6), m = Math.round((t - yr) * 12) % 12; return st === 1 / 24 && Math.round((t - yr) * 24) % 2 ? "" : MON[m] + (m === 0 ? " " + yr : ""); } };
  }
  const measure = document.createElement("canvas").getContext("2d");
  const layer = document.createElementNS("http://www.w3.org/2000/svg", "g");
  svg.appendChild(layer);
  function draw() {
    const W = svg.clientWidth, H = svg.clientHeight;
    if (!W) return;
    const sr = svg.getBoundingClientRect(), narrow = W < 600, barTop = bar.getBoundingClientRect().top - sr.top, band = H - barTop + (narrow ? 16 : 24), E = edgeAt(W, H, band), zt = TNOW - span;
    const xl = Math.max(W * 0.04, 20);
    // The newest project sits high up the ribbon, just under the site header, and on the paper.
    const nav = document.querySelector(".home-header"), navBottom = nav ? nav.getBoundingClientRect().bottom - sr.top : 80;
    const top = Math.max(navBottom + (narrow ? 22 : 28), 60);
    const xr = Math.min(E.xAtY(top) + 22 * E.s, W - 8);
    // Start the curve on the paper: about halfway into the ribbon's width, not on its top edge.
    const yb = Math.min(E.yAtX(xl) + 38 * E.s, barTop - picker.offsetHeight - 84);
    picker.style.top = yb + 46 + "px";
    // Large text eats into the chart from above (header, title) and below (controls): make the hero taller so the curve keeps room.
    const deficit = (narrow ? 240 : 0) - (yb - top);
    if (deficit > 4 || (deficit < -4 && extra > 0)) { extra = Math.max(0, Math.round(extra + deficit / 0.85)); root.style.setProperty("--knee-extra", extra + "px"); return; }
    const vis = P.filter((p) => p.t >= zt), k0 = N - vis.length;
    const x = (t) => xl + ((t - zt) / span) * (xr - xl);
    const y = (k) => yb - ((k - k0) / Math.max(N - k0, 1)) * (yb - top);
    geom = vis.map((p) => ({ p, x: x(p.t), y: y(p.rank) }));
    const { st, f } = tickPlan(span);
    const ticks = [];
    for (let t = Math.ceil(zt / st - 1e-9) * st; t <= TNOW + 1e-9; t += st) ticks.push(t);
    const every = Math.ceil(ticks.length / (narrow ? 4 : 8));
    let d = `M${xl.toFixed(1)} ${yb.toFixed(1)}`;
    geom.forEach((g) => (d += `H${g.x.toFixed(1)}V${g.y.toFixed(1)}`));
    if (geom.length) d += `H${xr.toFixed(1)}`;
    let lastY = -1e9;
    const labels = [];
    const hrg = document.createRange(); hrg.selectNodeContents(head); const hr = hrg.getBoundingClientRect(), hx1 = hr.right - sr.left, hy1 = hr.bottom - sr.top;
    measure.font = (getComputedStyle(svg).getPropertyValue("--knee-label-font") || "14px sans-serif").replace(/[\d.]+px/, (m) => parseFloat(m) * textScale() + "px");
    [...geom].reverse().forEach((g) => {
      const x1 = g.x - 11, x0 = x1 - measure.measureText(g.p.title).width;
      const blocked = x0 < 6 || (x0 < hx1 && g.y - 8 < hy1) || g.y - lastY < 19 || geom.some((o) => o !== g && o.x > x0 - 8 && o.x < x1 + 4 && Math.abs(o.y - g.y) < 14);
      if (!blocked) { labels.push(g); lastY = g.y; }
    });
    layer.innerHTML = ticks.map((t, i) => (i % every ? "" : `<line x1="${x(t)}" x2="${x(t)}" y1="${top - 12}" y2="${yb}" stroke="var(--knee-line)" stroke-dasharray="2 5"/><text class="knee-tick" x="${x(t)}" y="${yb + 22}" text-anchor="middle">${f(t)}</text>`)).join("") +
      `<path d="${d}" fill="none" stroke="var(--home-text)" stroke-opacity=".75" stroke-width="2" stroke-linejoin="round"/>` +
      labels.map((g) => `<text x="${g.x - 11}" y="${g.y + 5}" text-anchor="end">${esc(g.p.title)}</text>`).join("") +
      geom.map((g, i) => `<a class="knee-dot" data-i="${i}" href="${esc(g.p.url)}" aria-label="${esc(g.p.title)}, last active ${esc(fmtD(g.p.end))}"><circle cx="${g.x.toFixed(1)}" cy="${g.y.toFixed(1)}" r="${narrow ? 6 : 7}" fill="${col(g.p)}" stroke="#fff" stroke-width="2"/></a>`).join("");
    win.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", Math.abs(Math.log(PRE[+b.dataset.z][1] / span)) < 0.02));
  }
  function zoomTo(s) {
    cancelAnimationFrame(anim);
    const a = Math.log(span), b = Math.log(clampS(s)), t0 = performance.now(), D = reduce ? 1 : 1000;
    const step = (now) => { const k = Math.min((now - t0) / D, 1), e = 1 - (1 - k) ** 3; span = Math.exp(a + (b - a) * e); draw(); if (k < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  win.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) zoomTo(PRE[+b.dataset.z][1]); });
  svg.addEventListener("wheel", (e) => { if (root.getBoundingClientRect().top < -4 || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return; const next = clampS(span * Math.exp(e.deltaY * 0.0015)); if (next === span) return; e.preventDefault(); cancelAnimationFrame(anim); span = next; draw(); }, { passive: false });
  const ptrs = new Map();
  let pinch = null;
  root.addEventListener("pointerdown", (e) => { ptrs.set(e.pointerId, [e.clientX, e.clientY]); if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), s: span }; } });
  root.addEventListener("pointermove", (e) => { if (!ptrs.has(e.pointerId)) return; ptrs.set(e.pointerId, [e.clientX, e.clientY]); if (pinch && ptrs.size === 2) { const [a, b] = [...ptrs.values()]; cancelAnimationFrame(anim); span = clampS((pinch.s * pinch.d) / Math.max(Math.hypot(a[0] - b[0], a[1] - b[1]), 1)); draw(); } });
  const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null; };
  root.addEventListener("pointerup", up);
  root.addEventListener("pointercancel", up);
  const showTip = (a) => { const g = geom[+a.dataset.i], b = a.getBoundingClientRect(), r = root.getBoundingClientRect(); tip.innerHTML = `<b>${esc(g.p.title)}</b>${esc(fmtD(g.p.start))} – ${esc(fmtD(g.p.end))}`; tip.style.left = b.left + b.width / 2 - r.left + "px"; tip.style.top = b.top - r.top + "px"; tip.style.opacity = 1; };
  const hideTip = () => (tip.style.opacity = 0);
  svg.addEventListener("pointerover", (e) => { const a = e.target.closest(".knee-dot"); if (a) showTip(a); });
  svg.addEventListener("pointerout", (e) => { if (e.target.closest(".knee-dot")) hideTip(); });
  svg.addEventListener("focusin", (e) => { const a = e.target.closest(".knee-dot"); if (a) showTip(a); });
  svg.addEventListener("focusout", hideTip);
  // Open a project: bloom from the dot, then navigate.
  svg.addEventListener("click", (e) => {
    const a = e.target.closest(".knee-dot");
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || reduce) return;
    e.preventDefault();
    hideTip();
    const b = a.getBoundingClientRect(), r = root.getBoundingClientRect(), at = `at ${b.left + b.width / 2 - r.left}px ${b.top + b.height / 2 - r.top}px`;
    bloom.style.transition = "none"; bloom.style.clipPath = `circle(0px ${at})`; bloom.style.visibility = "visible";
    void bloom.offsetWidth; bloom.style.transition = ""; bloom.style.clipPath = `circle(150% ${at})`;
    setTimeout(() => (location.href = a.getAttribute("href")), 480);
  });
  addEventListener("pageshow", () => { bloom.style.visibility = "hidden"; bloom.style.clipPath = ""; });
  // Phones: keep the title in the left part of the hero so the dots can climb the orange band beside it,
  // shrinking it when large text would make it run into them.
  // Phones with a larger font setting scale every font size by some factor (text-size-adjust). Sizes set from here
  // get that factor applied again, so measure it and divide it back out.
  const textScale = () => { const t = document.createElement("span"); t.style.cssText = "position:absolute;visibility:hidden;font-size:100px"; root.appendChild(t); const k = parseFloat(getComputedStyle(t).fontSize) / 100 || 1; t.remove(); return k; };
  const setSize = (el, px) => (el.style.fontSize = Math.round((px / textScale()) * 10) / 10 + "px");
  const textWidth = (el) => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().width; };
  const fitTitle = () => {
    head.style.fontSize = "";
    const W = root.clientWidth, room = (W < 600 ? W * 0.74 : W) - (head.getBoundingClientRect().left - root.getBoundingClientRect().left);
    for (let i = 0; i < 3; i++) { const w = textWidth(head); if (w <= room + 1) break; setSize(head, Math.floor((parseFloat(getComputedStyle(head).fontSize) * room) / w)); }
  };
  // Legend and hint stay on one line each, at a smaller size if that's what it takes.
  const fitLine = (el) => { el.style.fontSize = ""; for (let i = 0; i < 3 && el.scrollWidth > el.clientWidth + 1; i++) setSize(el, Math.max(9, (parseFloat(getComputedStyle(el).fontSize) * el.clientWidth) / el.scrollWidth - 0.2)); };
  const legend = root.querySelector("[data-knee-legend]"), hint = root.querySelector(".knee-hint");
  const refit = () => { fitWindow(); fitTitle(); fitLine(legend); fitLine(hint); draw(); };
  const ro = new ResizeObserver(refit);
  ro.observe(svg);
  ro.observe(bar);
  document.fonts?.ready.then(refit);
})();

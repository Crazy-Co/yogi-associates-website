/* Writes the words of an element stroke by stroke, as a hand would: ink(element, { pace, flow, stroke, keep }). The real text stays in place for readers and search engines; a drawing covers it only while it is being written.
   Each letter is thinned to its middle line, and the ink runs along that line. In Hindi the letters come first and the line on top last. */
window.ink = (() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), smooth = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
  const sheet = (w, h) => Object.assign(document.createElement('canvas'), { width: Math.max(1, Math.ceil(w)), height: Math.max(1, Math.ceil(h)) });
  const lines = (a, q, print) => { // the strokes of a drawing: one list for each part that hangs together, from left to right. q: size of the working copy; print: single letters, so the long strokes come first, each from its top or left end
    const w = Math.ceil(a.width * q) + 2, h = Math.ceil(a.height * q) + 2, s = sheet(w, h), c = s.getContext('2d', { willReadFrequently: true }); c.imageSmoothingQuality = 'high'; c.drawImage(a, 1, 1, a.width * q, a.height * q);
    const px = c.getImageData(0, 0, w, h).data, on = new Uint8Array(w * h), far = new Float32Array(w * h), N = [-w, -w + 1, 1, w + 1, w, w - 1, -1, -w - 1]; for (let j = 1; j < h - 1; j++) for (let i = 1; i < w - 1; i++) on[j * w + i] = px[(j * w + i) * 4 + 3] > 60 ? 1 : 0;
    for (let i = w + 1; i < w * h - w - 1; i++) if (on[i]) far[i] = Math.min(far[i - 1] + 1, far[i - w] + 1, far[i - w - 1] + 1.4, far[i - w + 1] + 1.4); for (let i = w * h - w - 2; i > w; i--) if (on[i]) far[i] = Math.min(far[i], far[i + 1] + 1, far[i + w] + 1, far[i + w + 1] + 1.4, far[i + w - 1] + 1.4);
    const thin = on.slice(); let live = []; for (let i = 0; i < thin.length; i++) if (thin[i]) live.push(i);
    for (let again = true; again;) { again = false; for (const k of [0, 1]) { const off = []; for (const i of live) { let n = 0, turn = 0; for (let j = 0; j < 8; j++) { const v = thin[i + N[j]]; n += v; if (!v && thin[i + N[(j + 1) % 8]]) turn++; } if (n < 2 || n > 6 || turn !== 1) continue; const [u, r, d, l] = [0, 2, 4, 6].map(j => thin[i + N[j]]); if (k ? u * r * l || u * d * l : u * r * d || r * d * l) continue; off.push(i); } if (off.length) { again = true; for (const i of off) thin[i] = 0; live = live.filter(i => thin[i]); } } }
    const seen = new Uint8Array(w * h), parts = [];
    for (let i = 0; i < on.length; i++) if (on[i] && !seen[i]) {
      const all = [i]; seen[i] = 1; for (let k = 0; k < all.length; k++) for (const n of N) if (on[all[k] + n] && !seen[all[k] + n]) { seen[all[k] + n] = 1; all.push(all[k] + n); } if (all.length < 5) continue;
      const left = new Set(all.filter(p => thin[p])), X = p => p % w, Y = p => p / w | 0, near = p => N.map(n => p + n).filter(p => left.has(p)), strokes = [], used = []; let at = null; if (!left.size) left.add(all[all.length >> 1]);
      while (left.size) {
        const P = [...left], ends = P.filter(p => near(p).length < 2), cost = p => at === null ? X(p) + Y(p) * .7 : Math.hypot(X(p) - X(at), Y(p) - Y(at)); let p = (ends.length ? ends : P).reduce((a, b) => cost(b) < cost(a) ? b : a); const line = [], join = used.find(u => Math.abs(X(u) - X(p)) < 3 && Math.abs(Y(u) - Y(p)) < 3); if (join) line.push(join);
        while (p !== undefined) { line.push(p); left.delete(p); at = p; const b = line[Math.max(0, line.length - 7)], dx = X(p) - X(b), dy = Y(p) - Y(b), go = n => ((X(n) - X(p)) * dx + (Y(n) - Y(p)) * dy) / Math.hypot(X(n) - X(p), Y(n) - Y(p)); p = near(p).reduce((a, n) => a === undefined || go(n) > go(a) ? n : a, undefined); }
        used.push(...line); if (line.length > 5 || !strokes.length && !left.size) { let L = line.map(p => [X(p), Y(p), far[p]]); for (let k = 0; k < 3; k++) L = L.map((p, i) => i && i < L.length - 1 ? p.map((_, j) => (L[Math.max(0, i - 2)][j] + L[i - 1][j] + p[j] + L[i + 1][j] + L[Math.min(L.length - 1, i + 2)][j]) / 5) : p); strokes.push(L.map(([x, y, r]) => [(x - 1 + .5) / q, (y - 1 + .5) / q, (r * 1.3 + 1.8) / q])); }
      }
      if (print) { const len = s => Math.hypot(...[0, 1].map(k => Math.max(...s.map(p => p[k])) - Math.min(...s.map(p => p[k])))), most = Math.max(...strokes.map(len)); for (const s of strokes) if (s[0][1] + s[0][0] * .5 > s.at(-1)[1] + s.at(-1)[0] * .5) s.reverse(); strokes.sort((a, b) => (len(a) < most * .45) - (len(b) < most * .45) || Math.min(...a.map(p => p[0])) - Math.min(...b.map(p => p[0]))); }
      parts.push({ x: Math.min(...all.map(X)), strokes, rest: all.map(p => [(X(p) - 2.5) / q, (Y(p) - 2.5) / q]), cell: 4 / q });
    }
    return parts.sort((a, b) => a.x - b.x);
  };
  return async (el, { pace = 300, flow = .42, stroke = false, keep = false, pad = .9, stop = false } = {}) => { // pace: milliseconds for a stroke as long as the letters are high; flow: how far a letter gets before the next begins
    if (calm.matches || !el?.isConnected) return;
    const cs = getComputedStyle(el), color = cs.getPropertyValue('--ink') || getComputedStyle(el.parentElement).color, font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`, fs = parseFloat(cs.fontSize);
    try { await document.fonts.load(font, el.textContent); } catch {}
    const box = el.getBoundingClientRect(); if (!box.width || !el.isConnected) return;
    const d = Math.min(devicePixelRatio || 1, 2), P = Math.ceil(fs * pad), W = Math.ceil(box.width + P * 2), H = Math.ceil(box.height + P * 2), out = sheet(W * d, H * d), x = out.getContext('2d'), work = [], q = Math.min(1, 84 / (fs * d));
    Object.assign(out.style, { position: 'absolute', left: -P + 'px', top: -P + 'px', width: W + 'px', height: H + 'px', maxWidth: 'none', pointerEvents: 'none' }); out.setAttribute('aria-hidden', 'true');
    const layer = () => { const ink = sheet(W * d, H * d), mask = sheet(W * d, H * d), m = mask.getContext('2d'); m.lineCap = m.lineJoin = 'round'; return { ink, mask, i: ink.getContext('2d'), m }; }, body = layer(); let top = null, end = null, start = null, clock = 380;
    const put = (L, a, ox, oy) => { L.i.drawImage(a, ox, oy); for (const p of lines(a, q, flow < .6)) { const S = p.strokes.map(s => { let n = 0; return s.map(([X, Y, r], i) => [X + ox, Y + oy, r, n += i ? Math.hypot(X - s[i - 1][0], Y - s[i - 1][1]) : 0]); }), gap = fs * d * .16, len = S.reduce((n, s) => n + s.at(-1)[3] + gap, 0), ms = Math.max(240, Math.min(2600, len / d / fs * pace)); work.push({ L, S, gap, len, ms, from: clock, k: 0, i: 0, base: 0, rest: p.rest.map(([X, Y]) => [X + ox, Y + oy]), cell: p.cell }); clock += ms * flow; } clock += 90; };
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), range = document.createRange();
    while (walk.nextNode()) for (const m of walk.currentNode.data.matchAll(/\S+/g)) {
      range.setStart(walk.currentNode, m.index); range.setEnd(walk.currentNode, m.index + m[0].length); const r = range.getClientRects()[0]; if (!r) continue;
      const side = Math.ceil(fs * .45), w = Math.ceil((r.width + side * 2) * d), h = Math.ceil((r.height + fs * .7) * d), ox = Math.round((r.left - box.left + P - side) * d), oy = Math.round((r.top - box.top + P - fs * .35) * d), a = sheet(w, h), c = a.getContext('2d', { willReadFrequently: true });
      c.font = font.replace(cs.fontSize, fs * d + 'px'); if ('letterSpacing' in c && cs.letterSpacing !== 'normal') c.letterSpacing = parseFloat(cs.letterSpacing) * d + 'px'; c.fillStyle = color; c.fillText(m[0], (r.left - box.left + P) * d - ox, (r.top - box.top + P) * d - oy + c.measureText(m[0]).fontBoundingBoxAscent);
      let bar = null; if (/[\u0900-\u097f]/.test(m[0])) { const px = c.getImageData(0, 0, w, h).data, rows = Array.from({ length: h }, (_, j) => { let n = 0; for (let i = 0; i < w; i += 2) n += px[(j * w + i) * 4 + 3] > 90; return n; }), most = Math.max(...rows); let y = rows.indexOf(most), z = y; while (rows[y - 1] > most * .55) y--; while (rows[z + 1] > most * .55) z++; if (z - y < fs * d * .2) { y -= 2; const k = z - y + 3; bar = sheet(w, h); bar.getContext('2d').drawImage(a, 0, y, w, k, 0, y, w, k); c.clearRect(0, y, w, k); } }
      put(body, a, ox, oy); if (bar) put(top ||= layer(), bar, ox, oy); start ??= r.left - box.left + P; end = { x: r.right - box.left + P, y: r.bottom - box.top + P };
    }
    if (!work.length) return;
    if (stroke) { const y = end.y - fs * .1, s = Array.from({ length: 121 }, (_, i) => { const u = i / 120; return [mix(start, end.x, u) * d, (y - Math.sin(u * Math.PI) * fs * .1 + Math.sin(u * 7) * fs * .02) * d, fs * d * (.006 + .013 * Math.sin(Math.PI * Math.min(1, u * 1.15)))]; }), L = layer(); let n = 0; L.i.fillStyle = color; L.i.fillRect(0, 0, W * d, H * d); const S = [s.map((p, i) => [...p, n += i ? Math.hypot(p[0] - s[i - 1][0], p[1] - s[i - 1][1]) : 0])], last = work.at(-1); work.push({ L, S, gap: 0, len: n, ms: 1100, from: last.from + last.ms + 160, k: 0, i: 0, base: 0, rest: [] }); }
    const layers = [...new Set(work.map(g => g.L))], over = Math.max(...work.map(g => g.from + g.ms));
    el.classList.add('inking'); if (cs.position === 'static') el.style.position = 'relative'; el.append(out);
    return new Promise(ready => {
      let live = true, t = 0, before = 0; const y0 = scrollY, w0 = innerWidth, E = ['wheel', 'touchmove', 'keydown', 'pointerdown', 'scroll'];
      const run = (g, to) => { const m = g.L.m; while (g.k < g.S.length) { const s = g.S[g.k]; if (!g.i) { if (to < g.base) return; m.beginPath(); m.arc(s[0][0], s[0][1], s[0][2], 0, 7); m.fill(); g.i = 1; } for (; g.i < s.length && g.base + s[g.i][3] <= to; g.i++) { const a = s[g.i - 1], b = s[g.i]; m.lineWidth = a[2] + b[2]; m.beginPath(); m.moveTo(a[0], a[1]); m.lineTo(b[0], b[1]); m.stroke(); } if (g.i < s.length) return; g.base += s.at(-1)[3] + g.gap; g.k++; g.i = 0; } if (!g.over) { g.over = true; for (const [X, Y] of g.rest) m.fillRect(X, Y, g.cell, g.cell); } };
      const show = () => { x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, out.width, out.height); for (const L of layers) { const c = L.c ||= sheet(out.width, out.height), v = L.v ||= c.getContext('2d'); v.globalCompositeOperation = 'source-over'; v.clearRect(0, 0, c.width, c.height); v.drawImage(L.mask, 0, 0); v.globalCompositeOperation = 'source-in'; v.drawImage(L.ink, 0, 0); x.drawImage(c, 0, 0); } };
      const finish = () => { if (!live) return; live = false; if (keep) { for (const g of work) run(g, g.len + 1); show(); } else { el.classList.remove('inking'); out.remove(); } for (const e of E) removeEventListener(e, halt); removeEventListener('resize', wide); ready(); };
      const halt = e => { if (e.type !== 'scroll' || Math.abs(scrollY - y0) > 12) finish(); }, wide = () => { if (innerWidth !== w0) finish(); }; addEventListener('resize', wide); if (stop) for (const e of E) addEventListener(e, halt, { passive: true });
      const frame = now => { if (!live) return; t += before ? Math.min(40, now - before) : 0; before = now; if (t >= over + 60) return finish(); // a busy moment makes the writing wait, never jump
        for (const g of work) if (t > g.from && !g.over) { const u = Math.min(1, (t - g.from) / g.ms); run(g, u === 1 ? g.len + 1 : g.len * mix(u, smooth(u), .6)); } show(); requestAnimationFrame(frame); }; requestAnimationFrame(frame);
    });
  };
})();
{ // the headline, once in a visit; it stops at once when the visitor scrolls, presses or types
  const h = document.querySelector('h1[data-ink]'), seen = () => { try { const s = sessionStorage.getItem('inked'); sessionStorage.setItem('inked', 1); return s; } catch { return 0; } };
  if (h) { if (!(!/\bink\b/.test(document.documentElement.dataset.off || '')) || location.hash || scrollY > 20 || seen()) h.removeAttribute('data-ink'); else ink(h, { stop: true }).finally(() => h.removeAttribute('data-ink')); }
}

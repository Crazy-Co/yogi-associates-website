/* Indian court design: Jaipur sandstone arcade, law library, advocates' chamber and domed court front.
   Same floor plan and camera path as the classical design, so either can be chosen without touching anything else. */
function indianParts(T, k) {
  const { add, box, inst, lathe, M, C, tex, rep, veins, world, brass, wood, woodD, navy, trim, warm, spin, rnd } = k;
  const tile = m => { m.userData.tile = true; return m; };
  const blocks = (base, mortar) => tex(1024, 1024, (g, w, h) => { veins(g, w, h, base, '150,92,68', 14); g.strokeStyle = mortar; g.lineWidth = 3; for (let r = 0; r < 4; r++) { g.strokeRect(-5, r * 256, w + 10, 256); for (let c = 0; c < 2; c++) { const x = c * 512 + (r % 2) * 256; g.beginPath(); g.moveTo(x, r * 256); g.lineTo(x, r * 256 + 256); g.stroke(); } } });
  const pink = tile(M({ map: rep(blocks('#e0b196', 'rgba(128,76,56,.38)'), .22, .22) })), pinkS = M({ map: rep(blocks('#e0b196', 'rgba(0,0,0,0)'), 1, 1), roughness: .6 }), deep = tile(M({ color: C('#a8705a'), roughness: .9 })), lime = tile(M({ color: C('#dfcfb1'), roughness: .95 })), cream = tile(M({ color: C('#f3e7d0'), roughness: .7 }));
  const jaliT = tex(256, 256, (g, w) => { g.clearRect(0, 0, w, w); g.strokeStyle = '#d9b295'; g.lineWidth = 25; for (const d of [-1, 0, 1]) { g.beginPath(); g.moveTo(d * w, 0); g.lineTo(d * w + w, w); g.moveTo(d * w + w, 0); g.lineTo(d * w, w); g.stroke(); } g.lineWidth = 20; [[w / 2, w / 2], [0, 0], [w, 0], [0, w], [w, w]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 60, 0, 7); g.stroke(); }); });
  const jaliG = (w, h, t = .62) => { const g = new T.PlaneGeometry(w, h), u = g.attributes.uv; for (let i = 0; i < u.count; i++) u.setXY(i, u.getX(i) * w / t, u.getY(i) * h / t); return g; };
  const jaliM = M({ map: jaliT, alphaTest: .4, side: T.DoubleSide, roughness: .8 }), jaliD = new T.MeshDepthMaterial({ depthPacking: T.RGBADepthPacking, map: jaliT, alphaTest: .4, side: T.DoubleSide });
  const jali = (w, h, x, y, z, ry, p, t) => { const m = add(jaliG(w, h, t), jaliM, x, y, z, p); m.rotation.y = ry; m.customDepthMaterial = jaliD; return m; };

  // cusped arch: scallops strung along a pointed curve, with a small ogee tip
  function cusp(P, c, hw, b, sp, rise, n = 9) {
    const at = i => { const a = Math.PI * i / n; return [c - hw * Math.cos(a), sp + rise * Math.pow(Math.sin(a), .86)]; };
    P.moveTo(c - hw, b); P.lineTo(c - hw, sp); let p = at(0);
    for (let i = 1; i <= n; i++) { const q = i === n ? [c + hw, sp] : at(i), mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2, l = Math.hypot(q[0] - p[0], q[1] - p[1]), nx = -(q[1] - p[1]) / l, ny = (q[0] - p[0]) / l;
      if (i === (n + 1) / 2) { const t = [c, my + l * .52]; P.quadraticCurveTo(p[0] + l * .06, my + l * .34, t[0], t[1]); P.quadraticCurveTo(q[0] - l * .06, my + l * .34, q[0], q[1]); } else P.quadraticCurveTo(mx + nx * l * .62, my + ny * l * .62, q[0], q[1]); p = q; }
    P.lineTo(c + hw, b); P.lineTo(c - hw, b); return P; }
  const slab = (x0, x1, y0, y1, holes, t) => { const s = new T.Shape(); s.moveTo(x0, y0); s.lineTo(x1, y0); s.lineTo(x1, y1); s.lineTo(x0, y1); s.lineTo(x0, y0); holes.forEach(h => s.holes.push(cusp(new T.Path(), ...h))); return new T.ExtrudeGeometry(s, { depth: t, bevelEnabled: false, curveSegments: 5 }); };
  const across = (z, x0, x1, y0, y1, holes, t, mat, p = world) => add(slab(x0, x1, y0, y1, holes, t), mat, 0, 0, z - t / 2, p); // wall facing the camera
  const along = (x, z0, z1, y0, y1, holes, t, mat, p = world) => { const m = add(slab(-z0, -z1, y0, y1, holes.map(([c, ...r]) => [-c, ...r]), t), mat, x - t / 2, 0, 0, p); m.rotation.y = Math.PI / 2; return m; }; // wall beside the camera
  const top = (sp, rise) => sp + rise + .42;
  const frameX = (z, [c, hw, b, sp, r], p, w = .3) => across(z, c - hw - w, c + hw + w, b, top(sp, r), [[c, hw, b, sp, r]], .12, cream, p);
  const frameZ = (x, [c, hw, b, sp, r], p, w = .3, t = .12) => along(x, c + hw + w, c - hw - w, b, top(sp, r), [[c, hw, b, sp, r]], t, cream, p);

  // twelve-sided pillar with lotus base and bracket capital
  const lobed = (pts, n = 12) => { const g = lathe(pts, 72), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), a = Math.atan2(z, x), f = 1 - .06 * Math.pow(Math.abs(Math.sin(a * n / 2)), .8); p.setX(i, x * f); p.setZ(i, z * f); } g.computeVertexNormals(); return g; };
  const shaftG = lobed([[.4, .86], [.3, 1.02], [.42, 1.2], [.47, 1.42], [.4, 1.62], [.35, 1.72], [.37, 1.8], [.36, 2.4], [.31, 5.5], [.33, 5.62], [.29, 5.72], [.33, 5.9], [.46, 6.15], [.56, 6.36], [.6, 6.5]]), base = lathe([[0, 0], [.56, 0], [.56, .36], [.5, .42], [.5, .6], [.41, .7], [.4, .9]], 8).toNonIndexed(); base.computeVertexNormals();
  const pillars = (list, p) => { inst(shaftG, pinkS, list, p); inst(base, cream, list, p); inst(new T.BoxGeometry(1.24, .3, 1.24), cream, list.map(q => [q[0], q[1] + 6.62 * (q[3] || 1), q[2], q[3] || 1]), p); inst(new T.BoxGeometry(1, .5, 1), pinkS, list.map(q => [q[0], q[1] + 6.98 * (q[3] || 1), q[2], q[3] || 1]), p); };
  const fan = (x, y, z, drop) => { add(new T.CylinderGeometry(.03, .03, drop, 10), brass, x, y + drop / 2, z); const g = new T.Group(); g.position.set(x, y, z); world.add(g); add(lathe([[0, -.16], [.12, -.15], [.21, -.06], [.21, .05], [.1, .13], [0, .14]], 28), brass, 0, 0, 0, g); for (let i = 0; i < 3; i++) { const a = new T.Group(); a.rotation.y = i * 2.0944; g.add(a); const b = box(1.35, .02, .24, woodD, .92, 0, 0, a); b.rotation.x = .16; box(.3, .03, .07, brass, .3, 0, 0, a); } spin.push(g); };
  const lantern = (x, y, z, drop) => { add(new T.CylinderGeometry(.012, .012, drop, 6), brass, x, y + .5 + drop / 2, z); add(lathe([[0, .52], [.07, .46], [.2, .3], [.24, .24], [.24, .2]], 8), brass, x, y, z); add(lathe([[.24, -.24], [.26, -.28], [.12, -.38], [.03, -.5], [0, -.5]], 8), brass, x, y, z); for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4; box(.02, .46, .02, brass, x + Math.cos(a) * .22, y - .02, z + Math.sin(a) * .22); } add(new T.SphereGeometry(.13, 14, 10), new T.MeshBasicMaterial({ color: C('#ffdc9c') }), x, y - .02, z, world, false); };
  const files = (x, y, z, n, r = 0) => { const g = new T.Group(); g.position.set(x, y, z); g.rotation.y = r; world.add(g); const paper = M({ color: C('#e9dcc0') }), buff = M({ color: C('#c9a777') }), red = M({ color: C('#a3242a'), roughness: .6 }); for (let i = 0; i < n; i++) { const o = (rnd() - .5) * .05; box(.46, .015, .62, buff, o, i * .105 + .01, 0, g); box(.43, .075, .59, paper, o, i * .105 + .05, 0, g); box(.46, .012, .62, buff, o, i * .105 + .093, 0, g); box(.468, .1, .03, red, o, i * .105 + .052, 0, g); box(.03, .1, .628, red, o, i * .105 + .052, 0, g); } };

  function corridor(bays, colZ) {
    pillars(colZ.flatMap(z => [[-4.2, 0, z], [4.2, 0, z]]));
    [-4.2, 4.2].forEach(x => { along(x, 2.2, -50, 7.2, 11.4, bays.map(z => [z, 1.96, 7.2, 7.24, 2.35, 9]), .7, pink); bays.forEach(z => { [-1, 1].forEach(s => add(new T.CircleGeometry(.17, 20), cream, x + s * .36, 10.15, z - 1.95, world, false).rotation.y = s * Math.PI / 2); }); });
    colZ.filter((_, i) => i % 2 === 0).forEach(z => { across(z, -4.2, 4.2, 7.2, 11.4, [[0, 3.72, 7.2, 7.24, 3.15, 13]], .62, pink); across(z + .34, -4.2, 4.2, 10.85, 11.1, [], .08, cream); [-1, 1].forEach(s => { add(new T.CircleGeometry(.27, 24), cream, s * 3.3, 10.25, z + .33, world, false); }); });
    const ceil = tex(512, 512, (g, w) => { g.fillStyle = '#ead8ba'; g.fillRect(0, 0, w, w); g.strokeStyle = '#b8795c'; g.lineWidth = 6; g.strokeRect(12, 12, w - 24, w - 24); g.strokeStyle = '#c5a46d'; g.lineWidth = 4; for (let i = 0; i < 16; i++) { g.save(); g.translate(w / 2, w / 2); g.rotate(i * Math.PI / 8); g.beginPath(); g.ellipse(0, -110, 24, 90, 0, 0, 7); g.stroke(); g.restore(); } g.fillStyle = '#1f3448'; g.beginPath(); g.arc(w / 2, w / 2, 30, 0, 7); g.fill(); [[0, 0], [w, 0], [0, w], [w, w]].forEach(([x, y]) => { g.strokeStyle = '#b8795c'; for (const r of [50, 90, 130]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke(); } }); });
    const cg = add(new T.PlaneGeometry(8.4, 52), M({ map: rep(ceil, 2, 12) }), 0, 11.4, -24); cg.rotation.x = Math.PI / 2; box(17, .3, 52, pink, 0, 11.58, -24); [-1, 1].forEach(s => box(3.8, .2, 52, lime, s * 6.2, 11.35, -24));
    const win = bays.map(z => [z, 1.42, .95, 5.5, 2.1, 9]); along(8.1, 2.2, -50, 0, 11.4, win, .6, pink); win.forEach(h => { frameZ(7.76, h); jali(3, 7.1, 8.12, 4.4, h[0], Math.PI / 2); box(.4, .16, 3.5, cream, 7.7, .88, h[0]); });
    box(.6, 11.4, 52, pink, -8.2, 5.7, -24); bays.forEach(z => { const h = [z, 1.3, 1.1, 5.2, 1.9, 9]; frameZ(-7.76, h, world, .34, .28); box(.05, 6.6, 2.7, deep, -7.89, 4.3, z); jali(2.6, 6.6, -7.8, 4.3, z, Math.PI / 2, world, .62); });
    [-7.86, 7.76].forEach(x => { box(.12, .1, 52, cream, x, .78, -24); box(.16, .3, 52, cream, x, .15, -24); box(.2, .16, 52, cream, x, 9.7, -24); });
    for (let i = 0; i < 5; i++) lantern(0, 6.9, -4.5 - i * 10, 3.9);
  }
  function library(LZ0, LZ1) {
    const LL = LZ0 - LZ1, LC = (LZ0 + LZ1) / 2, door = [0, 2.4, 0, 4.3, 2.5, 11], end = [0, 1.42, 0, 3.1, 1.6, 9], W = [-54, -59, -64, -69, -74, -79].map(z => [z, 1.2, 7.75, 9.1, 1.5, 7]);
    across(-50.4, -8.5, 8.5, 0, 15, [door], .9, pink); frameX(-49.88, door, world, .5); frameX(-50.92, door, world, .5);
    along(8.1, LZ0, LZ1, 0, 12.4, W, .5, lime); W.forEach(h => { frameZ(7.8, h); jali(2.5, 3.2, 8.12, 9.25, h[0], Math.PI / 2, world, .5); });
    box(.5, 12.4, LL, lime, -8.1, 6.2, LC); W.forEach(h => { frameZ(-7.8, h); box(.05, 3, 2.4, pink, -7.86, 9.2, h[0]); });
    [-7.78, 7.78].forEach(x => { box(.16, .3, LL, pink, x, 11.7, LC); box(.12, .2, LL, pink, x, 7.45, LC); });
    across(-82.3, -8.5, 8.5, 0, 12.5, [end], .5, lime); frameX(-82, end); box(17, .3, .14, pink, 0, 11.7, -82.02); box(17, .2, .12, pink, 0, 7.45, -82.02);
    [-1, 1].forEach(s => { const h = [s * 4.4, 1.2, 7.75, 9.1, 1.5, 7]; frameX(-81.98, h); box(2.4, 3, .05, pink, s * 4.4, 9.2, -82.03); });
    fan(0, 9.4, -57, 2.6); fan(0, 9.4, -66, 2.6); fan(0, 9.4, -75, 2.6);
  }
  function chamber() {
    const W = [-86.5, -91, -95.5, -99.6].map(z => [z, 1.35, .9, 4.1, 1.75, 9]);
    box(.4, 8, 19, lime, -7, 4, -92); along(7.2, -82.5, -101.5, 0, 8, W, .5, lime); W.forEach(h => { frameZ(6.9, h); [-.67, 0, .67].forEach(o => box(.06, 6, .05, woodD, 7.2, 3.6, h[0] + o)); [2, 3.2, 4.4].forEach(y => box(.06, .05, 2.8, woodD, 7.2, y, h[0])); jali(2.7, 1.9, 7.16, 5.4, h[0], Math.PI / 2, world, .42); });
    box(15, 8, .4, lime, 0, 4, -101.4); box(15, .3, 19.4, lime, 0, 8.1, -92); for (let z = -84.5; z > -101; z -= 2.6) box(14, .34, .24, wood, 0, 7.8, z);
    across(-82.72, -7.2, 7.2, 0, 8, [[0, 1.42, 0, 3.1, 1.6, 9]], .3, lime); box(14, .22, .14, pink, 0, 7.1, -101.13); [-6.74, 6.88].forEach(x => box(.12, .22, 18.6, pink, x, 7.1, -92));
    fan(0, 5.9, -93.4, 2);
    files(-.75, 1.08, -94.7, 4, .1); files(.72, 1.08, -91.6, 3, -.2); files(-.8, 1.08, -91.4, 2, .3); files(5.6, 0, -99.9, 6, .1);
  }

  function chhatri(x, y, z, s, p) { const g = new T.Group(); g.position.set(x, y, z); g.scale.setScalar(s); p.add(g); add(new T.CylinderGeometry(1.35, 1.45, .3, 8), cream, 0, .15, 0, g); const l = []; for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4 + .3927; l.push([Math.cos(a) * 1.08, .3, Math.sin(a) * 1.08]); }
    inst(lathe([[.13, 0], [.13, .16], [.08, .24], [.085, 1.5], [.14, 1.66], [.14, 1.75]], 10), cream, l, g); add(new T.CylinderGeometry(1.22, 1.22, .3, 8), pinkS, 0, 2.18, 0, g); add(new T.CylinderGeometry(1.24, 1.85, .2, 8), cream, 0, 2.38, 0, g); dome(0, 2.46, 0, 1.12, 1.2, g); return g; }
  function dome(x, y, z, r, h, p) { const g = new T.Group(); g.position.set(x, y, z); p.add(g); const pts = [[1.02, 0], [1.02, .06], [.97, .08]]; for (let i = 0; i <= 26; i++) { const t = i / 26, a = t * Math.PI / 2; pts.push([Math.max(.02, (Math.cos(a) + .13 * Math.sin(a * 2) * (1 - t) - .05 * Math.sin(t * Math.PI))), .1 + .98 * Math.pow(Math.sin(a), 1.05) + .1 * t * t * t]); }
    add(lathe(pts.map(q => [q[0] * r, q[1] * h]), 64), cream, 0, 0, 0, g); const petals = []; add(lathe([[.3, 1.1], [.2, 1.2], [.05, 1.24], [.045, 1.3], [.12, 1.37], [.045, 1.44], [.035, 1.48], [.075, 1.53], [.02, 1.6], [0, 1.78]].map(q => [q[0] * r * .8, q[1] * h]), 20), brass, 0, 0, 0, g); return g; }
  function facade(F) {
    const wx = []; for (let i = 0; i < 6; i++) wx.push(12 + i * 3.5);
    const kang = new T.Shape(); kang.moveTo(-.24, 0); kang.lineTo(.24, 0); kang.lineTo(.24, .34); kang.quadraticCurveTo(.2, .56, 0, .8); kang.quadraticCurveTo(-.2, .56, -.24, .34); kang.lineTo(-.24, 0); const kg = new T.ExtrudeGeometry(kang, { depth: .18, bevelEnabled: false }), merlon = [], br = [];
    const glowT = tex(256, 256, g => { const q = g.createRadialGradient(128, 118, 6, 128, 128, 170); q.addColorStop(0, '#ffc873'); q.addColorStop(.35, '#e08a34'); q.addColorStop(1, '#6b3212'); g.fillStyle = q; g.fillRect(0, 0, 256, 256); });
    const glowP = (w, h, x, y, z, rx = 1, ox = 0, ry = 2) => { const t = rep(glowT, rx, ry); t.offset.x = ox; const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ map: t, fog: false })); m.position.set(x, y, z); F.add(m); };
    [-1, 1].forEach(s => { const lo = wx.map(x => [s * x, 1.25, 1.3, 3.6, 1.25, 9]), hi = wx.map(x => [s * x, 1.05, 6.7, 8.1, 1.05, 7]), a = s > 0 ? 9 : -32, b = s > 0 ? 32 : -9, m = (a + b) / 2;
      across(3, a, b, 0, 11.3, [...lo, ...hi], .7, pink, F); lo.forEach(h => { frameX(3.4, h, F, .24); }); hi.forEach(h => { frameX(3.4, h, F, .2); jali(2.2, 1.1, h[0], 7.2, 3.1, 0, F, .4); });
      glowP(23, 10, m, 5.6, 1.4, 23 / 3.5, s > 0 ? -.357 : -.214); box(23, 11.3, .3, pink, m, 5.65, .9, F); box(23, 1.3, 1.4, cream, m, .6, 3.4, F);
      [[5.75, 1.5], [10.35, 1.7]].forEach(([y, d]) => { const c = box(23.4, .12, d, cream, m, y, 3.3 + d / 2, F); c.rotation.x = .14; for (let x = a + .9; x < b; x += 1.75) br.push([x, y - .38, 3.6]); });
      box(23.2, .5, .5, cream, m, 11.45, 3.1, F); for (let x = a + .4; x < b; x += .62) merlon.push([x, 11.7, 3.05]);
      box(1.1, 11.3, 4, pink, s * 31.9, 5.65, 1.6, F); chhatri(s * 30.4, 11.7, 1.6, 1.25, F); chhatri(s * 20.8, 11.7, 1.6, 1.05, F); });
    const portal = [0, 3.1, 1.2, 5.9, 3.3, 13], side = [-5.75, 5.75].flatMap(x => [[x, 1.05, 1.3, 3.8, 1.2, 9], [x, 1.05, 7.2, 8.6, 1.1, 7]]);
    across(7, -8.2, 8.2, 0, 13.4, [portal, ...side], .8, pink, F); frameX(7.46, portal, F, .5); side.forEach(h => frameX(7.46, h, F, .24)); side.filter((_, i) => i % 2).forEach(h => jali(2.2, 1.2, h[0], 7.7, 7.1, 0, F, .4)); [-5.75, 5.75].forEach(x => glowP(2.8, 9.4, x, 6, 6.2));
    [-1, 1].forEach(s => { box(.8, 13.4, 4.4, pink, s * 7.8, 6.7, 5, F); box(.4, 10.5, 4, pink, s * 3.9, 6.4, 4.8, F); });
    glowP(4.6, 8.4, 0, 4.2, 2.3, 1, 0, 1); const inner = [0, 1.9, 1.2, 4.4, 2.1, 9]; across(2.75, -4, 4, 1.2, 11.4, [inner], .4, lime, F); frameX(3, inner, F, .34); box(8, .3, 4.4, lime, 0, 11.2, 5, F); box(16.4, .3, 5, pink, 0, 13.3, 5, F);
    { const c = box(17.6, .14, 1.7, cream, 0, 12, 8.1, F); c.rotation.x = .14; for (let x = -7.9; x <= 7.9; x += 1.58) br.push([x, 11.58, 7.6]); } box(16.8, .5, .6, cream, 0, 13.65, 7.1, F); for (let x = -7.9; x <= 7.9; x += .62) merlon.push([x, 13.9, 7.1]);
    inst(kg, cream, merlon, F); inst(new T.BoxGeometry(.2, .62, .5), cream, br, F);
    [-1, 1].forEach(s => { add(new T.CylinderGeometry(1.25, 1.35, 15, 8), pinkS, s * 8.9, 7.5, 7, F); [1.3, 5.7, 10.2, 14.7].forEach(y => add(new T.CylinderGeometry(1.5, 1.44, .32, 8), cream, s * 8.9, y, 7, F)); chhatri(s * 8.9, 14.9, 7, .98, F); });
    add(new T.CylinderGeometry(4.5, 4.7, 2.1, 16), pinkS, 0, 14.3, 1.6, F); add(new T.CylinderGeometry(5, 4.7, .3, 32), cream, 0, 15.4, 1.6, F); add(new T.CylinderGeometry(4.95, 4.95, .3, 32), cream, 0, 13.6, 1.6, F); dome(0, 15.5, 1.6, 4.35, 4.3, F);
    { const l = []; for (let i = 0; i < 16; i++) { const a = i * Math.PI / 8; l.push([Math.sin(a) * 4.62, 14.45, 1.6 + Math.cos(a) * 4.62, 1, 1, a]); } inst(new T.BoxGeometry(.7, 1.1, .12), warm, l, F); }
    box(3.3, 1.5, .1, navy, 0, 10.42, 7.42, F); k.sign(-.86, 11.06, 7.48, .0016, .0014, 60, new T.MeshBasicMaterial({ color: C('#d9b67a'), fog: false }), F, .9);
    // forecourt: pale path, clipped hedges and lamp posts
    const hedge = M({ color: C('#4d6148'), roughness: 1 }), lit = new T.MeshBasicMaterial({ color: C('#ffcf8a'), fog: false }), posts = [];
    box(7, .1, 40, pinkS, 0, -.13, 32, F); [-1, 1].forEach(q => { box(.5, .22, 40, cream, q * 3.7, -.08, 32, F); for (let z = 16; z < 31; z += 7) { box(2.2, .5, 5, hedge, q * 5.8, .1, z, F); posts.push([q * 4.4, -.1, z + 3.5]); } box(22, .75, 1.6, hedge, q * 21, .2, 8, F); });
    inst(lathe([[0, 0], [.22, 0], [.22, .3], [.08, .5], [.06, 2.7], [.16, 2.8], [.16, 2.85]], 12), brass, posts, F); inst(new T.SphereGeometry(.2, 16, 12), lit, posts.map(q => [q[0], 2.95, q[2]]), F);
    for (let i = 0; i < 7; i++) box(14 + i * 1.1, .18, 6 + i * .8, cream, 0, 1.1 - i * .18, 7.6 + i * .4, F);
  }
  return { corridor, library, chamber, facade };
}

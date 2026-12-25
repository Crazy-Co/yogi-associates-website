/* Courthouse scene: corridor, library, meeting room, facade. One number P (0 to 1) drives the camera. */
var BRANDMARK = 'M369 0L631 0L594 159L144 159L107 0L369 0ZM369 205L586 205C606 360 660 516 738 671C575 846 494 1021 424 1196C417 1216 409 1230 399 1230C392 1230 388 1227 388 1221L388 868C399 864 408 856 413 845C419 835 420 822 418 811C415 799 408 789 399 782L399 684L505 502L442 502L369 632L296 502L233 502L339 684L339 782C330 789 323 799 320 811C318 822 319 835 325 845C330 856 339 864 350 868L350 1221C350 1227 346 1230 339 1230C329 1230 321 1216 314 1196C244 1021 163 846 0 671C78 516 132 360 152 205L369 205ZM369 369C363 380 346 388 346 401C346 411 356 414 356 422L356 434C274 427 257 468 187 470L175 467C172 462 168 459 163 458C159 456 153 457 149 460C145 463 143 468 142 473C142 478 143 482 147 486C151 490 155 491 160 491L106 641L99 645C94 648 96 654 98 658C111 684 140 697 171 697C201 697 230 684 243 658C246 652 247 648 242 645L236 641L182 502L189 494C241 490 271 467 317 467C343 468 343 494 369 496C395 494 395 468 421 467C467 467 497 490 549 494L556 502L502 641L496 645C491 648 492 652 495 658C508 684 537 697 567 697C598 697 627 684 640 658C642 654 644 648 639 645L632 641L578 491C583 491 587 490 591 486C595 482 596 478 596 473C595 468 593 463 589 460C585 457 579 456 575 458C570 459 566 462 563 467L551 470C481 468 464 427 382 434L382 422C382 414 392 411 392 401C392 388 375 380 369 369ZM566 512L621 642L515 642ZM172 512L223 642L117 642Z'; // 738 by 1230, also used on the books
function createCourthouse(canvas, opt) {
  opt = Object.assign({ shadow: 2048, ratio: 1, dust: 260, books: null, style: 'indian' }, opt); const IN = opt.style === 'indian', spin = [];
  const T = THREE, C = h => new T.Color(h).convertSRGBToLinear();
  const R = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: !!opt.still });
  R.setPixelRatio(opt.ratio); R.outputEncoding = T.sRGBEncoding;
  R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1;
  R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap;
  const S = new T.Scene(), cam = new T.PerspectiveCamera(46, 1, .1, 260);
  S.fog = new T.Fog(C('#8f8674'), 26, 150);
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

  // ---------- textures ----------
  const tex = (w, h, draw, rx, ry) => { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
    const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.encoding = T.sRGBEncoding; t.anisotropy = 8; if (rx) t.repeat.set(rx, ry); return t; };
  const veins = (g, w, h, base, col, n) => { g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 2600; i++) { g.fillStyle = `rgba(${col},${rnd() * .05})`; const s = 2 + rnd() * 34; g.beginPath(); g.ellipse(rnd() * w, rnd() * h, s, s * .5, rnd() * 3, 0, 7); g.fill(); }
    for (let i = 0; i < n; i++) { let x = rnd() * w, y = rnd() * h; g.strokeStyle = `rgba(${col},${.08 + rnd() * .16})`; g.lineWidth = .5 + rnd() * 1.4; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 14; k++) g.lineTo(x += 12 + rnd() * 26, y += (rnd() - .4) * 34); g.stroke(); } };
  const stoneT = tex(512, 512, (g, w, h) => veins(g, w, h, '#ded2bd', '120,98,70', 12));
  const blockT = tex(1024, 1024, (g, w, h) => { veins(g, w, h, '#d6c9b2', '120,98,70', 16); g.strokeStyle = 'rgba(84,68,48,.42)'; g.lineWidth = 3;
    for (let r = 0; r < 4; r++) { g.strokeRect(-5, r * 256, w + 10, 256); for (let c = 0; c < 2; c++) { const x = c * 512 + (r % 2) * 256; g.beginPath(); g.moveTo(x, r * 256); g.lineTo(x, r * 256 + 256); g.stroke(); } } });
  const floorT = tex(1024, 1024, (g, w, h) => { veins(g, w, h, '#cfc2ab', '110,90,66', 30); g.save(); g.globalAlpha = .9;
    g.fillStyle = '#22303d'; [[0, 0], [w, 0], [0, h], [w, h], [w / 2, h / 2]].forEach(([x, y]) => { g.beginPath(); g.moveTo(x - 92, y); g.lineTo(x, y - 92); g.lineTo(x + 92, y); g.lineTo(x, y + 92); g.fill(); }); g.restore();
    g.strokeStyle = 'rgba(70,58,42,.5)'; g.lineWidth = 2.5; g.beginPath(); g.moveTo(0, 0); g.lineTo(w, h); g.moveTo(w, 0); g.lineTo(0, h); g.stroke(); });
  const woodT = (b, d) => tex(512, 512, (g, w, h) => { g.fillStyle = b; g.fillRect(0, 0, w, h); for (let i = 0; i < 700; i++) { g.strokeStyle = `rgba(${d},${rnd() * .2})`; g.lineWidth = .5 + rnd() * 2; const x = rnd() * w; g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + rnd() * 14, h * .3, x - rnd() * 14, h * .7, x, h); g.stroke(); } });
  const paperT = i => tex(420, 594, (g, w, h) => { g.fillStyle = '#f7f1e3'; g.fillRect(0, 0, w, h); g.strokeStyle = '#b8995f'; g.lineWidth = 2; g.strokeRect(20, 20, w - 40, h - 40);
    g.fillStyle = '#1b2b3a'; g.fillRect(w / 2 - 74, 62, 148, 9); g.fillRect(w / 2 - 44, 82, 88, 5); g.fillStyle = 'rgba(40,48,58,.55)';
    for (let r = 0; r < 24; r++) { if (r % (6 + i) == 5) continue; g.fillRect(56 + (r % (6 + i) == 0 ? 24 : 0), 122 + r * 16, (r % (6 + i) == 4 ? 150 : w - 112 - rnd() * 26) - (r % (6 + i) == 0 ? 24 : 0), 4); }
    g.strokeStyle = '#7d2a2a'; g.lineWidth = 3; g.beginPath(); g.arc(w - 92, h - 82, 24, 0, 7); g.stroke(); });
  const glow = tex(64, 64, g => { const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, 'rgba(255,240,210,1)'); r.addColorStop(1, 'rgba(255,240,210,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); });
  const M = (o) => { const m = new T.MeshStandardMaterial(Object.assign({ roughness: .8, metalness: 0 }, o)); return m; };
  const rep = (t, x, y) => { const n = t.clone(); n.needsUpdate = true; n.repeat.set(x, y); return n; };
  const stone = M({ map: rep(stoneT, 1, 3), roughness: .62 }), wall = M({ map: rep(blockT, .22, .22) }), trim = M({ map: rep(stoneT, .5, .5), color: C('#fff6e4'), roughness: .6 });
  const wood = M({ map: rep(woodT('#4b3425', '20,12,8'), 1, 1), roughness: .5 }), woodD = M({ map: rep(woodT('#3a2618', '12,6,2'), 1, 1), roughness: .55 });
  const TH = opt.theme || {}, brass = M({ color: C(TH.gold || '#c5a46d'), metalness: .75, roughness: .34, emissive: C('#4a3717'), emissiveIntensity: .5 }), navy = M({ color: C(TH.gold && TH.navy !== '#101D2B' ? TH.mid : '#1b2f42'), roughness: .75 }), leather = M({ color: C('#22394d'), roughness: .5 });

  wall.userData.tile = trim.userData.tile = true;
  // ---------- helpers ----------
  const world = new T.Group(); S.add(world);
  const add = (geo, mat, x = 0, y = 0, z = 0, p = world, sh = true) => { const m = new T.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = sh; m.receiveShadow = true; p.add(m); return m; };
  const box = (w, h, d, mat, x, y, z, p, sh) => { const g = new T.BoxGeometry(w, h, d); if (mat.userData.tile) boxUV(g, w, h, d); return add(g, mat, x, y, z, p, sh); };
  function boxUV(g, w, h, d) { const u = g.attributes.uv, dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]]; for (let i = 0; i < 24; i++) { const s = dims[i >> 2]; u.setXY(i, u.getX(i) * s[0], u.getY(i) * s[1]); } }
  const inst = (geo, mat, list, p = world) => { const m = new T.InstancedMesh(geo, mat, list.length), o = new T.Object3D(); list.forEach((l, i) => { o.position.set(l[0], l[1], l[2]); o.scale.setScalar(l[3] || 1); if (l[4]) o.scale.y = l[4]; o.rotation.set(0, l[5] || 0, 0); o.updateMatrix(); m.setMatrixAt(i, o.matrix); }); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; p.add(m); return m; };
  const lathe = (pts, n = 48) => new T.LatheGeometry(pts.map(p => new T.Vector2(p[0], p[1])), n);

  // ---------- column ----------
  const shaft = (() => { const N = 24, seg = N * 8, g = new T.CylinderGeometry(1, 1, 1, seg, 14, true), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) { const y = p.getY(i) + .5, a = Math.atan2(p.getZ(i), p.getX(i)), f = Math.abs(Math.sin(a * N / 2)); const e = .56 - .09 * Math.pow(y, 1.7), fade = Math.min(1, Math.min(y, 1 - y) * 26); const r = e * (1 - .075 * Math.pow(f, .7) * fade); p.setXYZ(i, Math.cos(a) * r, y * 5.7 + .72, Math.sin(a) * r); }
    g.computeVertexNormals(); return g; })();
  const cbase = lathe([[0, 0], [.86, 0], [.86, .2], [.8, .22], [.83, .3], [.8, .4], [.7, .44], [.66, .5], [.72, .56], [.7, .64], [.6, .68], [.57, .74]]);
  const ccap = lathe([[.47, 6.36], [.52, 6.42], [.52, 6.47], [.48, 6.5], [.5, 6.62], [.56, 6.78], [.7, 6.92], [.76, 6.96], [.76, 7], [0, 7]]);
  const columns = (pos, p) => { inst(shaft, stone, pos, p); inst(cbase, trim, pos, p); inst(ccap, trim, pos, p); inst(new T.BoxGeometry(1.62, .22, 1.62), trim, pos.map(q => { const s = q[3] || 1; return [q[0], q[1] + 7.1 * s, q[2], s]; }), p); inst(new T.BoxGeometry(1.8, .16, 1.8), trim, pos.map(q => [q[0], q[1] + .02, q[2], q[3] || 1]), p); };

  // wall in the YZ plane with arched holes
  function archWall(x, z0, z1, y0, y1, holes, thick, mat, p = world) {
    const s = new T.Shape(); s.moveTo(-z0, y0); s.lineTo(-z1, y0); s.lineTo(-z1, y1); s.lineTo(-z0, y1); s.lineTo(-z0, y0);
    holes.forEach(([c, hw, b, sp]) => { const h = new T.Path(); h.moveTo(-c - hw, b); h.lineTo(-c - hw, sp); h.absarc(-c, sp, hw, Math.PI, 0, true); h.lineTo(-c + hw, b); h.lineTo(-c - hw, b); s.holes.push(h); });
    const m = add(new T.ExtrudeGeometry(s, { depth: thick, bevelEnabled: false, curveSegments: 28 }), mat, x - thick / 2, 0, 0, p); m.rotation.y = Math.PI / 2; return m; }
  // wall in the XY plane with arched holes
  function crossWall(z, x0, x1, y0, y1, holes, thick, mat, p = world) {
    const s = new T.Shape(); s.moveTo(x0, y0); s.lineTo(x1, y0); s.lineTo(x1, y1); s.lineTo(x0, y1); s.lineTo(x0, y0);
    holes.forEach(([c, hw, b, sp]) => { const h = new T.Path(); h.moveTo(c - hw, b); h.lineTo(c - hw, sp); h.absarc(c, sp, hw, Math.PI, 0, true); h.lineTo(c + hw, b); h.lineTo(c - hw, b); s.holes.push(h); });
    return add(new T.ExtrudeGeometry(s, { depth: thick, bevelEnabled: false, curveSegments: 28 }), mat, 0, 0, z - thick / 2, p); }
  const ring = (r, t, d) => { const s = new T.Shape(); s.absarc(0, 0, r + t, 0, Math.PI, false); s.absarc(0, 0, r, Math.PI, 0, true); return new T.ExtrudeGeometry(s, { depth: d, bevelEnabled: false, curveSegments: 30 }); };

  // ---------- corridor (z 2 to -50) ----------
  const bays = []; for (let i = 0; i < 10; i++) bays.push(-2 - i * 5);
  const colZ = []; for (let i = 0; i <= 10; i++) colZ.push(.5 - i * 5);
  const warm = new T.MeshBasicMaterial({ color: C('#ffc67a'), fog: false }), X = IN ? indianParts(T, { add, box, inst, lathe, M, C, tex, rep, veins, world, brass, wood, woodD, navy, trim, warm, spin, rnd, sign }) : null;
  if (IN) X.corridor(bays, colZ); else {
  columns(colZ.flatMap(z => [[-4.2, 0, z], [4.2, 0, z]]));
  [-4.2, 4.2].forEach(x => { archWall(x, 2.2, -50, 7.2, 10.3, bays.map(z => [z, 1.72, 7.2, 7.21]), 1.05, wall); box(1.35, .3, 52, trim, x, 10.35, -24); box(1.2, .14, 52, trim, x, 10.05, -24); });
  [-4.2, 4.2].forEach(x => bays.forEach(z => { const a = add(ring(1.72, .2, 1.2), trim, x - .6, 7.2, z); a.rotation.y = Math.PI / 2; }));
  // vault and ribs
  const vault = add(new T.CylinderGeometry(4.2, 4.2, 52, 48, 1, true, -Math.PI / 2, Math.PI), M({ map: rep(blockT, 3, 9), side: T.DoubleSide }), 0, 10.4, -24); vault.rotation.x = -Math.PI / 2; vault.rotation.order = 'XYZ';
  colZ.forEach(z => add(ring(3.88, .42, .7), trim, 0, 10.4, z - .35));
  [-1, 1].forEach(s => box(3.6, .3, 52, wall, s * 6.4, 10.2, -24));
  // side walls
  archWall(8.1, 2.2, -50, 0, 10.4, bays.map(z => [z, 1.35, 1.1, 6.9]), .7, wall);
  box(.6, 10.4, 52, wall, -8.2, 5.2, -24);
  bays.forEach(z => { const n = add(ring(1.35, .22, .16), trim, -7.92, 5.6, z); n.rotation.y = Math.PI / 2; [-1, 1].forEach(s => box(.16, 4.6, .22, trim, -7.84, 3.3, z + s * 1.46)); box(.24, .2, 3.3, trim, -7.84, .95, z);
    const w = add(ring(1.35, .24, .2), trim, 7.62, 6.9, z); w.rotation.y = Math.PI / 2; [-1, 1].forEach(s => box(.2, 5.8, .24, trim, 7.7, 4, z + s * 1.47)); box(.5, .2, 3.4, trim, 7.65, 1, z); });
  const mull = []; bays.forEach(z => { for (const o of [-.45, .45]) mull.push([z + o]); });
  mull.forEach(([z]) => box(.07, 7, .05, woodD, 8.1, 4.6, z)); bays.forEach(z => [2.6, 4.1, 5.6, 6.9].forEach(y => box(.07, .05, 2.7, woodD, 8.1, y, z)));
  }
  const sky = new T.MeshBasicMaterial({ color: C('#f6e6c8'), fog: false }), inside = new T.Group(); world.add(inside);
  const sp = (w, h, x, y, z, ry) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), sky); m.position.set(x, y, z); m.rotation.y = ry; inside.add(m); };
  sp(120, 22, 11, 8, -52, -Math.PI / 2);

  // ---------- library (z -50 to -82) ----------
  if (!IN) crossWall(-50.4, -8.5, 8.5, 0, 15, [[0, 2.5, 0, 5.4]], .9, wall);
  if (!IN) { const a = add(ring(2.5, .34, 1.2), trim, 0, 5.4, -51); [-1, 1].forEach(s => box(.34, 5.4, 1.2, trim, s * 2.67, 2.7, -50.4)); }
  const LZ0 = -51, LZ1 = -82, LL = LZ0 - LZ1, LC = (LZ0 + LZ1) / 2;
  if (IN) { X.library(LZ0, LZ1); box(17, .4, LL, woodD, 0, 12.5, LC); } else {
  archWall(8.1, LZ0, LZ1, 0, 12.4, [-54, -59, -64, -69, -74, -79].map(z => [z, 1.3, 7.7, 9.8]), .5, wall);
  box(.5, 12.4, LL, wall, -8.1, 6.2, LC); box(17, .4, LL, woodD, 0, 12.5, LC); }
  for (let z = -53; z > -82; z -= 3.2) box(16, .5, .35, wood, 0, 12.1, z, world, false); [-4, 0, 4].forEach(x => box(.35, .5, LL, wood, x, 12.1, LC, world, false));
  const bookCols = ['#1c3044', '#22384c', '#4a2a2a', '#7a6547', '#2b3a3a', '#a8977a', '#2a3440', '#54402f', '#b9ab8e', '#172a3a'].map(C), books = [];
  function shelfBay(cx, cz, along, ry, h = 7) { // one bay of shelving, 2.9 wide
    const g = new T.Group(); g.position.set(cx, 0, cz); g.rotation.y = ry; world.add(g);
    box(2.9, 1.05, .74, wood, 0, .52, .1, g); box(3, .1, .86, woodD, 0, 1.08, .1, g); box(1.2, .72, .05, woodD, -.7, .54, .49, g); box(1.2, .72, .05, woodD, .7, .54, .49, g); [-.18, .18].forEach(x => add(new T.SphereGeometry(.028, 10, 8), brass, x, .58, .53, g));
    box(2.9, h - 1, .06, woodD, 0, h / 2 + .5, -.22, g); [-1.45, 1.45].forEach(x => { box(.16, h, .56, wood, x, h / 2, .04, g); });
    box(3.2, .16, .72, wood, 0, h + .02, .08, g); box(3.3, .12, .84, wood, 0, h + .16, .1, g);
    const n = 6, sh = (h - 1.2) / n; for (let r = 0; r < n; r++) { const y = 1.14 + r * sh; if (r) box(2.8, .05, .5, wood, 0, y - .03, .03, g);
      let x = -1.35; while (x < 1.3) { const run = 4 + rnd() * 9 | 0, col = bookCols[rnd() * bookCols.length | 0], hh = sh * (.68 + rnd() * .16), w = .055 + rnd() * .035; if (rnd() < .07) { x += .22; continue; }
        for (let k = 0; k < run && x < 1.34 - w; k++) { const v = new T.Vector3(x + w / 2, y + hh / 2, .08 + rnd() * .03).applyAxisAngle(new T.Vector3(0, 1, 0), ry); books.push([v.x + cx, v.y, v.z + cz, w * .95, hh * (.97 + rnd() * .04), ry, col, rnd()]); x += w; } } } }
  for (let z = -53; z > -81; z -= 3.06) { shelfBay(-7.5, z, 1, Math.PI / 2); shelfBay(7.5, z, 1, -Math.PI / 2); }
  [-6, -2.95 - .1, 3.05, 6.1].forEach(x => shelfBay(x, -81.6, 0, 0));
  if (IN) { [-5.6, -2.68, 2.68, 5.6].forEach(x => shelfBay(x, -100.85, 0, 0, 6)); for (let z = -85.6; z > -98; z -= 3.02) shelfBay(-6.45, z, 1, Math.PI / 2, 6); }
  const SLOT = [[-1, -67.4], [1, -67.4], [1, -72.6], [-1, -72.6], [-1, -77.6], [1, -77.6]], SY = 3.5; // left or right shelf, distance along it
  for (let i = books.length; i--;) { const k = books[i]; if (Math.abs(k[1] - SY) < .5 && SLOT.some(q => k[0] * q[0] > 6 && Math.abs(k[2] - q[1]) < .11)) books.splice(i, 1); }
  { const o = new T.Object3D(), c = new T.Color(), a = new T.InstancedMesh(new T.BoxGeometry(1, 1, .3), M({ roughness: .55 }), books.length), b = new T.InstancedMesh(new T.BoxGeometry(1, 1, .304), brass, books.length * 2);
    books.forEach((k, i) => { o.position.set(k[0], k[1], k[2]); o.rotation.set(0, k[5], 0); o.scale.set(k[3], k[4], 1); o.updateMatrix(); a.setMatrixAt(i, o.matrix); a.setColorAt(i, c.copy(k[6]).multiplyScalar(.8 + k[7] * .4)); [.3, -.27].forEach((d, j) => { o.position.y = k[1] + d * k[4]; o.scale.set(k[3] * 1.005, .012, 1); o.updateMatrix(); b.setMatrixAt(i * 2 + j, o.matrix); }); });
    a.receiveShadow = true; a.castShadow = false; a.frustumCulled = b.frustumCulled = false; world.add(a, b); }
  if (!IN) { crossWall(-82.3, -8.5, 8.5, 0, 12.5, [[0, 1.5, 0, 4.2]], .5, wall); add(ring(1.5, .24, .9), trim, 0, 4.2, -82.7); [-1, 1].forEach(s => box(.24, 4.2, .9, trim, s * 1.62, 2.1, -82.25)); }
  // reading table and lamps
  const lampShade = lathe([[.1, .3], [.2, .28], [.36, .05], [.35, .04], [.19, .26], [.1, .28]], 32), shadeM = M({ color: C('#23443a'), emissive: C('#5e8a5a'), emissiveIntensity: .35, side: T.DoubleSide, roughness: .3 });
  const lamp = (x, y, z) => { add(new T.CylinderGeometry(.16, .19, .05, 28), brass, x, y + .03, z); add(new T.CylinderGeometry(.02, .02, .5, 12), brass, x, y + .28, z); add(lampShade, shadeM, x, y + .4, z); add(new T.SphereGeometry(.07, 12, 10), new T.MeshBasicMaterial({ color: C('#ffe2a8') }), x, y + .45, z, world, false); };
  const openBook = (x, y, z, r) => { const g = new T.Group(); g.position.set(x, y, z); g.rotation.y = r; world.add(g); box(.72, .03, .5, leather, 0, .015, 0, g); [-1, 1].forEach(s => { const m = box(.33, .05, .46, M({ color: C('#f3ead6') }), s * .17, .06, 0, g); m.rotation.z = -s * .1; }); };
  const stack = (x, y, z, n) => { for (let i = 0; i < n; i++) { const m = box(.42 - rnd() * .06, .075, .58 - rnd() * .08, M({ color: bookCols[(i * 3 + n) % 6], roughness: .55 }), x, y + .04 + i * .076, z); m.rotation.y = (rnd() - .5) * .5; } };
  box(1.9, .1, 9, wood, 3.1, .98, -67); box(1.7, .16, 8.8, woodD, 3.1, .86, -67); [-62.9, -67, -71.1].forEach(z => [-.72, .72].forEach(x => add(lathe([[0, 0], [.09, 0], [.09, .1], [.05, .16], [.1, .4], [.06, .62], [.09, .8], [0, .8]], 20), wood, 3.1 + x, 0, z)));
  [-64.2, -67, -69.8].forEach(z => lamp(3.1, 1.03, z)); openBook(2.7, 1.04, -65.5, .2); openBook(3.4, 1.04, -68.4, -2.8); stack(3.55, 1.03, -63.4, 5); stack(2.7, 1.03, -70.6, 4);

  // ---------- meeting room (z -83 to -101) ----------
  const panel = M({ map: rep(woodT('#574030', '26,15,9'), 1, 1), roughness: .5 });
  if (IN) X.chamber(); else {
  box(.4, 8, 19, panel, -7, 4, -92); archWall(7.2, -82.5, -101.5, 0, 8, [-86.5, -91, -95.5, -99.6].map(z => [z, 1.45, .5, 5.2]), .5, wall); box(15, 8, .4, panel, 0, 4, -101.4); box(15, .4, 19.4, trim, 0, 8.1, -92);
  crossWall(-82.72, -7.2, 7.2, 0, 8, [[0, 1.5, 0, 4.2]], .3, panel);
  for (let i = -3; i <= 3; i++) { const x = i * 1.95; if (Math.abs(i) > 1) { box(1.5, 4.6, .07, woodD, x, 4.6, -101.17); box(1.3, 4.4, .08, panel, x, 4.6, -101.14); } box(1.5, 1.2, .07, woodD, x, 1.1, -101.17); box(1.3, 1, .08, panel, x, 1.1, -101.14); }
  for (let i = 0; i < 8; i++) { const z = -84.4 - i * 2.2; box(.07, 4.6, 1.7, woodD, -6.78, 4.6, z); box(.08, 4.4, 1.5, panel, -6.75, 4.6, z); box(.07, 1.2, 1.7, woodD, -6.78, 1.1, z); box(.08, 1, 1.5, panel, -6.75, 1.1, z); }
  [2, 7.4].forEach(y => { box(14, .14, .16, wood, 0, y, -101.1); box(.16, .14, 18.6, wood, -6.72, y, -92); });
  [-86.5, -91, -95.5, -99.6].forEach(z => { [-.72, 0, .72].forEach(o => box(.07, 6.2, .05, woodD, 7.2, 3.5, z + o)); [2, 3.6, 5.2].forEach(y => box(.07, .05, 2.9, woodD, 7.2, y, z)); });
  }
  // carved relief of the pointed arch on the end wall
  { const s = new T.Shape(); s.moveTo(-1.35, 0); s.lineTo(1.35, 0); s.lineTo(1.35, 2.5); s.bezierCurveTo(1.35, 3.6, .5, 3.9, 0, 4.4); s.bezierCurveTo(-.5, 3.9, -1.35, 3.6, -1.35, 2.5); s.lineTo(-1.35, 0); add(new T.ExtrudeGeometry(s, { depth: .08, bevelEnabled: false }), brass, 0, 2.45, -101.17); const q = add(new T.ExtrudeGeometry(s, { depth: .1, bevelEnabled: false }), navy, 0, 2.52, -101.16); q.scale.set(.95, .955, 1);
    sign(-.72, 5.0, -101.05, .00135, 1, .05, brass, undefined, 2.1); }
  // the office sign: the built-in monogram in relief, the uploaded logo as a plate, or nothing (logo: false)
  function sign(x, y, z, s, sz, depth, m, parent, big = 1) { if (opt.logo === false) return; if (!opt.logo) { const k = 800 * s * big / 1230, a = add(new T.ExtrudeGeometry(mono(), { depth, bevelEnabled: false, curveSegments: 6 }), m, -369 * k, y - 400 * s + 615 * k, z, parent); a.scale.set(k, -k, sz); return; }
    const i = opt.logo, w = 1100 * s, h = 800 * s, k = Math.min(w * 1.15 / i.width, h * 1.15 / i.height), t = tex(1024, Math.max(1, Math.round(1024 * i.height / i.width)), (g, a, b) => g.drawImage(i, 0, 0, a, b)); add(new T.PlaneGeometry(i.width * k, i.height * k), new T.MeshBasicMaterial({ map: t, transparent: true, fog: false }), x + w / 2, y - h / 2, z + depth * sz + .02, parent); }
  function mono() { // the mark as solid shapes: pieces that run clockwise are filled, the others are holes in the piece before them
    const out = []; BRANDMARK.match(/M[^M]*/g).forEach(d => { const p = new T.Shape(); (d.match(/[MLCZ][^MLCZ]*/g)).forEach(c => { const n = (c.match(/-?[\d.]+/g) || []).map(Number); for (let i = 0; i < n.length; i += c[0] === 'C' ? 6 : 2) c[0] === 'M' ? p.moveTo(n[0], n[1]) : c[0] === 'L' ? p.lineTo(n[i], n[i + 1]) : p.bezierCurveTo(...n.slice(i, i + 6)); });
      if (T.ShapeUtils.area(p.getPoints(4)) > 0 || !out.length) out.push(p); else out[out.length - 1].holes.push(new T.Path(p.getPoints(8))); }); return out; }
  box(6.6, .08, 9.6, M({ color: C('#22374a'), roughness: 1 }), 0, .03, -93.4); box(6.2, .09, 9.2, M({ color: C('#8d7750'), roughness: 1 }), 0, .031, -93.4); box(6.1, .1, 9.1, M({ color: C('#1d3042'), roughness: 1 }), 0, .032, -93.4);
  const tb = new T.Shape(); { const w = 1.25, l = 2.7, r = .5; tb.moveTo(-w + r, -l); tb.lineTo(w - r, -l); tb.quadraticCurveTo(w, -l, w, -l + r); tb.lineTo(w, l - r); tb.quadraticCurveTo(w, l, w - r, l); tb.lineTo(-w + r, l); tb.quadraticCurveTo(-w, l, -w, l - r); tb.lineTo(-w, -l + r); tb.quadraticCurveTo(-w, -l, -w + r, -l); }
  const tt = add(new T.ExtrudeGeometry(tb, { depth: .09, bevelEnabled: true, bevelSize: .03, bevelThickness: .02, bevelSegments: 3 }), M({ color: C('#6a432a'), roughness: .3 }), 0, 1.06, -93.4); tt.rotation.x = Math.PI / 2; [-1.5, 1.5].forEach(z => { box(.5, .9, .5, woodD, 0, .5, -93.4 + z); box(1.3, .1, .7, woodD, 0, .1, -93.4 + z); });
  const chair = (x, z, r) => { const g = new T.Group(); g.position.set(x, 0, z); g.rotation.y = r; world.add(g); box(.72, .14, .7, leather, 0, .62, 0, g); const b = box(.72, .95, .12, leather, 0, 1.14, -.34, g); b.rotation.x = -.12; box(.76, .05, .74, woodD, 0, .53, 0, g); [[-.32, -.3], [.32, -.3], [-.32, .3], [.32, .3]].forEach(([a, c]) => box(.06, .52, .06, woodD, a, .26, c, g)); [-.38, .38].forEach(a => { box(.07, .05, .6, wood, a, .92, .02, g); box(.05, .3, .05, wood, a, .78, .26, g); }); };
  [-95.1, -93.4, -91.7].forEach(z => { chair(-1.95, z, Math.PI / 2); chair(1.95, z, -Math.PI / 2); }); chair(0, -96.9, 0);
  openBook(.2, 1.09, -92.6, .3); stack(-.7, 1.08, -94.6, 3); lamp(.65, 1.08, -95.2); const pp = add(new T.PlaneGeometry(.42, .6), M({ map: paperT(1) }), -.45, 1.095, -92.3); pp.rotation.set(-Math.PI / 2, 0, .2);
  if (!IN) { add(new T.CylinderGeometry(.015, .015, 2.6, 8), brass, 0, 6.7, -93.4); const t = add(new T.TorusGeometry(1.15, .035, 12, 60), brass, 0, 5.3, -93.4); t.rotation.x = Math.PI / 2; for (let i = 0; i < 10; i++) { const a = i / 10 * 6.283; add(new T.SphereGeometry(.09, 14, 10), new T.MeshBasicMaterial({ color: C('#ffe9bd') }), Math.cos(a) * 1.15, 5.42, -93.4 + Math.sin(a) * 1.15, world, false); } for (let i = 0; i < 3; i++) { const a = i / 3 * 6.283; const w = add(new T.CylinderGeometry(.008, .008, 1.3, 6), brass, Math.cos(a) * .57, 5.6, -93.4 + Math.sin(a) * .57); w.lookAt(0, 6.1, -93.4); w.rotateX(Math.PI / 2); } }

  // ---------- facade (z 2 and forward) ----------
  const F = new T.Group(); S.add(F);
  if (IN) X.facade(F); else {
  crossWall(2.6, -19, 19, 0, 12.4, [[0, 1.9, 0, 5.2], [-6, 1.3, 1.2, 5.2], [6, 1.3, 1.2, 5.2], [-12.4, 1.2, 1.4, 5.2], [12.4, 1.2, 1.4, 5.2], [-16.4, 1.2, 1.4, 5.2], [16.4, 1.2, 1.4, 5.2]], .8, wall, F);
  [-6, 6, -12.4, 12.4, -16.4, 16.4].forEach(x => { const m = new T.Mesh(new T.PlaneGeometry(3, 7), warm); m.position.set(x, 4, 2.3); F.add(m); [-.4, .4].forEach(o => box(.06, 6, .05, woodD, x + o, 4, 2.5, F)); [2.6, 3.9, 5.2].forEach(y => box(2.7, .05, .05, woodD, x, y, 2.5, F)); });
  [0, -6, 6, -12.4, 12.4, -16.4, 16.4].forEach(x => { const r = x ? (Math.abs(x) > 10 ? 1.2 : 1.3) : 1.9; add(ring(r, .26, .2), trim, x, 5.2, 2.95, F); });
  columns([-8.4, -5, -1.95 - .0, 1.95, 5, 8.4].map(x => [x * 1.04, 1.2, 8.2, 1.22]), F);
  columns([-8.4, 8.4].map(x => [x * 1.04, 1.2, 4.2, 1.22]), F);
  box(20.6, 1.1, 7.6, trim, 0, 10.6, 5.6, F); box(21.4, .35, 8.2, trim, 0, 11.3, 5.6, F); box(20.6, .7, 7.4, wall, 0, 11.8, 5.6, F); box(22, .32, 8.6, trim, 0, 12.3, 5.6, F);
  { const den = []; for (let x = -10.2; x <= 10.2; x += .48) den.push([x, 11.02, 9.5]); inst(new T.BoxGeometry(.24, .22, .22), trim, den, F);
    const s = new T.Shape(); s.moveTo(-10.6, 0); s.lineTo(10.6, 0); s.lineTo(0, 3.7); s.lineTo(-10.6, 0); add(new T.ExtrudeGeometry(s, { depth: 6.6, bevelEnabled: false }), wall, 0, 12.45, 2.6, F);
    [-1, 1].forEach(k => { const m = box(11.9, .36, 8.4, trim, k * 5.5, 14.5, 5.7, F); m.rotation.z = -k * Math.atan2(3.7, 10.6); });
    sign(-1.02, 15.0, 9.2, .0019, .0014, 60, brass, F, 1.3); }
  for (let i = 0; i < 7; i++) box(22 + i * 1.1, .18, 8 + i * .8 + 1.4, trim, 0, 1.1 - i * .18, 6.2 + i * .4, F);
  [-1, 1].forEach(s => { box(17, 1.2, 5, wall, s * 27.5, 13, 0, F); box(17, 12.4, 5, wall, s * 27.5, 6.2, 0, F); box(17.6, .4, 5.6, trim, s * 27.5, 12.4, 0, F); for (let i = 0; i < 4; i++) { const x = s * (21.6 + i * 4); const g = new T.Mesh(new T.PlaneGeometry(2, 5.6), warm); g.position.set(x, 4.8, 2.53); F.add(g); add(ring(1, .24, .24), trim, x, 7.6, 2.5, F); const c = new T.Mesh(new T.CircleGeometry(1, 28, 0, Math.PI), warm); c.position.set(x, 7.6, 2.53); F.add(c); box(.06, 6.4, .06, woodD, x, 5.2, 2.56, F); [3.4, 4.8, 6.2, 7.6].forEach(y => box(2, .05, .06, woodD, x, y, 2.56, F)); } box(8.8, 1, .5, trim, s * 14.5, 12.4, 2.8, F); });
  }
  const plaza = add(new T.PlaneGeometry(160, 90), M({ map: rep(blockT, 26, 15), color: C('#8d98a4'), roughness: .95 }), 0, -.16, 48, F); plaza.rotation.x = -Math.PI / 2;
  const dome = new T.Mesh(new T.SphereGeometry(220, 32, 24), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, fog: false, vertexShader: 'varying vec3 v;void main(){v=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 v;void main(){float h=clamp(v.y*1.9+.02,0.,1.);vec3 c=mix(vec3(.80,.62,.42),vec3(.30,.36,.43),smoothstep(0.,.2,h));c=mix(c,vec3(.063,.114,.169),smoothstep(.14,.72,h));gl_FragColor=vec4(c,1.);}' })); F.add(dome);

  { const m = new T.Mesh(new T.PlaneGeometry(4.4, 8), warm); m.position.set(0, 4, 2.1); F.add(m); }
  // ---------- join fixed parts that share a material, in 16 m lengths, so the graphics card gets far fewer calls ----------
  function merge(root, skip) {
    root.updateMatrixWorld(true); const sets = new Map(), inv = new T.Matrix4().copy(root.matrixWorld).invert();
    const walk = o => { if (skip.includes(o)) return; if (o.isMesh && !o.isInstancedMesh && !o.customDepthMaterial && !o.material.isShaderMaterial && o.geometry.attributes.uv && o.geometry.attributes.normal) { const m = new T.Matrix4().multiplyMatrices(inv, o.matrixWorld), key = [o.material.uuid, o.castShadow, o.receiveShadow, Math.round(m.elements[14] / 16)].join(); if (!sets.has(key)) sets.set(key, []); sets.get(key).push([o, m]); } o.children.forEach(walk); }; walk(root);
    sets.forEach(list => { if (list.length < 2) return; let nv = 0, ni = 0; list.forEach(([o]) => { const g = o.geometry; nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; });
      const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), uv = new Float32Array(nv * 2), idx = new Uint32Array(ni), v = new T.Vector3(), n3 = new T.Matrix3(); let a = 0, b = 0;
      list.forEach(([o, m]) => { const g = o.geometry, p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv, c = g.index ? g.index.count : p.count, flip = m.determinant() < 0; n3.getNormalMatrix(m);
        for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m).toArray(pos, (a + i) * 3); v.fromBufferAttribute(n, i).applyMatrix3(n3).normalize().toArray(nor, (a + i) * 3); uv[(a + i) * 2] = u.getX(i); uv[(a + i) * 2 + 1] = u.getY(i); }
        for (let i = 0; i < c; i++) { const k = flip ? i - i % 3 + 2 - i % 3 : i; idx[b + i] = a + (g.index ? g.index.getX(k) : k); } a += p.count; b += c; o.parent.remove(o); });
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('normal', new T.BufferAttribute(nor, 3)); g.setAttribute('uv', new T.BufferAttribute(uv, 2)); g.setIndex(new T.BufferAttribute(idx, 1));
      const f = list[0][0], q = new T.Mesh(g, f.material); q.castShadow = f.castShadow; q.receiveShadow = f.receiveShadow; root.add(q); }); }
  if (opt.merge !== false) { merge(world, [inside, ...spin]); merge(F, [dome]); }

  // ---------- floor with reflection ----------
  const mirror = world.clone(true); mirror.scale.y = -1; mirror.traverse(o => { if (o.isMesh) { o.castShadow = false; o.receiveShadow = false; } }); if (opt.mirror !== false) S.add(mirror);
  const floor = add(new T.PlaneGeometry(17, 52.6), M({ map: rep(floorT, 17 / 2.1, 52.6 / 2.1), transparent: true, opacity: .84, roughness: .7 }), 0, 0, -23.8, S); floor.rotation.x = -Math.PI / 2; floor.castShadow = false;
  const floor2 = add(new T.PlaneGeometry(17, 52), M({ map: rep(woodT('#4c3322', '18,9,4'), 17, 9), transparent: true, opacity: .88, roughness: .75 }), 0, 0, -76, S); floor2.rotation.x = -Math.PI / 2; floor2.castShadow = false;

  // ---------- light ----------
  const dir = new T.Vector3(10, 6.6, 2.4).normalize();
  const hemi = new T.HemisphereLight(C('#9db4cc'), C('#a39a8c'), .62); S.add(hemi);
  const sun = new T.DirectionalLight(C('#ffd9a0'), 5.2); sun.castShadow = true; sun.shadow.mapSize.set(opt.shadow, opt.shadow); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; Object.assign(sun.shadow.camera, { left: -30, right: 30, top: 24, bottom: -24, near: 1, far: 120 }); S.add(sun, sun.target);
  const pl = (c, i, d, x, y, z) => { const l = new T.PointLight(C(c), i, d, 2); l.position.set(x, y, z); S.add(l); return l; };
  pl('#ffc98a', 1.5, 26, 0, 8, -58); pl('#ffc98a', 1.6, 26, 0, 6.5, -74); pl('#ffcf96', 1.3, 18, 0, 5, -92); const door = pl('#ffbe73', 2.2, 20, 0, 6.6, 6);
  // sun shafts
  const shaftM = new T.ShaderMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide, blending: T.AdditiveBlending, uniforms: { k: { value: .03 } }, vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 u;uniform float k;void main(){float e=smoothstep(0.,.16,u.y)*smoothstep(1.,.84,u.y);gl_FragColor=vec4(vec3(1.,.83,.56)*k*e*pow(1.-u.x,1.15),1.);}' });
  const shafts = new T.Group(); S.add(shafts);
  const beam = (x, zc, hw, y0, y1, len) => { for (let i = 0; i < 5; i++) { const z = zc - hw + hw * 2 * (i + .5) / 5, g = new T.BufferGeometry(), a = [x, y0, z], b = [x, y1, z], e = p => [p[0] - dir.x * len, p[1] - dir.y * len, p[2] - dir.z * len], c = e(b), d = e(a);
    g.setAttribute('position', new T.Float32BufferAttribute([...a, ...d, ...c, ...a, ...c, ...b], 3)); g.setAttribute('uv', new T.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1], 2)); shafts.add(new T.Mesh(g, shaftM)); } };
  bays.forEach(z => beam(7.7, z, 1.3, 1.2, 8, 14)); [-54, -59, -64, -69, -74, -79].forEach(z => beam(7.8, z, 1.2, 7.8, 10.9, 17)); [-86.5, -91, -95.5, -99.6].forEach(z => beam(6.9, z, 1.4, .6, 6.4, 12));
  // dust
  const dg = new T.BufferGeometry(), dp = []; for (let i = 0; i < opt.dust * 3; i++) dp.push(-6 + rnd() * 13, .4 + rnd() * 7.5, 1 - rnd() * 100); dg.setAttribute('position', new T.Float32BufferAttribute(dp, 3));
  const dust = new T.Points(dg, new T.PointsMaterial({ map: glow, size: .05, transparent: true, opacity: .6, depthWrite: false, blending: T.AdditiveBlending })); S.add(dust);

  // ---------- camera path ----------
  const K = [ // P, position, look at, field of view
    [0, [.9, 1.75, 1.2], [-.7, 4.1, -24], 50], [.06, [.5, 1.8, -7], [-.3, 4, -34], 48], [.13, [0, 2.1, -45.5], [0, 3.5, -70], 46], [.18, [-.2, 2.4, -54], [-.2, 3.3, -80], 46],
    [.36, [0, 2.5, -57], [0, 3.3, -82], 46], [.62, [.1, 2.6, -62], [0, 3.3, -86], 46], [.77, [0, 2.5, -66.5], [0, 3.1, -90], 46],
    [.82, [0, 2, -79], [0, 2.6, -100], 46], [.87, [-.9, 2.2, -86.2], [.5, 2.6, -101], 52], [.905, [-.5, 2.2, -85.4], [.3, 2.7, -101], 52], [.935, [0, 2.3, -48], [0, 4, -100], 50], [.965, [0, 3, 13], [0, 5, -40], 52], IN ? [1, [-14, 3.2, 43], [0, 5.6, 0], 48] : [1, [-17, 2.6, 47], [0, 4.6, 0], 42]];
  const va = new T.Vector3(), vb = new T.Vector3(), vc = new T.Vector3();
  let P = 0, W = 1, H = 1, lightZ = null, lightOut = null, bookP = -1, tick = 0; R.shadowMap.autoUpdate = false;
  function setP(p) { P = p = Math.min(1, Math.max(0, p)); let i = 0; while (i < K.length - 2 && p > K[i + 1][0]) i++; const a = K[i], b = K[i + 1]; let t = Math.min(1, (p - a[0]) / (b[0] - a[0])); const s = t * t * (3 - 2 * t); t = t * .45 + s * .55;
    va.fromArray(a[1]).lerp(vb.fromArray(b[1]), t); vb.fromArray(a[2]).lerp(vc.fromArray(b[2]), t); cam.position.copy(va); cam.lookAt(vb); const f = a[3] + (b[3] - a[3]) * t, asp = W / H; cam.fov = asp < 1 ? Math.min(74, f * 1.32) : f; cam.updateProjectionMatrix();
    const out = va.z > 2.4; F.visible = va.z > -6 && (out || false) || va.z > 2.4; dome.visible = out; mirror.visible = !out; inside.visible = !out; shafts.visible = !out; dust.visible = !out; S.fog.near = out ? 60 : 26; S.fog.far = out ? 240 : 150; S.fog.color.copy(C(out ? '#6d6a68' : '#8f8674')); hemi.intensity = out ? .5 : .62; hemi.color.copy(C(out ? '#6f93bd' : '#9db4cc')); door.intensity = out ? (IN ? 1.5 : 3.4) : 0; sun.intensity = out ? .62 : 4.4;
    const z = out ? 6 : Math.round((va.z - 22) / 2) * 2; if (z !== lightZ || out !== lightOut) { R.shadowMap.needsUpdate = true; lightZ = z; lightOut = out; } sun.target.position.set(0, 4, z); sun.position.copy(dir).multiplyScalar(60).add(sun.target.position); if (out) sun.position.set(38, 26, 56); if (lib) lib.set(p); }
  const lib = opt.books ? createBooks(T, S, cam, opt.books, SLOT, SY, TH) : null;
  if (lib) lib.warm(R);
  function resize(w, h) { W = w; H = h; R.setSize(w, h, false); cam.aspect = w / h; setP(P); }
  function render(t = 0) { if (P !== bookP && P > .15 && P < .81 && (tick++ % 2 === 0 || opt.still)) { R.shadowMap.needsUpdate = true; bookP = P; } spin.forEach((g, i) => { g.rotation.y = t * .0011 + i; }); dust.position.y = Math.sin(t * .00012) * .3; R.render(S, cam); }
  return { setP, resize, render, rests: lib ? lib.rests : [], renderer: R, camera: cam, scene: S };
}

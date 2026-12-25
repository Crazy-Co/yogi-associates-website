/* Three books that leave one shelf, open in front of the reader, turn their pages, and return to the opposite shelf.
   createBooks(THREE, scene, camera, specs, slots, shelfY); specs come from pages.js: { from, to, colour, cover, spine, end, pages: [canvas] } */
function createBooks(T, S, cam, specs, SLOT, SY, tint = {}) {
  const W = .6, HT = .85, TH = .11, NX = 30, NY = 8, IN = .3, OUT = .82; // page size, thickness, mesh detail, reading window
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), sm = x => { x = cl(x); return x * x * (3 - 2 * x); }, part = (q, a, b) => sm((q - a) / (b - a)), mix = (a, b, t) => a + (b - a) * t;
  const lin = h => new T.Color(h).convertSRGBToLinear();
  const made = new Map(), flipped = new Map(), once = (m, k, f) => { if (!m.has(k)) m.set(k, f()); return m.get(k); }; // blank pages share one picture
  const map = c => once(made, c, () => { const t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 8; t.generateMipmaps = true; return t; });
  const flat = (c, o) => new T.MeshBasicMaterial(Object.assign({ map: c ? map(c) : null, toneMapped: false, fog: false }, o));
  const mirrored = c => once(flipped, c, () => { const m = document.createElement('canvas'); m.width = c.width; m.height = c.height; const g = m.getContext('2d'); g.translate(c.width, 0); g.scale(-1, 1); g.drawImage(c, 0, 0); return m; });
  const dim = new T.Mesh(new T.PlaneGeometry(30, 30), new T.MeshBasicMaterial({ color: lin(tint.navy || '#0b1520'), transparent: true, opacity: 0, depthWrite: false, toneMapped: false, fog: false })); dim.visible = false; S.add(dim);
  const gold = new T.MeshStandardMaterial({ color: lin(tint.gold || '#c5a46d'), metalness: .6, roughness: .35, emissive: lin('#6b5227'), emissiveIntensity: .5, fog: false });

  let hump = 1; // pages arch at the fold only while the book is open
  function leaf(front, back) { // one sheet: the bend is an angle that varies from spine to edge, so the paper never stretches
    const g = new T.PlaneGeometry(1, 1, NX, NY), n = g.attributes.position.count; g.setAttribute('color', new T.BufferAttribute(new Float32Array(n * 3), 3));
    const m = new T.Group(); m.add(new T.Mesh(g, flat(front, { vertexColors: true }))); m.add(new T.Mesh(g, flat(mirrored(back), { vertexColors: true, side: T.BackSide }))); m.children.forEach(x => { x.frustumCulled = false; });
    m.bend = (t, zr, zl, dark = 0) => { const p = g.attributes.position, c = g.attributes.color, ds = W / NX, lag = .62;
      for (let j = 0; j <= NY; j++) { const v = j / NY, tt = cl(t * 1.12 - .12 * (1 - v) * 1); let x = 0, z = mix(zr, zl, part(sm(tt * (1 + lag) - lag), .38, .62)); // stay above the right-hand pages until the fold stands upright
        for (let i = 0; i <= NX; i++) { const s = i / NX, a = sm(tt * (1 + lag) - lag * (1 - s)), rest = .5 * hump * Math.exp(-9 * s), ph = Math.PI * a + rest * (1 - 2 * a), k = j * (NX + 1) + i;
          if (i) { x += Math.cos(ph) * ds; z += Math.sin(ph) * ds; }
          p.setXYZ(k, x, (.5 - v) * HT * .975, z); const sh = (.6 + .4 * Math.abs(Math.cos(ph))) * (1 - .3 * Math.exp(-s * 11)) * (1 - dark) ; c.setXYZ(k, sh, sh * .99, sh * .97); } }
      p.needsUpdate = c.needsUpdate = true; };
    m.bend(0, 0, 0); return m; }

  function make(spec) {
    const B = new T.Group(); B.visible = false; S.add(B);
    const cloth = new T.MeshStandardMaterial({ color: lin(spec.colour), roughness: .6, emissive: lin(spec.colour), emissiveIntensity: .35, fog: false }), edge = new T.MeshStandardMaterial({ color: lin('#e4d8bf'), roughness: .9, emissive: lin('#7d735f'), emissiveIntensity: .5, fog: false });
    const bx = (w, h, d, m, x, y, z, p) => { const q = new T.Mesh(new T.BoxGeometry(w, h, d), m); q.position.set(x, y, z); p.add(q); return q; };
    const pl = (w, h, m, x, y, z, p, ry = 0) => { const q = new T.Mesh(new T.PlaneGeometry(w, h), m); q.position.set(x, y, z); q.rotation.y = ry; p.add(q); return q; };
    const L = new T.Group(), Rr = new T.Group(); B.add(L, Rr);
    const CW = W + .025, CH = HT + .03;
    bx(CW, CH, .012, cloth, -CW / 2, 0, -.006, L); bx(CW, CH, .012, cloth, CW / 2, 0, -.006, Rr);
    pl(CW, CH, flat(spec.cover), -CW / 2, 0, -.0135, L, Math.PI); pl(W, HT * .975, flat(spec.end), -W / 2, 0, .001, L);
    pl(CW, CH, flat(spec.cover), CW / 2, 0, -.0135, Rr, Math.PI);
    const lb = bx(W * .99, HT * .97, 1, edge, -W * .495, 0, 0, L), rb = bx(W * .99, HT * .97, 1, edge, W * .495, 0, 0, Rr);
    const sp = new T.Group(); B.add(sp); bx(.012, CH, TH + .02, cloth, 0, 0, 0, sp); [-.3, -.22, .22, .3].forEach(y => bx(.016, .009, TH + .024, gold, 0, y, 0, sp));
    [1, -1].forEach(k => pl(TH, CH * .42, flat(spec.spine), k * .0075, 0, 0, sp, k * Math.PI / 2));
    const n = (spec.pages.length - 1) / 2, leaves = []; for (let i = 0; i < n; i++) { const l = leaf(spec.pages[i * 2], spec.pages[i * 2 + 1]); B.add(l); leaves.push(l); }
    const last = leaf(spec.pages[n * 2], spec.pages[n * 2]); Rr.add(last);
    B.pose = (open, turn, shut) => { // open 0..1, turn 0..n, shut 0..1
      const f = turn / n, tr = Math.max(.004, (TH - .02) * (1 - f)), tl = Math.max(.004, (TH - .02) * f), full = Math.max(tr, tl) + .014;
      L.rotation.y = Math.PI * (1 - open); L.position.z = full * (1 - open); Rr.rotation.y = -Math.PI * shut; Rr.position.z = full * shut;
      lb.scale.z = tl; lb.position.z = tl / 2; lb.visible = turn >= 1; rb.scale.z = tr; rb.position.z = tr / 2;
      const e = Math.min(open, 1 - shut); hump = cl(e * 1.6 - .6); sp.rotation.y = e * Math.PI / 2; sp.position.set((shut > .5 ? .006 : -.006) * (1 - e), 0, mix(full / 2, -.014, e));
      const lift = Math.sin(Math.PI * cl(turn % 1)) * .24; // shadow the turning sheet throws on the pages under it
      leaves.forEach((l, i) => { const t = cl(turn - i); l.visible = (t > 0 && t < 1) || (t === 0 && i === Math.ceil(turn)) || (t === 1 && i === Math.floor(turn) - 1); if (l.visible) l.bend(t, tr + (t === 0 && turn < i ? .002 : .004), tl + (t === 1 && turn > i + 1 ? .002 : .004), t > 0 && t < 1 ? 0 : t ? lift * .5 : lift); });
      last.visible = turn > n - 1; last.bend(0, tr + .002, 0, turn < n ? lift : 0); };
    B.n = n; return B;
  }
  const books = specs.map(s => Object.assign(make(s), { spec: s }));
  // reading schedule: rest on a page, turn it, rest again
  const REST = .58, turnAt = (q, n) => { const u = cl((q - IN) / (OUT - IN)) * (n + REST); let k = Math.min(n, Math.floor(u)), r = u - k; return k >= n ? n : k + sm((r - REST) / (1 - REST)); };
  const rests = specs.map((s, b) => { const n = books[b].n, a = []; for (let k = 0; k <= n; k++) a.push(s.from + (s.to - s.from) * (IN + (k + REST / 2) / (n + REST) * (OUT - IN))); return a; });

  const e = new T.Euler(), qs = new T.Quaternion(), qr = new T.Quaternion(), v = new T.Vector3(), a = new T.Vector3(), m = new T.Vector3(), up = new T.Vector3(0, 1, 0);
  function shelf(slot, out, shut) { const s = slot[0]; v.set(s * (7.27 - out * .95), SY, slot[1]); const ry = s < 0 ? (shut ? .02 : Math.PI * .985) : (shut ? Math.PI * .985 : .02); qs.setFromEuler(e.set(0, ry, 0)); }
  function set(p) {
    let shade = 0;
    books.forEach((B, b) => { const s = B.spec, q = (p - s.from) / (s.to - s.from); B.visible = q > -1.2 && q < 2.2 && p > .1 && p < .84; if (!B.visible) return;
      const single = s.single, asp = cam.aspect, tan = Math.tan(cam.fov * Math.PI / 360);
      const D = single ? Math.max(W / .84 / (2 * tan * asp), HT / (s.fill || .72) / (2 * tan)) : Math.max(2 * W / .84 / (2 * tan * asp), HT / (s.fill || .71) / (2 * tan));
      const fly = part(q, .05, .22), go = part(q, .87, .98), out = Math.min(part(q, 0, .06), 1 - part(q, .97, 1)), open = part(q, .19, .3), shut = part(q, .82, .89), drift = (cl(q, .22, .87) - .545) * .16 * (b % 2 ? -1 : 1) * (single ? 0 : 1);
      B.pose(open, turnAt(q, B.n), shut);
      const near = fly * (1 - go), end = q > .545; shelf(SLOT[b * 2 + (end ? 1 : 0)], out, end); a.copy(v);
      const cx = single ? -W / 2 : mix(-W / 2, 0, open) + shut * W / 2; // keep the visible half centred
      m.set(cx + drift, single ? .03 : .012, -D).applyQuaternion(cam.quaternion).add(cam.position);
      qr.setFromEuler(e.set(-.13 * (single ? .4 : 1), drift * 1.6, 0)); qr.premultiply(cam.quaternion);
      B.position.copy(a).lerp(m, near); B.position.addScaledVector(up, Math.sin(near * Math.PI) * .35); B.quaternion.copy(qs).slerp(qr, sm(near)); shade = Math.max(shade, near * open * (1 - shut)); dim.D = D; });
    dim.visible = shade > .01; if (dim.visible) { dim.material.opacity = shade * .62; m.set(0, 0, -(dim.D + .75)).applyQuaternion(cam.quaternion).add(cam.position); dim.position.copy(m); dim.quaternion.copy(cam.quaternion); }
  }
  // send every page to the graphics card up front, so the first turn never waits for one
  const warm = R => S.traverse(o => { if (o.material && o.material.map && o.material.map.isCanvasTexture) R.initTexture(o.material.map); });
  return { set, rests, warm };
}

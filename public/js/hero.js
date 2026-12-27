/* The walk through the building. One number P (0 to 1) comes from the scroll position and drives everything, both ways. */
{
  const D = JSON.parse(document.getElementById('scene-data').textContent), $ = q => document.querySelector(q), L = D.L, root = document.documentElement;
  const track = $('#track'), stage = $('#stage'), shade = $('.shade'), canvas = $('#view'), prev = $('#prev'), next = $('#next'), bar = $('.chapters');
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), layout = () => { // one page or two, how much of the height a page takes, and larger type where a page would be small
    const w = innerWidth, h = innerHeight, small = w < h * .8 || w < 700 && h >= 480, fill = h < 480 ? .74 : 0, px = Math.min(h * (fill || .71), w * .84 / (small ? 1 : 2) * 1275 / 900) / 1275; return { small, fill, grow: Math.round(Math.min(1.5, Math.max(1, 13 / (36 * px))) * 20) / 20 }; }, first = layout(), small = first.small;
  const scenes = Object.fromEntries([...document.querySelectorAll('.scene')].map(s => [s.dataset.scene, s]));
  const words = { hero: ['Arrival', 'आगमन'], about: ['Advocates', 'अधिवक्ता'], practice: ['Practice', 'कार्यक्षेत्र'], experience: ['Experience', 'अनुभव'], consult: ['Consultation', 'परामर्श'], office: ['Office', 'कार्यालय'] };
  let scene = null, on = false, P = 0, last = 0, slow = 0, ratio = Math.min(devicePixelRatio || 1, small ? 2 : 1.5), chapters = [], pages = [], rests = [];
  const span = () => track.offsetHeight - stage.offsetHeight, target = () => Math.min(1, Math.max(0, (scrollY - track.offsetTop) / Math.max(1, span())));
  // one step at a time: an even, unhurried movement that stops as soon as the visitor scrolls
  let aim = null, run = 0; const stopGo = () => { aim = null; cancelAnimationFrame(run); };
  const go = p => { cancelAnimationFrame(run); const from = scrollY, to = track.offsetTop + p * span(), t0 = performance.now(), ms = Math.min(3200, 900 + Math.abs(to - from) / innerHeight * 420); aim = p; if (calm.matches) { scrollTo({ top: to, behavior: 'instant' }); aim = null; return; } const step = t => { const k = Math.min(1, Math.max(0, (t - t0) / ms)), e = k < .5 ? 2 * k * k : 1 - (2 - 2 * k) ** 2 / 2; scrollTo({ top: from + (to - from) * e, behavior: 'instant' }); if (k < 1) run = requestAnimationFrame(step); else aim = null; }; run = requestAnimationFrame(step); };
  for (const e of ['wheel', 'touchstart', 'pointerdown']) addEventListener(e, x => { if (!x.target.closest?.('.turn,.chapters')) stopGo(); }, { passive: true });
  const hint = $('.hint'), forward = () => { const p = rests.find(x => x > (aim ?? target()) + .004); if (p == null) $('.skipwalk').click(); else go(p); }, backward = () => go([...rests].reverse().find(x => x < (aim ?? target()) - .004) ?? 0);
  // the hint goes only where it covers nothing: first the usual place, then the other one, then in one line; with no free place it stays away
  const place = () => { const S = stage.getBoundingClientRect(), box = [...document.querySelectorAll('.scene.on>*, .bar, .strip, .steer')].map(e => e.getBoundingClientRect()).filter(r => r.width && r.height), low = Math.min(...[...document.querySelectorAll('.scene.on>*')].map(e => e.getBoundingClientRect().top)), high = Math.max(...[...document.querySelectorAll('.bar, .strip')].map(e => e.getBoundingClientRect().bottom)), narrow = innerWidth < 700;
    hint.classList.remove('none'); for (const slim of [false, true]) { hint.classList.toggle('slim', slim); const w = hint.offsetWidth, h = hint.offsetHeight, mid = [(S.left + S.right - w) / 2, high + Math.max(10, Math.min((low - high - h) / 2, 110))], side = [Math.min(S.right - w - 24, next.getBoundingClientRect().right - w), next.getBoundingClientRect().top - h - 18]; for (const [x, y] of narrow ? [mid] : [side, mid]) if (!box.some(r => x < r.right + 6 && x + w > r.left - 6 && y < r.bottom + 6 && y + h > r.top - 6)) { hint.style.left = x - S.left + 'px'; hint.style.top = y - S.top + 'px'; return; } } hint.classList.add('none'); };
  // someone who stands still for a while sees the Next button move
  let idle = 0; const wake = () => { clearTimeout(idle); next.classList.remove('nudge'); idle = setTimeout(() => { if (on && scrollY < track.offsetTop + span()) next.classList.add('nudge'); }, 6000); };
  const near = p => { let i = 0; while (i < chapters.length - 1 && p >= chapters[i + 1].from) i++; return i; };

  function show(p) {
    const i = near(p); let cover = 0;
    chapters.forEach((c, k) => {
      const el = scenes[c.id], end = k < chapters.length - 1 ? chapters[k + 1].from : 2, f = .025;
      if (el) { const o = k !== i ? 0 : calm.matches ? 1 : Math.min(1, k ? (p - c.from) / f : 1, (end - p) / f); el.style.opacity = o; el.classList.toggle('on', o > .01); cover = Math.max(cover, o); }
      c.bar.style.transform = `scaleX(${Math.min(1, Math.max(0, (p - c.from) / (Math.min(1, end) - c.from)))})`; c.button.setAttribute('aria-current', k === i ? 'step' : 'false');
    });
    shade.style.opacity = cover; prev.disabled = p < .004; if (hint.classList.contains('on') !== p < .012) { hint.classList.toggle('on', p < .012); if (p < .012) place(); } stage.classList.toggle('reading', !scenes[chapters[i].id]);
  }
  const size = () => { if (scene) { scene.renderer.setPixelRatio(ratio); scene.resize(stage.clientWidth, stage.clientHeight); } };
  function frame(t) {
    if (!on) return; requestAnimationFrame(frame);
    const seen = scrollY < track.offsetTop + track.offsetHeight; if (!seen || document.hidden) { last = 0; return; }
    const dt = last ? Math.min(100, t - last) : 16, g = target(); last = t;
    P = calm.matches ? rests.reduce((a, b) => Math.abs(b - g) < Math.abs(a - g) ? b : a) : P + (g - P) * (1 - Math.exp(-dt / 150)); if (Math.abs(g - P) < 1e-5 && !calm.matches) P = g;
    show(P); scene.setP(P); scene.render(calm.matches ? 0 : t);
    slow = dt > 40 ? slow + 1 : Math.max(0, slow - 1); if (slow > 30 && ratio > .8) { ratio = Math.max(.8, ratio * .8); slow = 0; size(); } // keep it smooth on slower devices
  }
  const load = src => new Promise((ok, no) => { const s = document.createElement('script'); s.async = false; s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
  const picture = src => new Promise(ok => { const i = new Image(); i.onload = () => ok([src, i]); i.onerror = () => ok([src, null]); i.src = src; });

  async function start() {
    const probe = document.createElement('canvas'); if (!(probe.getContext('webgl2') || probe.getContext('webgl'))) throw new Error('no WebGL');
    const css = getComputedStyle(root), serif = css.getPropertyValue('--serif'), sans = css.getPropertyValue('--sans');
    await Promise.all(D.files.map(load));
    const sample = L ? 'अधिवक्ता' : 'Advocate';
    const [pics] = await Promise.all([Promise.all([...D.advocates.filter(a => a.portrait).map(a => a.portrait.src), D.logo, D.logoLight].filter(Boolean).map(picture)), Promise.race([Promise.all(['500', '600'].flatMap(w => [document.fonts.load(`${w} 40px ${serif}`, sample), document.fonts.load(`${w} 40px ${sans}`, sample)]).concat(document.fonts.load(`400 40px ${sans}`, sample))), new Promise(r => setTimeout(r, 4000))])]);
    const seen = Object.fromEntries(pics.filter(p => p[1])), books = makeBooks(D, L, small, seen, first.grow, first.fill);
    scene = createCourthouse(canvas, { style: D.style, shadow: small ? 1024 : 2048, ratio, dust: small ? 90 : 260, mirror: !small, books, theme: D.theme, logo: D.logo && seen[D.logo] });
    // chapters: a place to jump to, where it starts, and the words that belong to it
    chapters = [{ id: 'hero', from: 0, stop: .018 }, ...books.map((b, i) => ({ id: b.id, from: i ? b.from + .005 : .15, stop: scene.rests[i][Math.min(1, scene.rests[i].length - 1)] })), { id: 'consult', from: .79, stop: .86 }, { id: 'office', from: .935, stop: 1 }].filter(c => c.id !== 'consult' || scenes.consult);
    pages = scene.rests.flat(); rests = [0, ...pages, ...(scenes.consult ? [.86] : []), 1];
    chapters.forEach(c => { c.button = document.createElement('button'); c.button.innerHTML = '<i></i><u></u><span></span>'; c.button.querySelector('span').textContent = words[c.id][L]; c.button.setAttribute('aria-label', words[c.id][L]); c.bar = c.button.querySelector('u'); c.button.onclick = () => go(c.stop); bar.append(c.button); });
    prev.onclick = backward; next.onclick = forward; addEventListener('scroll', wake, { passive: true }); wake();
    addEventListener('keydown', e => { if (scrollY > track.offsetTop + span() || e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || !['ArrowRight', 'ArrowLeft'].includes(e.key)) return; e.preventDefault(); e.key === 'ArrowRight' ? forward() : backward(); });
    // Open the long track without moving what the visitor is already reading.
    const y = scrollY, before = track.offsetHeight; track.style.height = `${Math.round(Math.min(small ? 26 : 30, Math.max(9, 6.8 + .87 * books.turns)) * 100)}vh`; root.classList.add('walk');
    if (y > before * .6) scrollTo({ top: y + track.offsetHeight - before, behavior: 'auto' });
    const back = sessionStorage.getItem('walk'); sessionStorage.removeItem('walk'); if (back) scrollTo({ top: track.offsetTop + back * span(), behavior: 'instant' });
    P = target(); size(); show(P); on = true; requestAnimationFrame(frame); requestAnimationFrame(() => canvas.classList.add('on'));
    // A very different shape, such as a turned phone, needs different book pages: reload in the same place, but never while a form is being filled in.
    // On a touch screen the browser's own bar slides away while scrolling and changes only the height: that is no reason to reload.
    const wide = innerWidth, touch = matchMedia('(pointer:coarse)'); let later; document.fonts?.ready.then(() => { if (hint.classList.contains('on')) place(); }); addEventListener('resize', () => { size(); if (hint.classList.contains('on')) place(); clearTimeout(later); later = setTimeout(() => { const n = layout(); if (touch.matches && innerWidth === wide || n.small === first.small && Math.abs(n.grow - first.grow) < .2 && n.fill === first.fill || scrollY > track.offsetTop + span() + 4 || [...document.querySelectorAll('form input:not([type=radio],[type=checkbox]),form textarea')].some(x => x.value)) return; sessionStorage.setItem('walk', target()); location.reload(); }, 500); }); document.dispatchEvent(new Event('walk'));
  }
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); on = false; canvas.classList.remove('on'); });
  canvas.addEventListener('webglcontextrestored', () => location.reload());
  const data = navigator.connection || {};
  if (!/\bwalk\b/.test(document.documentElement.dataset.off || '') && !new URLSearchParams(location.search).has('flat') && !data.saveData && !/2g/.test(data.effectiveType || '')) { const run = () => start().catch(e => console.warn('The 3D walk is not available here.', e)); document.readyState === 'complete' ? setTimeout(run, 60) : document.addEventListener('DOMContentLoaded', () => setTimeout(run, 60)); }
}

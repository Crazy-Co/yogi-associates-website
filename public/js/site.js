/* Menus, tabs, reveals, the meeting request and the message form. Works in both languages. */
{
  const L = document.documentElement.lang === 'hi' ? 1 : 0, $ = (q, p = document) => p.querySelector(q), $$ = (q, p = document) => [...p.querySelectorAll(q)], root = document.documentElement, calm = matchMedia('(prefers-reduced-motion: reduce)');
  root.classList.add('js');
  const W = {
    name: ['Enter your full name.', 'अपना पूरा नाम लिखें।'], phone: ['Enter a 10-digit mobile number.', '10 अंकों का मोबाइल नंबर लिखें।'], email: ['Enter an email address, such as name@example.com.', 'ईमेल पता लिखें, जैसे name@example.com।'], ok: ['Tick the box to continue.', 'आगे बढ़ने के लिए सहमति दें।'], mode: ['Choose how you would like to meet.', 'मुलाकात का तरीका चुनें।'],
    slot: ['That time is no longer open. Choose another one.', 'यह समय अब उपलब्ध नहीं है। कृपया दूसरा चुनें।'], pick: ['Choose a day and a time.', 'दिन और समय चुनें।'], reach: ['Enter a mobile number or an email address.', 'मोबाइल नंबर या ईमेल पता लिखें।'], body: ['Write a short message.', 'छोटा संदेश लिखें।'],
    many: ['Too many requests were sent. Please call the office.', 'बहुत अधिक अनुरोध भेजे गए। कृपया कार्यालय को फ़ोन करें।'], closed: ['Online requests are paused. Please call the office.', 'ऑनलाइन अनुरोध अभी बंद हैं। कृपया कार्यालय को फ़ोन करें।'], nothing: ['No request matches these details. Check the reference and mobile number.', 'इस जानकारी से कोई अनुरोध नहीं मिला। संदर्भ संख्या और मोबाइल नंबर जाँचें।'], late: ['This request can no longer be changed.', 'यह अनुरोध अब बदला नहीं जा सकता।'],
    fail: ['It could not be sent. Check your connection and try again, or call the office.', 'भेजा नहीं जा सका। कनेक्शन जाँचकर फिर प्रयास करें, या कार्यालय को फ़ोन करें।'], none: ['No times are open online now. Please call the office.', 'अभी ऑनलाइन कोई समय उपलब्ध नहीं है। कृपया कार्यालय को फ़ोन करें।'],
    sentT: ['Your request is with the office', 'आपका अनुरोध कार्यालय के पास है'], sentP: ['This is not a confirmed appointment yet. The office will contact you to confirm this time or suggest another. Keep the reference number: with it and your mobile number you can check or cancel the request.', 'यह अभी पक्की मुलाकात नहीं है। कार्यालय इस समय की पुष्टि करने या दूसरा समय सुझाने के लिए आपसे संपर्क करेगा। संदर्भ संख्या सँभालकर रखें: इससे और अपने मोबाइल नंबर से आप अनुरोध देख या रद्द कर सकते हैं।'],
    ref: ['Reference number', 'संदर्भ संख्या'], time: ['Time', 'समय'], pref: ['Preferred time', 'पसंदीदा समय'], sugg: ['Suggested time', 'सुझाया गया समय'], how: ['How you will meet', 'मुलाकात का तरीका'], status: ['Status', 'स्थिति'], reply: ['Note from the office', 'कार्यालय का संदेश'], another: ['Send another request', 'दूसरा अनुरोध भेजें'], check: ['See this request', 'यह अनुरोध देखें'],
    chamber: ['At the chamber', 'चैंबर में'], video: ['Video call', 'वीडियो कॉल'], tel: ['Telephone', 'टेलीफ़ोन'], accept: ['Accept this time', 'यह समय स्वीकार करें'], cancel: ['Cancel the request', 'अनुरोध रद्द करें'], sure: ['Cancel this request?', 'क्या यह अनुरोध रद्द करना है?'], ist: ['IST', 'भारतीय समय'],
    st_new: ['Awaiting confirmation', 'पुष्टि की प्रतीक्षा'], st_confirmed: ['Confirmed', 'पक्की'], st_proposed: ['The office suggests this time', 'कार्यालय ने यह समय सुझाया है'], st_declined: ['Declined', 'अस्वीकृत'], st_cancelled: ['Cancelled', 'रद्द'], st_completed: ['Completed', 'पूर्ण'],
    msgok: ['Your message is with the office.', 'आपका संदेश कार्यालय को मिल गया है।'], sending: ['Sending', 'भेजा जा रहा है']
  }, w = k => (W[k] || W.fail)[L];
  const api = async (path, body) => { let r; try { r = await fetch('/api/' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}); } catch { throw { error: 'fail' }; } let j = {}; try { j = await r.json(); } catch {} if (!r.ok) throw j; return j; };
  const el = (t, a = {}, ...kids) => { const e = document.createElement(t); for (const k in a) k in e && k !== 'list' ? e[k] = a[k] : e.setAttribute(k, a[k]); e.append(...kids); return e; };

  // ---------- header and menu ----------
  const bar = $('.bar'), track = $('#track'), menu = $('#menu'), burger = $('.burger');
  const solid = () => bar.classList.toggle('solid', !track || scrollY > track.offsetTop + track.offsetHeight - innerHeight * .9); solid(); addEventListener('scroll', solid, { passive: true }); document.addEventListener('walk', solid);
  const setMenu = o => { menu.hidden = !o; burger.setAttribute('aria-expanded', o); root.classList.toggle('locked', o); if (o) $('a', menu).focus(); };
  burger.onclick = () => setMenu(menu.hidden); menu.addEventListener('click', e => e.target.closest('a') && setMenu(false));
  addEventListener('keydown', e => { if (e.key === 'Escape' && !menu.hidden) { setMenu(false); burger.focus(); } }); matchMedia('(min-width:1181px)').addEventListener('change', () => setMenu(false));
  // Far jumps go straight there, so the building does not rush past.
  document.addEventListener('click', e => { const a = e.target.closest('a[href*="#"]'); if (!a || a.origin !== location.origin || a.pathname !== location.pathname) return; const id = a.hash.slice(1), t = id === 'top' ? document.body : document.getElementById(id); if (!t) return; e.preventDefault(); const y = id === 'top' ? 0 : t.getBoundingClientRect().top + scrollY - (id === 'main' ? 0 : bar.offsetHeight - 1); scrollTo({ top: y, behavior: calm.matches || Math.abs(y - scrollY) > innerHeight * 3 ? 'auto' : 'smooth' }); history.replaceState(null, '', id === 'top' ? location.pathname + location.search : a.hash); if (id !== 'top') { t.tabIndex = -1; t.focus({ preventScroll: true }); } });
  $$('.lang').forEach(a => a.addEventListener('click', () => { if (location.hash) a.href = a.href.split('#')[0] + location.hash; else if (scrollY > innerHeight && track) { const s = $$('main>section').filter(s => s.getBoundingClientRect().top < innerHeight / 2).pop(); if (s) a.href = a.href.split('#')[0] + '#' + s.id; } }));
  if (location.hash && track) document.addEventListener('walk', () => { const t = document.getElementById(location.hash.slice(1)); if (t && t.closest('main')) scrollTo({ top: t.getBoundingClientRect().top + scrollY - bar.offsetHeight + 1, behavior: 'auto' }); });

  // ---------- reveals and counters ----------
  if (!calm.matches && 'IntersectionObserver' in window) { const io = new IntersectionObserver(E => E.forEach(e => { if (e.isIntersecting) { e.target.classList.add('seen'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' }); $$('.reveal').forEach(x => { x.classList.add('wait'); io.observe(x); });
    const co = new IntersectionObserver(E => E.forEach(e => { if (!e.isIntersecting) return; co.unobserve(e.target); const end = e.target.textContent, m = end.match(/[\d,]+/); if (!m) return; const n = +m[0].replace(/,/g, ''), t0 = performance.now(), f = t => { const k = Math.min(1, (t - t0) / 1400), v = Math.round(n * (1 - Math.pow(1 - k, 3))); e.target.textContent = k < 1 ? end.replace(m[0], v.toLocaleString('en-IN')) : end; if (k < 1) requestAnimationFrame(f); }; requestAnimationFrame(f); })); $$('[data-count]').forEach(x => co.observe(x)); }

  // ---------- advocates, principles, feedback, map ----------
  const tabs = $$('[role=tab]'), pick = (t, focus) => { tabs.forEach(b => { const on = b === t; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; $('#' + b.getAttribute('aria-controls')).hidden = !on; }); if (focus) t.focus(); };
  if (tabs.length) { pick(tabs[0]); tabs.forEach((t, i) => { t.onclick = () => pick(t); t.onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); pick(tabs[(i + d + tabs.length) % tabs.length], true); } }; }); }
  const say = $('.say p'); if (say) { const B = $$('.principles button'), set = b => { B.forEach(x => x.setAttribute('aria-pressed', x === b)); say.textContent = b.nextElementSibling.textContent; say.classList.remove('in'); void say.offsetWidth; say.classList.add('in'); }; B.forEach(b => b.onclick = () => set(b)); if (B[0]) set(B[0]); }
  $$('.arrows button').forEach(b => b.onclick = () => { const q = $('.quotes'); q.scrollBy({ left: b.dataset.go * q.firstElementChild.offsetWidth, behavior: calm.matches ? 'auto' : 'smooth' }); });
  const map = $('.map'); if (map) $('button', map).onclick = () => map.replaceChildren(el('iframe', { src: map.dataset.src, title: L ? 'मानचित्र' : 'Map', loading: 'lazy', referrerPolicy: 'no-referrer-when-downgrade' }));

  $$('.bio').forEach(p => { if (p.textContent.length < 330) return; p.classList.add('short'); const b = el('button', { type: 'button', className: 'textbtn', textContent: p.dataset.more, onclick: () => { const s = p.classList.toggle('short'); b.textContent = s ? p.dataset.more : p.dataset.less; b.setAttribute('aria-expanded', !s); } }); b.setAttribute('aria-expanded', 'false'); p.after(b); });
  const ma = $('#morearticles'); if (ma) ma.onclick = () => { ma.parentElement.classList.add('all'); $('.later', ma.parentElement).focus(); };

  // ---------- one section for each turn of the wheel ----------
  // Only where a whole section fits on the screen. Taller ones scroll as usual until their end shows. Touch, keyboard and the scrollbar are left alone.
  if (track) {
    const wide = matchMedia('(min-width:1000px) and (hover:hover)'); let moving = false, quiet = 0, sum = 0, at = 0;
    const max = () => root.scrollHeight - innerHeight, stops = () => [track.offsetTop + track.offsetHeight - innerHeight, ...$$('main>section').map(s => s.getBoundingClientRect().top + scrollY - bar.offsetHeight + 1), max()].map(y => Math.round(Math.min(y, max())));
    const inside = (e, d) => { for (let n = e.target; n && n !== document.body; n = n.parentElement) if (n.scrollHeight > n.clientHeight + 2 && /auto|scroll/.test(getComputedStyle(n).overflowY) && (d > 0 ? n.scrollTop + n.clientHeight < n.scrollHeight - 1 : n.scrollTop > 0)) return true; return false; };
    const glide = to => { moving = true; const from = scrollY, t0 = performance.now(), ms = 620, step = t => { const k = Math.min(1, (t - t0) / ms); scrollTo({ top: from + (to - from) * (k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2), behavior: 'instant' }); if (k < 1) requestAnimationFrame(step); else { moving = false; sum = 0; quiet = performance.now() + 120; } }; requestAnimationFrame(step); };
    addEventListener('wheel', e => {
      if (e.ctrlKey || e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || !wide.matches || calm.matches || root.classList.contains('locked')) return;
      const S = stops(), y = scrollY, d = Math.sign(e.deltaY); if (!d || (d > 0 ? y < S[0] - 2 : y <= S[0] + 2)) return; // the walk itself scrolls freely
      if (moving) return e.preventDefault(); if (inside(e, d)) return;
      const now = performance.now(); if (now < quiet) { quiet = Math.min(quiet + 40, at + 1100); return e.preventDefault(); } // the tail of a trackpad swipe
      const view = innerHeight - bar.offsetHeight + 8; let to;
      if (d > 0) { to = S.find(s => s > y + 4); const from = S.findLast(s => s <= y + 4); if (to == null || (to - from > view && y < to - view)) return; }
      else { const prev = S.findLast(s => s < y - 4), next = S.find(s => s >= y - 4) ?? y, tall = next - prev > view; if (prev == null || (tall && next - y > 4)) return; to = tall ? next - view + 8 : prev; }
      e.preventDefault(); if (Math.abs(sum += e.deltaY * (e.deltaMode ? 33 : 1)) < 24) return; at = now; glide(to);
    }, { passive: false });
  }

  // ---------- forms ----------
  const error = (id, k) => { const e = document.getElementById(id); if (!e) return; e.hidden = !k; e.textContent = k ? w(k) : ''; const f = $(`[aria-describedby="${id}"]`); if (f) k ? f.setAttribute('aria-invalid', 'true') : f.removeAttribute('aria-invalid'); };
  const busy = (b, on) => { if (on) { b.dataset.t = b.textContent; b.textContent = w('sending'); } else b.textContent = b.dataset.t; b.disabled = on; };
  const dayOf = s => { const [y, m, d] = s.slice(0, 10).split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); }, loc = L ? 'hi-IN-u-nu-latn' : 'en-IN', fmt = (d, o) => d.toLocaleDateString(loc, { ...o, timeZone: 'UTC' });
  const clock = t => { const [h, m] = t.split(':').map(Number); return L ? `${h < 12 ? 'सुबह' : h < 16 ? 'दोपहर' : 'शाम'} ${h % 12 || 12}:${String(m).padStart(2, '0')}` : `${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'am' : 'pm'}`; };
  const slotText = s => `${fmt(dayOf(s), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}, ${clock(s.slice(11))} (${w('ist')})`;
  const mode = m => w(m === 'phone' ? 'tel' : m), card = r => el('dl', { className: 'rows' }, ...[['ref', r.ref], [r.status === 'new' ? 'pref' : r.status === 'proposed' ? 'sugg' : 'time', slotText(r.slot)], ['how', mode(r.mode)], ['status', w('st_' + r.status)], ...(r.reply ? [['reply', r.reply]] : [])].map(([k, v]) => el('div', {}, el('dt', { textContent: w(k) }), el('dd', { textContent: v }))));

  const ask = $('#ask');
  if (ask) {
    let days = {}, day = null, time = null, y, m, asked = false;
    const daysEl = $('#days'), timesEl = $('#times'), heads = L ? ['सोम', 'मंगल', 'बुध', 'गुरु', 'शुक्र', 'शनि', 'रवि'] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const iso = (y, m, d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    function draw() {
      const keys = Object.keys(days), first = keys[0], end = keys[keys.length - 1]; if (!first) { $('#dayname').textContent = w('none'); daysEl.replaceChildren(); timesEl.replaceChildren(); return; }
      const cur = iso(y, m, 1).slice(0, 7); $('#month').textContent = fmt(new Date(Date.UTC(y, m, 1)), { month: 'long', year: 'numeric' }); $('#pm').disabled = cur <= first.slice(0, 7); $('#nm').disabled = cur >= end.slice(0, 7);
      const lead = (new Date(Date.UTC(y, m, 1)).getUTCDay() + 6) % 7, n = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
      daysEl.replaceChildren(...heads.map(h => el('span', { textContent: h })), ...Array.from({ length: lead }, () => el('b')), ...Array.from({ length: n }, (_, i) => { const k = iso(y, m, i + 1), b = el('button', { type: 'button', textContent: i + 1, disabled: !days[k], onclick: () => { day = k; time = null; draw(); $(`[data-k="${k}"]`).focus(); } }); b.dataset.k = k; b.setAttribute('aria-pressed', k === day); b.setAttribute('aria-label', fmt(dayOf(k), { weekday: 'long', day: 'numeric', month: 'long' })); return b; }));
      $('#dayname').textContent = day ? fmt(dayOf(day), { weekday: 'long', day: 'numeric', month: 'long' }) : ''; timesEl.replaceChildren(...(days[day] || []).map(t => { const b = el('button', { type: 'button', textContent: clock(t), onclick: () => { time = t; error('e-slot'); $$('button', timesEl).forEach(x => x.setAttribute('aria-pressed', x === b)); } }); b.setAttribute('aria-pressed', t === time); return b; }));
    }
    const steps = $$('.step', ask), step = n => { steps.forEach(s => s.hidden = s.dataset.step !== String(n)); if (n === 2) $('#chosen').textContent = slotText(`${day}T${time}`); }, stepTo = n => { step(n); const top = $('.formside').getBoundingClientRect().top; if (top < 0) scrollTo({ top: top + scrollY - bar.offsetHeight, behavior: 'auto' }); };
    $('#tostep2').onclick = () => { if (!time) { error('e-slot', 'pick'); ($('button:not(:disabled)', timesEl) || $('button:not(:disabled)', daysEl))?.focus(); return; } stepTo(2); ask.elements.name.focus({ preventScroll: true }); };
    $('#tostep1').onclick = () => { stepTo(1); $('[aria-pressed=true]', timesEl)?.focus({ preventScroll: true }); };
    async function fetchDays() { days = {}; for (let n = 0; n < 3; n++) try { days = (await api('slots')).days; break; } catch { await new Promise(r => setTimeout(r, 1200)); } if (!days[day]) { day = Object.keys(days)[0] || null; time = null; } else if (!days[day].includes(time)) time = null; if (day) { y = +day.slice(0, 4); m = +day.slice(5, 7) - 1; } draw(); }
    const once = () => { if (!asked) { asked = true; fetchDays(); } }; 'IntersectionObserver' in window ? new IntersectionObserver((E, o) => { if (E.some(e => e.isIntersecting)) { o.disconnect(); once(); } }, { rootMargin: '800px' }).observe(ask) : once();
    $('#pm').onclick = () => { if (--m < 0) { m = 11; y--; } draw(); }; $('#nm').onclick = () => { if (++m > 11) { m = 0; y++; } draw(); };
    ask.onsubmit = async e => {
      e.preventDefault(); const f = Object.fromEntries(new FormData(ask)); f.ok = ask.elements.ok.checked; f.page_lang = L ? 'hi' : 'en'; f.slot = day && time ? `${day}T${time}` : '';
      const E = {}; if (!time) E.slot = 'pick'; if (f.name.trim().length < 2) E.name = 'name'; if (!/^(\+?91|0)?[6-9]\d{9}$/.test(f.phone.replace(/[\s().-]/g, ''))) E.phone = 'phone'; if (!/^[^@\s]+@[^@\s]+\.[^@\s.]{2,}$/.test(f.email.trim())) E.email = 'email'; if (!f.ok) E.ok = 'ok';
      const mark = E => { ['slot', 'name', 'phone', 'email', 'ok', 'form'].forEach(k => error('e-' + k, E[k])); if (E.slot || E.form && !time) step(1); const k = ['slot', 'name', 'phone', 'email', 'ok'].find(k => E[k]); if (k) (k === 'slot' ? $('button:not(:disabled)', timesEl) || $('button:not(:disabled)', daysEl) : ask.elements[k])?.focus(); };
      mark(E); if (Object.keys(E).length) return;
      const b = $('button.wide', ask); busy(b, true);
      try { const r = await api('requests', f), s = $('#sent'); s.replaceChildren(el('h2', { textContent: w('sentT') }), el('p', { className: 'lead', textContent: w('sentP') }), card(r), el('div', { className: 'btns' }, el('a', { className: 'btn navy', href: `${L ? '/hi' : ''}/meeting?ref=${r.ref}&key=${r.key}`, textContent: w('check') }), el('button', { type: 'button', className: 'btn ink', textContent: w('another'), onclick: () => { s.hidden = true; ask.hidden = false; ask.elements.note.value = ''; time = null; step(1); fetchDays(); } }))); ask.hidden = true; s.hidden = false; s.focus({ preventScroll: true }); s.scrollIntoView({ block: 'start', behavior: calm.matches ? 'auto' : 'smooth' }); }
      catch (x) { if (x.fields) { if (x.fields.slot) await fetchDays(); mark(x.fields); } else error('e-form', W[x.error] ? x.error : 'fail'); } finally { busy(b, false); }
    };
  }

  const msg = $('#msg'); if (msg) msg.onsubmit = async e => { e.preventDefault(); const f = { ...Object.fromEntries(new FormData(msg)), lang: L ? 'hi' : 'en' }, b = $('button', msg), done = $('.done', msg), mark = E => { ['name', 'reach', 'body'].forEach(k => error('m-' + k, E[k])); const k = ['name', 'reach', 'body'].find(k => E[k]); if (k) msg.elements[k].focus(); }; mark({}); done.hidden = true; busy(b, true); try { await api('messages', f); msg.reset(); done.textContent = w('msgok'); done.hidden = false; } catch (x) { if (x.fields) mark(x.fields); else { done.textContent = w(W[x.error] ? x.error : 'fail'); done.hidden = false; } } finally { busy(b, false); } };

  // ---------- "your meeting request" page ----------
  const find = $('#find'); if (find) {
    const out = $('#found'), err = $('.err', find); let who = null;
    const draw = r => { who = { ref: r.ref, key: r.key }; const move = act => async e => { if (act === 'cancel' && !confirm(w('sure'))) return; e.target.disabled = true; try { draw(await api('act', { ...who, act })); } catch (x) { alert(w(W[x.error] ? x.error : 'fail')); e.target.disabled = false; } }; const b = el('div', { className: 'btns' }); if (r.status === 'proposed') b.append(el('button', { className: 'btn navy', textContent: w('accept'), onclick: move('accept') })); if (['new', 'confirmed', 'proposed'].includes(r.status)) b.append(el('button', { className: 'btn ink', textContent: w('cancel'), onclick: move('cancel') })); out.replaceChildren(card(r), b); out.hidden = false; find.hidden = true; out.focus(); };
    const look = async f => { err.hidden = true; try { draw(await api('find', f)); } catch (x) { err.textContent = w(W[x.error] ? x.error : 'fail'); err.hidden = false; } };
    find.onsubmit = e => { e.preventDefault(); look(Object.fromEntries(new FormData(find))); }; const q = new URLSearchParams(location.search); if (q.get('ref')) { find.elements.ref.value = q.get('ref'); if (q.get('key')) { history.replaceState(null, '', location.pathname); look({ ref: q.get('ref'), key: q.get('key') }); } }
  }
}

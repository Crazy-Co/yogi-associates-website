// Pictures and layout checks of the public pages. views.mjs out part    parts run side by side
import { open, wait } from './cdp.mjs'; import path from 'node:path';
const [, , out, part] = process.argv, b = await open(part), [w, h, l] = part.split(/[x-]/), pre = l === 'hi' ? '/hi' : '';
await b.size(+w, +h);
const report = async n => { const x = await b.wide(); if (x) console.log(`!!  ${part} ${n} ${x}`); };
try {
  await b.calm(true); await b.go(pre + '/?flat=1'); await b.js(`(async()=>{for(let y=0;y<document.documentElement.scrollHeight;y+=600){scrollTo(0,y);await new Promise(r=>setTimeout(r,60))}scrollTo(0,0)})()`); await wait(500); await report('home'); console.log(part, 'home height', await b.js('document.documentElement.scrollHeight'));
  const ids = await b.js(`[...document.querySelectorAll('main>section')].map(s=>s.id)`); for (const id of ids.filter(Boolean)) { await b.js(`{const e=document.getElementById('${id}');scrollTo({top:e.getBoundingClientRect().top+scrollY-60,behavior:'instant'})}`); await wait(200); await b.shot(path.join(out, `${part}-${id}.png`)); }
  if (+w < 1181) { await b.js('scrollTo(0,0)'); await b.click('.burger'); await wait(300); await b.shot(path.join(out, `${part}-menu.png`)); await b.S('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape' }); }
  const first = await b.js(`document.querySelector('a[href*="/articles/"]')?.getAttribute('href')`); for (const [n, u] of [['article', first], ['privacy', pre + '/privacy'], ['meeting', pre + '/meeting'], ['404', pre + '/nope']]) { await b.go(u); await wait(200); await report(n); await b.shot(path.join(out, `${part}-${n}.png`)); }
  await b.calm(false); await b.go(pre + '/'); await b.until(`document.documentElement.classList.contains('walk')`, 'walk', 40000);
  for (const p of [0, .22, .5, .86]) { await b.js(`{const t=document.querySelector('#track');scrollTo({top:${p}*(t.offsetHeight-innerHeight),behavior:'instant'})}`); await wait(2800); await b.shot(path.join(out, `${part}-walk${Math.round(p * 100)}.png`)); } await report('walk');
} catch (e) { console.log('FAIL', part, e.message); process.exitCode = 1; }
const L = [...new Set(b.logs)].filter(x => !/404 \(Not Found\)|status of 404/.test(x)); if (L.length) console.log(part, L.join('\n')); await b.close();

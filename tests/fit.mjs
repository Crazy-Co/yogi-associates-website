// Does every section fit? fit.mjs out part   part: WxH-lang[-shots]
import { open, wait } from './cdp.mjs'; import path from 'node:path';
const [, , out, part] = process.argv, b = await open('f' + part), [size, l, shots] = part.split('-'), [w, h] = size.split('x').map(Number);
try {
  await b.size(w, h); await b.calm(true); await b.go((l === 'hi' ? '/hi' : '') + '/?flat=1'); await b.js(`(async()=>{for(let y=0;y<document.documentElement.scrollHeight;y+=500){scrollTo(0,y);await new Promise(r=>setTimeout(r,40))}})()`); await wait(300);
  const R = await b.js(`(()=>{const bar=document.querySelector('.bar').offsetHeight,v=innerHeight-bar;return [...document.querySelectorAll('main>section,footer')].map(s=>{const small=[...s.querySelectorAll('*')].filter(e=>e.childNodes.length&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())&&e.getClientRects().length&&parseFloat(getComputedStyle(e).fontSize)<13).length;return [s.id||'footer',+(s.offsetHeight/v).toFixed(2),small]})})()`);
  const lim = w >= 1000 ? 1.005 : 2.05; console.log(part, R.map(([n, x, s]) => `${x > lim ? '!!' : ''}${n} ${x}${s ? ` (${s} tiny)` : ''}`).join('  '), await b.wide());
  if (shots) for (const [id] of R) { await b.js(`{const e=document.querySelector('${id === 'footer' ? 'footer' : '#' + id}');scrollTo({top:e.getBoundingClientRect().top+scrollY-document.querySelector('.bar').offsetHeight,behavior:'instant'})}`); await wait(150); await b.shot(path.join(out, `${size}-${l}-${id}.png`)); }
} catch (e) { console.log('FAIL', part, e.message); process.exitCode = 1; }
if (b.logs.length) console.log(part, [...new Set(b.logs)].join('\n')); await b.close();

// Nothing may jump when a button is pressed: presses every button on a fresh page and measures whether it moved, changed size or scrolled the page.
// YA_BASE=... node --experimental-websocket tests/steady.mjs 390x844 /,/hi/,/admin#home   (admin pages need the data of tests/fill.py)
import { open, wait } from './cdp.mjs';
const [w, h] = process.argv[2].split('x').map(Number), pages = process.argv[3].split(','), b = await open('steady' + process.pid), found = [], shared = new Set(); let n = 0, k9 = 0;
const SKIP = /^(sign out|connect|disconnect|delete everything|walk|हिंदी|english)/i, SEL = 'button,[role=tab],summary,input[type=checkbox],input[type=radio],a.b[href^="#"],a.btn[href^="#"]';
const LIST = `window.__L=[...document.querySelectorAll(${JSON.stringify(SEL)})].filter(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&!e.disabled&&!e.closest('#stage,.copy,[inert],.fc-daygrid-body')});`;
const name = `(e=>(e.getAttribute('aria-label')||e.textContent||e.name||e.type||'').trim().replace(/\\s+/g,' ').slice(0,44))`;
await b.size(w, h);
if (pages.some(p => p.includes('admin'))) { await b.go('/admin'); await b.until(`document.querySelector('.sign form')`); await b.type('[name=email]', 'test@example.com'); await b.type('[name=password]', 'a long test phrase'); await b.click('=Sign in'); await b.until(`document.querySelector('.top')`); }
for (const p of pages) {
  const seen = new Map(), load = async () => { const [q, h = ''] = p.split('#'); await b.go(`${q}?fresh=${++k9}${h && '#' + h}`); if (p.includes('admin')) await b.until(`document.querySelector('main')&&!document.querySelector('.wait')`, p).catch(() => {}); await wait(p.includes('admin') ? 350 : 500); };
  await load(); const names = await b.js(LIST + `window.__L.map(${name})`), common = await b.js(`window.__L.map(e=>!!e.closest('header,footer,.top,nav,.bar'))`);
  for (let i = 0; i < names.length; i++) {
    const t = names[i], k = t.replace(/\d+/g, '#'); if (SKIP.test(t) || (seen.get(k) || 0) >= 1 || seen.size > 34 || (common[i] && shared.has(p.includes('admin') + k))) continue; seen.set(k, 1); if (common[i]) shared.add(p.includes('admin') + k); await load();
    const r = await b.js(`(async()=>{${LIST}const L=window.__L,nm=${name};const e=L.filter(x=>nm(x)===${JSON.stringify(t)})[0];if(!e)return null;e.scrollIntoView({block:'center',behavior:'instant'});await new Promise(r=>setTimeout(r,260));
      const at=x=>{const r=x.getBoundingClientRect();return [r.x,r.y,r.width,r.height]},a=at(e),y=scrollY,u=location.href,row=[...e.parentElement.children].filter(x=>x!==e&&x.matches('button,a')&&at(x)[2]).map(x=>[x,at(x)]);let m=[0,0,0,0],s=0,side=0,gone=false;
      if(e.matches('input'))e.click();else{e.focus({preventScroll:true});e.click()}
      const t0=performance.now();while(performance.now()-t0<950){await new Promise(r=>requestAnimationFrame(r));if(location.href!==u||document.querySelector('dialog[open]'))return {gone:1};let c=e;if(!e.isConnected){c=[...document.querySelectorAll(${JSON.stringify(SEL)})].filter(x=>x.getClientRects().length&&nm(x)===${JSON.stringify(t)})[0];if(!c){gone=true;s=Math.max(s,Math.abs(scrollY-y));continue}}
        const n=at(c);if(!n[2]){gone=true;s=Math.max(s,Math.abs(scrollY-y));continue}m=m.map((v,i)=>Math.max(v,Math.abs(n[i]-a[i])));s=Math.max(s,Math.abs(scrollY-y));for(const [x,q] of row)if(x.isConnected&&at(x)[2])side=Math.max(side,Math.abs(at(x)[0]-q[0]),Math.abs(at(x)[1]-q[1]))}
      return {m:m.map(Math.round),s:Math.round(s),side:Math.round(side),gone}})()`).catch(e => ({ err: e.message.slice(0, 60) }));
    n++; if (!r || r.err || r.m === undefined) continue; const [dx, dy, dw, dh] = r.m, bad = []; if (dx > 2 || dy > 2) bad.push(`moved ${dx},${dy}`); if (dw > 2 || dh > 2) bad.push(`size ${dw},${dh}`); if (r.s > 2) bad.push(`page scrolled ${r.s}`); if (r.side > 2) bad.push(`neighbour moved ${r.side}`);
    if (bad.length) { found.push(t); console.log(`${p} | ${t} | ${bad.join('; ')}${r.gone ? ' (button went away)' : ''}`); }
  }
  console.log(`-- ${p} done`);
}
console.log(`== ${w}x${h}: ${n} buttons, ${found.length} findings`); if (b.logs.length) console.log([...new Set(b.logs)].filter(x => /EXCEPTION/.test(x)).join('\n')); await b.close(); process.exitCode = found.length ? 1 : 0;

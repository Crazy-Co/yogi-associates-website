// Renders the still pictures of the building, with the built-in sign or without it. stills.mjs style [plain]
import { open, wait } from './cdp.mjs'; import fs from 'node:fs';
const st = process.argv[2], b = await open('st' + st), plain = process.argv[3] === 'plain'; await b.go('/?flat=1');
for (const [n, p] of [['s5', .87], ['s6', 1], ['s7', .19], ...(plain ? [] : [['hero', 0], ['m1', 0]])]) {
  await b.size(...(plain ? [1600, 1000] : n === 'm1' ? [750, 1623] : [1920, 1200]), false);
  await b.js(`(async()=>{const D=JSON.parse(document.getElementById('scene-data').textContent);if(!window.makeBooks)for(const f of D.files)await new Promise(r=>{const s=document.createElement('script');s.src=f;s.onload=r;document.head.append(s)});document.body.innerHTML='<canvas id=c style="position:fixed;inset:0;width:100vw;height:100vh;z-index:99"></canvas>';const s=createCourthouse(c,{still:1,shadow:4096,ratio:1,dust:420,${plain ? 'logo:false,' : ''}style:'${st}',books:null});s.resize(innerWidth,innerHeight);s.setP(${p});s.render(900);await new Promise(r=>setTimeout(r,300));s.render(900)})()`); await wait(300);
  const { data } = await b.S('Page.captureScreenshot', { format: 'webp', quality: 80 }); fs.writeFileSync(`public/img/${n}-${st}${plain ? '-plain' : ''}.webp`, Buffer.from(data, 'base64')); await b.go('/?flat=1&x=' + n);
}
console.log(st, b.logs); await b.close(); process.exit(0);

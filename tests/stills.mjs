// Renders the section pictures without the built-in sign. stills.mjs style
import { open, wait } from './cdp.mjs'; import fs from 'node:fs';
const st = process.argv[2], b = await open('st' + st); await b.size(1600, 1000); await b.go('/?flat=1');
for (const [n, p] of [['s5', .87], ['s6', 1], ['s7', .19]]) {
  await b.js(`(async()=>{const D=JSON.parse(document.getElementById('scene-data').textContent);if(!window.makeBooks)for(const f of D.files)await new Promise(r=>{const s=document.createElement('script');s.src=f;s.onload=r;document.head.append(s)});document.body.innerHTML='<canvas id=c style="position:fixed;inset:0;width:100vw;height:100vh;z-index:99"></canvas>';const s=createCourthouse(c,{still:1,shadow:4096,ratio:1,dust:420,logo:false,style:'${st}',books:null});s.resize(innerWidth,innerHeight);s.setP(${p});s.render(900);await new Promise(r=>setTimeout(r,300));s.render(900)})()`); await wait(300);
  const { data } = await b.S('Page.captureScreenshot', { format: 'jpeg', quality: 86 }); fs.writeFileSync(`public/img/${n}-${st}-plain.jpg`, Buffer.from(data, 'base64')); await b.go('/?flat=1&x=' + n);
}
console.log(st, b.logs); await b.close();

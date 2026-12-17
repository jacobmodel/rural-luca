const {chromium}=require('playwright');
(async()=>{
 const site=process.argv[2], npm=process.argv[3], out=process.argv[4];
 const http=require('http'),fs=require('fs'),path=require('path');
 const types={'.html':'text/html','.json':'application/json','.jpg':'image/jpeg','.webp':'image/webp'};
 const srv=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]);const f=path.join(site,u==='/'?'index.html':u);fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}r.writeHead(200,{'Content-Type':types[path.extname(f)]||'application/octet-stream'});r.end(d)})}).listen(8767);
 const b=await chromium.launch(); const p=await b.newPage({viewport:{width:1280,height:900}});
 const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
 await p.route('https://cdnjs.cloudflare.com/**',r=>{const u=r.request().url();r.fulfill({path:path.join(npm,'package/dist',u.endsWith('.css')?'leaflet.css':'leaflet.js')})});
 await p.route('https://fonts.googleapis.com/**',r=>r.fulfill({status:200,contentType:'text/css',body:''}));
 await p.goto('http://localhost:8767/',{waitUntil:'networkidle'}); await p.waitForTimeout(3000);
 for(let i=0;i<300;i++){await p.click('#next');const t=await p.textContent('#detail');if(t.includes('2025, 50 m')&&(await p.textContent('#qinfo')).includes('Field team'))break;}
 await p.waitForTimeout(2500); await p.locator('.mapband').screenshot({path:out+'_li.png'});
 await p.locator('#lt').scrollIntoViewIfNeeded(); await p.evaluate(()=>window.scrollBy(0,-150)); await p.waitForTimeout(400);
 await p.screenshot({path:out+'_lsec.png'});
 console.log('errors:',JSON.stringify(errs)); console.log(await p.textContent('#qinfo'));
 await b.close(); srv.close();
})();

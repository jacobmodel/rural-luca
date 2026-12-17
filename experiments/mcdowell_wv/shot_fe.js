const {chromium}=require('playwright');
(async()=>{
 const site=process.argv[2], npm=process.argv[3], out=process.argv[4];
 const http=require('http'),fs=require('fs'),path=require('path');
 const types={'.html':'text/html','.json':'application/json','.jpg':'image/jpeg','.webp':'image/webp','.png':'image/png'};
 const srv=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]);const f=path.join(site,u==='/'?'index.html':u);fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}r.writeHead(200,{'Content-Type':types[path.extname(f)]||'application/octet-stream'});r.end(d)})}).listen(8771);
 const b=await chromium.launch(); const p=await b.newPage({viewport:{width:1280,height:900}});
 const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
 await p.route('https://cdnjs.cloudflare.com/**',r=>{const u=r.request().url();r.fulfill({path:path.join(npm,'package/dist',u.endsWith('.css')?'leaflet.css':'leaflet.js')})});
 await p.route('https://fonts.googleapis.com/**',r=>r.fulfill({status:200,contentType:'text/css',body:''}));
 await p.goto('http://localhost:8771/',{waitUntil:'networkidle'}); await p.waitForTimeout(3000);
 await p.check('#l_fe0'); await p.check('#l_fe1'); await p.click('#next'); await p.waitForTimeout(2000);
 await p.screenshot({path:out+'_map.png'});
 const y=await p.evaluate(()=>document.getElementById('felede').getBoundingClientRect().top+scrollY-80);
 await p.evaluate(y=>scrollTo(0,y),y); await p.waitForTimeout(400); await p.screenshot({path:out+'_fe1.png'});
 await p.evaluate(y=>scrollTo(0,y+850),y); await p.waitForTimeout(400); await p.screenshot({path:out+'_fe2.png'});
 console.log('errors:',JSON.stringify(errs)); await b.close(); srv.close();
})();

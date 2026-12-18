// Smoke test for the built site. Serve <out_dir>/site on port 8765 first:
//   python -m http.server 8765 -d <out_dir>/site &   then   node site/test.js
// Optional: LEAFLET_DIR=<dir with leaflet.js/.css> to serve Leaflet locally; SHOTS=<dir> for screenshots.
const {chromium}=require('playwright');const path=require('path');const SH=process.env.SHOTS||'.';const LD=process.env.LEAFLET_DIR;
(async()=>{const b=await chromium.launch();const errs=[];
const setup=async p=>{p.on('pageerror',e=>errs.push('pageerror '+e.message));p.on('console',m=>{if(m.type()=='error')errs.push(m.text())});
 if(LD)await p.route('https://cdnjs.cloudflare.com/**',r=>{const u=r.request().url();r.fulfill({path:path.join(LD,u.endsWith('.css')?'leaflet.css':'leaflet.js')})});
 await p.route('https://fonts.googleapis.com/**',r=>r.fulfill({status:200,contentType:'text/css',body:''}));};
const p=await b.newPage({viewport:{width:1400,height:950}});await setup(p);
await p.goto('http://localhost:8765/index.html');await p.waitForFunction(()=>document.getElementById('load').textContent==='',null,{timeout:60000});
await p.waitForTimeout(2500);await p.screenshot({path:path.join(SH,'t_top.png')});
const res={};
for(const v of ['a','p','b','l','m','e','r']){await p.selectOption('#qtype',v);await p.waitForTimeout(300);res[v]=await p.$$eval('#qlist li',l=>l.length);}
await p.evaluate(()=>document.querySelectorAll('details').forEach(d=>d.open=true));await p.check('input[name=bk][value=e]');await p.waitForTimeout(500);
// worklist queues, the go-to box and the block panel
for(const v of ['add','unc','pt','mv']){await p.selectOption('#qtype',v);await p.waitForTimeout(300);res[v]=await p.$$eval('#qlist li',l=>l.length);}
res.bridge=await p.$$eval('#bridge tr',t=>t.length);
// possible adds in review order (after step rank or tags): the first label starts "1. ", the viewer shows the score
await p.selectOption('#qtype','add');await p.waitForTimeout(300);res.addFirst=await p.textContent('#qlist li');
await p.click('#qlist li');await p.waitForTimeout(3000);res.addInfo=(await p.textContent('#vinfo')).match(/Review priority.{0,80}/)?.[0]||'(no review order)';
await p.fill('#goto','e42');await p.click('#gof button');await p.waitForTimeout(800);res.goto=await p.textContent('#vtitle');
await p.click('#vinfo button[data-blk]');await p.waitForTimeout(800);res.block=(await p.textContent('#bpanel')).slice(0,40);
await p.selectOption('#qtype','m');await p.click('#next');await p.waitForTimeout(3000);res.mInfo=await p.textContent('#vinfo');await p.evaluate(()=>document.getElementById('viewer').scrollIntoView());await p.waitForTimeout(500);await p.screenshot({path:path.join(SH,'t_view_m.png')});
await p.selectOption('#qtype','e');await p.click('#next');await p.waitForTimeout(3000);res.eInfo=await p.textContent('#vinfo');res.eLabel=await p.textContent('#qlist li');
if(await p.$('#qtype option[value=p]')){await p.selectOption('#qtype','p');await p.click('#next');await p.waitForTimeout(3000);res.pInfo=(await p.textContent('#vinfo')).slice(0,300);res.pLabel=await p.textContent('#qlist li');await p.screenshot({path:path.join(SH,'t_view_p.png')});}await p.screenshot({path:path.join(SH,'t_view_e.png')});
await p.evaluate(()=>window.scrollTo(0,0));await p.selectOption('#qtype','l');await p.click('#next');await p.waitForTimeout(3000);
res.views=await p.$$eval('#views canvas',c=>c.length);res.title=await p.textContent('#vtitle');
await p.screenshot({path:path.join(SH,'t_map.png')});
await p.evaluate(()=>document.getElementById('viewer').scrollIntoView());await p.waitForTimeout(800);await p.screenshot({path:path.join(SH,'t_view.png')});
await p.check('input[name=bk][value=d]');await p.waitForTimeout(800);
await p.evaluate(()=>document.querySelector('main').scrollIntoView());await p.waitForTimeout(300);await p.screenshot({path:path.join(SH,'t_text.png'),fullPage:false});
const m=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1});await setup(m);
await m.goto('http://localhost:8765/index.html');await m.waitForTimeout(6000);
res.mobileOverflow=await m.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
await m.screenshot({path:path.join(SH,'t_mobile.png'),fullPage:false});
console.log(JSON.stringify(res));console.log(JSON.stringify(errs.slice(0,10)));await b.close()})();

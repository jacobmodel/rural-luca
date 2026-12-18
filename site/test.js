// Smoke test for the built site. Serve <out_dir>/site on port 8765 first:
//   python -m http.server 8765 -d <out_dir>/site &   then   node site/test.js
// Optional: LEAFLET_DIR=<dir with leaflet.js/.css> to serve Leaflet locally; SHOTS=<dir> for screenshots.
// Prints what it found and any page errors; exits 1 if a check fails.
const {chromium}=require('playwright');const path=require('path');const SH=process.env.SHOTS||'.';const LD=process.env.LEAFLET_DIR;
(async()=>{const b=await chromium.launch();const errs=[],fail=[];const ok=(c,m)=>{if(!c)fail.push(m)};
const setup=async p=>{p.on('pageerror',e=>errs.push('pageerror '+e.message));p.on('console',m=>{if(m.type()=='error')errs.push(m.text())});
 if(LD)await p.route('https://cdnjs.cloudflare.com/**',r=>{const u=r.request().url();r.fulfill({path:path.join(LD,u.endsWith('.css')?'leaflet.css':'leaflet.js')})});
 await p.route('https://fonts.googleapis.com/**',r=>r.fulfill({status:200,contentType:'text/css',body:''}));};
const p=await b.newPage({viewport:{width:1400,height:950}});await setup(p);
await p.goto('http://localhost:8765/index.html');await p.evaluate(()=>localStorage.clear());await p.reload();
await p.waitForFunction(()=>document.getElementById('load').textContent==='',null,{timeout:60000});await p.waitForTimeout(2500);
const res={},tx=s=>p.textContent(s);
res.title=await tx('#title');res.est=await tx('#est');res.found=await p.$$eval('#found tr',t=>t.length);
// unit strip: cards, thumbnails, arrow keys, the large view and its thumbnails
res.cards=await p.$$eval('#strip .card',c=>c.length);ok(res.cards>0,'no unit cards');
res.first=await tx('#strip .card');res.unit=await tx('#vtitle');
await p.keyboard.press('ArrowRight');await p.waitForTimeout(800);res.next=await tx('#vtitle');ok(res.next!==res.unit||res.cards==1,'arrow key did not move');
res.big=await p.$eval('#cv_big',c=>c.width);ok(res.big>0,'large view not drawn');
const sm=await p.$('#views canvas.zm');if(sm){await sm.click();await p.waitForTimeout(400);res.bigcap=await tx('#bigcap')}
await p.click('#cv_big');await p.waitForTimeout(500);res.zoom=await p.$eval('#zbox',d=>d.open);ok(res.zoom,'zoom did not open');await p.keyboard.press('Escape');
await p.evaluate(()=>document.getElementById('viewer').scrollIntoView());await p.waitForTimeout(600);await p.screenshot({path:path.join(SH,'t_view.png')});
// filters and the second list
await p.selectOption('#f_liv','');await p.selectOption('#f_act','');await p.waitForTimeout(500);res.allLeads=await p.$$eval('#strip .card',c=>c.length);
await p.click('#f_reset');await p.waitForTimeout(500);
await p.selectOption('#qtype','pt');await p.waitForTimeout(800);res.pt=await p.$$eval('#strip .card',c=>c.length);ok(await p.$eval('#tagf',e=>e.hidden),'tag filters shown for the points list');
await p.selectOption('#qtype','add');await p.waitForTimeout(500);
// go-to box and block panel
await p.fill('#goto','e42');await p.click('#gof button');await p.waitForTimeout(800);res.goto=await tx('#vtitle');
const bb=await p.$('#vinfo button[data-blk]');if(bb){await bb.click();await p.waitForTimeout(800);res.block=(await tx('#bpanel')).slice(0,40)}
// Methods tab
await p.click('#tb_met');await p.waitForTimeout(400);res.methods=await p.$eval('#t_met',e=>!e.hidden);ok(res.methods,'Methods tab did not open');
res.removes=(await tx('#s_x')).slice(0,120);await p.screenshot({path:path.join(SH,'t_methods.png')});
await p.click('#tb_res');await p.waitForTimeout(400);await p.evaluate(()=>window.scrollTo(0,0));await p.screenshot({path:path.join(SH,'t_top.png')});
const m=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1});await setup(m);
await m.goto('http://localhost:8765/index.html');await m.waitForTimeout(6000);
res.mobileOverflow=await m.evaluate(()=>document.documentElement.scrollWidth>innerWidth);ok(!res.mobileOverflow,'page scrolls sideways on a phone');
await m.screenshot({path:path.join(SH,'t_mobile.png'),fullPage:false});
const pe=errs.filter(e=>e.startsWith('pageerror'));ok(!pe.length,'page errors');
console.log(JSON.stringify(res,null,1));console.log(JSON.stringify(errs.slice(0,10)));if(fail.length)console.log('FAILED: '+fail.join('; '));
await b.close();process.exit(fail.length?1:0)})();

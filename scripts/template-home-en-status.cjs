'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const origin='https://admin-template.thegioihosting.io.vn';
const roles=['top','header','hero','trust','categories_heading','categories','category_links','products_heading','filters','products','intro','services_heading','services','news_heading','news','videos_heading','videos','contact','footer','dock'];
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
 const context=await browser.newContext();
 const page=await context.newPage();
 await page.goto(origin+'/wp-login.php',{waitUntil:'domcontentloaded'});
 await page.locator('#user_login').fill(process.env.WP_ADMIN_USERNAME);
 await page.locator('#user_pass').fill(process.env.WP_ADMIN_PASSWORD);
 await page.locator('#wp-submit').click();
 await page.waitForURL(u=>u.pathname.includes('/wp-admin/'),{timeout:45000});
 const n=await context.request.get(origin+'/wp-admin/admin-ajax.php?action=rest-nonce',{timeout:30000});
 assert.equal(n.status(),200);
 const nonce=(await n.text()).trim();assert.match(nonce,/^[0-9a-f]{10}$/i);
 const headers={'X-WP-Nonce':nonce};
 const read=async id=>{const r=await context.request.get(origin+'/wp-json/wp/v2/pages/'+id+'?context=edit',{headers,timeout:30000});assert.equal(r.status(),200,'WP read rejected, stop');const x=await r.json();assert.equal(x.id,id);return x;};
 const verify=(p,lang,slug,title,status)=>{assert.equal(p.slug,slug);assert.equal(p.title.raw,title);assert.equal(p.status,status);assert.deepEqual([...p.content.raw.matchAll(/data-table-id="(mv_ref_[^"]+)"/g)].map(m=>m[1]).filter((x,i)=>i%2===0),roles.map(x=>'mv_ref_'+x+'_'+lang));assert.equal((p.content.raw.match(/tablepress-preview-wrap/g)||[]).length,20);assert.equal((p.content.raw.match(/tablepress-preview-badge/g)||[]).length,20);};
 const vi=await read(82635),en=await read(82637);verify(vi,'vi','trang-chu','Trang chủ','publish');assert.ok(['draft','publish'].includes(en.status));verify(en,'en','home','Home',en.status);
 if(en.status==='draft'){
 const latest=await read(82637);assert.equal(latest.modified_gmt,en.modified_gmt);assert.equal(latest.content.raw,en.content.raw);
 const response=await context.request.post(origin+'/wp-json/wp/v2/pages/82637?context=edit',{headers,data:{status:'publish'},timeout:60000});console.log('STATUS_ONLY_HTTP '+response.status());assert.equal(response.status(),200,'WordPress REST publication rejected; stop');
 }
 const saved=await read(82637);verify(saved,'en','home','Home','publish');assert.equal(saved.content.raw,en.content.raw,'content changed unexpectedly');const viAfter=await read(82635);assert.equal(viAfter.content.raw,vi.content.raw);verify(viAfter,'vi','trang-chu','Trang chủ','publish');
 console.log('STATUS_ONLY_PASS VI=82635 EN=82637 native wrappers=40 content unchanged');
 }finally{await browser.close()}
})().catch(e=>{console.error('STATUS_ONLY_FAIL '+String(e.message).slice(0,300));process.exitCode=1});

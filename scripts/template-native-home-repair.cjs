'use strict';
const assert=require('node:assert/strict');
const {manifest,observe,verifyEditor}=require('./template-editor-acceptance.cjs');
const fs=require('node:fs');
const {chromium}=require('playwright');
const file=require('../tests/template-editor-home-manifest.json');
const pages=manifest(JSON.stringify(file.pages));
assert.deepEqual(pages.map(p=>p.id),[82570,82572]);
const origin='https://admin-template.thegioihosting.io.vn';
const insertName='Insert a ESC Table';
async function checkIdentity(page,p){
  assert.equal(new URL(page.url()).searchParams.get('post'),String(p.id));
  assert.equal(await page.getByRole('textbox',{name:'Hành động',exact:true}).inputValue(),p.action);
  assert.equal(await page.getByRole('textbox',{name:'Khóa chính',exact:true}).inputValue(),p.key);
  assert.equal(await page.getByRole('combobox',{name:'Chọn ngôn ngữ',exact:true}).inputValue(),p.locale);
}
async function open(page,p,reload=false){
  if(reload)await page.reload({waitUntil:'domcontentloaded',timeout:45000});
  else await page.goto(origin+'/wp-admin/post.php?post='+p.id+'&action=edit',{waitUntil:'domcontentloaded',timeout:45000});
  await page.locator('#content-tmce').click();
  await page.locator('#wp-content-wrap.tmce-active').waitFor({timeout:45000});
  await checkIdentity(page,p);
  return observe(page);
}
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  const page=await context.newPage();
  await page.goto(origin+'/wp-login.php',{waitUntil:'domcontentloaded'});
  await page.locator('#user_login').fill(process.env.WP_ADMIN_USERNAME);
  await page.locator('#user_pass').fill(process.env.WP_ADMIN_PASSWORD);
  await page.locator('#wp-submit').click();
  await page.waitForURL(u=>u.pathname.includes('/wp-admin/'),{timeout:45000});
  for(const p of pages){
    const obs=await open(page,p);
    if(obs.wrappers.length){
      verifyEditor(p.tables,obs);
      console.log('ALREADY_NATIVE '+p.id);
      continue;
    }
    const raw=obs.rawText;
    const rx=/\[table\s+id\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s\]]+))\s*\/\]/g;
    assert.deepEqual([...raw.matchAll(rx)].map(m=>m[1]||m[2]||m[3]),p.tables,'original shortcode sequence differs; refuse to edit');
    assert.equal(raw.replace(rx,'').trim(),'','unexpected existing content; refuse to replace');
    const frame=page.frameLocator('#content_ifr');
    const body=frame.locator('body');
    // Require no meaningful non-shortcode elements or unexpected media in content.
    assert.equal(await body.locator('img,video,audio,iframe,table,form,svg,object,embed,a').count(),0);
    await body.click();
    await page.keyboard.press('Control+a');
    await page.keyboard.press('Backspace');
    let blank=await observe(page);
    assert.equal(blank.rawText.trim(),'');assert.equal(blank.wrappers.length,0);
    for(const [i,id] of p.tables.entries()){
      await page.locator('#wp-content-wrap').getByRole('button',{name:insertName,exact:true}).click({timeout:45000});
      const f=page.frameLocator('#TB_iframeContent');
      await f.getByRole('searchbox',{name:'Search Tables:'}).fill(id);
      await f.getByRole('button',{name:'Search Tables',exact:true}).click();
      const row=f.getByRole('row').filter({has:f.getByRole('cell',{name:id,exact:true})});
      await row.getByRole('button',{name:'Insert Shortcode',exact:true}).click({timeout:45000});
      await page.locator('#TB_iframeContent').waitFor({state:'detached',timeout:45000});
      await page.keyboard.press('ArrowRight');
      await page.keyboard.press('End');
      await page.keyboard.press('Enter');
      verifyEditor(p.tables.slice(0,i+1),await observe(page));
      console.log('NATIVE_INSERT '+p.id+' '+(i+1)+'/'+p.tables.length+' '+id);
    }
    verifyEditor(p.tables,await observe(page));
    await checkIdentity(page,p);
    // Round-trip code/visual before the only published write.
    await page.locator('#content-html').click();
    await page.locator('#content-tmce').click();
    verifyEditor(p.tables,await observe(page));
    const publish=page.locator('#publish');
    assert.equal(await publish.getAttribute('type'),'submit');
    assert.ok(await publish.isEnabled(),'Update control disabled');
    await publish.focus();
    const responsePromise=page.waitForResponse(res=>res.request().method()==='POST'&&new URL(res.url()).pathname==='/wp-admin/post.php',{timeout:180000});
    await publish.press('Enter',{timeout:45000});
    const res=await responsePromise;
    console.log('WP_UPDATE_HTTP '+p.id+' '+res.status());
    assert.ok(res.status()>=200&&res.status()<400,'native Save rejected by server: HTTP '+res.status());
    await page.waitForLoadState('domcontentloaded',{timeout:180000});
    // Persisted state is authoritative even when a plugin omits the update notice.
    verifyEditor(p.tables,await open(page,p));
    console.log('NATIVE_REPAIR_VERIFIED '+p.id+' '+p.locale+' '+p.tables.length);
  }
  for(const p of pages)verifyEditor(p.tables,await open(page,p));
  console.log('NATIVE_REPAIR_PASS pages='+pages.length);
 }finally{await browser.close()}
})().catch(e=>{console.error('NATIVE_REPAIR_FAIL '+String(e.message).slice(0,900));process.exitCode=1});

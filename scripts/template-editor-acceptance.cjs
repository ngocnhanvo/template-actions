'use strict';
const assert=require('node:assert/strict');
function verifyEditor(expected, observed) {
  assert.ok(observed.ready,'native editor not ready');
  assert.ok(!/\[\s*table\b[^\]]*\bid\s*=/i.test(observed.rawText),'raw shortcode outside native preview');
  const ids=observed.wrappers.map(w=>{
    assert.ok(!w.nested&&w.nonEditable&&w.image,'preview must be independent, native and have image');
    const match=/^\s*\[table\s+id\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s\]]+))\s*\/\]\s*$/.exec(w.badge);
    assert.ok(match,'exactly one badge must identify the native table');
    const id=match[1]||match[2]||match[3];
    if(w.tableId!==undefined)assert.equal(w.tableId,id,'wrapper identity must match badge');
    return id;
  });
  assert.deepEqual(ids,expected,'exact table order/identity must match independent manifest');
  return ids;
}
function manifest(raw) {
  const pages=JSON.parse(raw);
  assert.ok(Array.isArray(pages)&&pages.length,'manifest must declare every target page');
  const ids=new Set();
  for(const p of pages){
    assert.ok(Number.isSafeInteger(p.id)&&p.id>0&&!ids.has(p.id),'unique page ID required');ids.add(p.id);
    assert.ok(typeof p.locale==='string'&&/^[a-zA-Z0-9_-]+$/.test(p.locale),'locale required');
    assert.ok(typeof p.key==='string'&&p.key&&typeof p.action==='string'&&p.action,'key and action required');
    assert.ok(Array.isArray(p.tables)&&p.tables.length&&p.tables.every(t=>typeof t==='string'&&/^[a-zA-Z0-9_-]+$/.test(t))&&new Set(p.tables).size===p.tables.length,'unique ordered Table IDs required');
  }
  return pages;
}
async function observe(page) {
  await page.locator('#wp-content-wrap').getByRole('button',{name:'Insert a ESC Table',exact:true}).waitFor({state:'visible',timeout:45000});
  const iframe=page.frameLocator('#content_ifr');
  await iframe.locator('body').waitFor({state:'visible',timeout:30000});
  return iframe.locator('body').evaluate(body=>{
    const selector='.tablepress-preview-wrap';
    const copy=body.cloneNode(true);
    copy.querySelectorAll('[data-mce-bogus="all"].mce-offscreen-selection').forEach(e=>e.remove());
    const wrappers=[...copy.querySelectorAll(selector)].map(e=>({
      tableId:e.getAttribute('data-table-id'),
      badge:[...e.querySelectorAll('.tablepress-preview-badge')].map(x=>x.textContent).join(' '),
      nested:!!e.parentElement.closest(selector)||!!e.querySelector(selector),
      nonEditable:e.classList.contains('mceNonEditable'),image:!!e.querySelector('img')
    }));
    copy.querySelectorAll(selector).forEach(e=>e.remove());
    return {ready:body.classList.contains('mce-content-body'),wrappers,rawText:copy.textContent||''};
  });
}
async function main() {
  const pages=manifest(process.env.PAGE_MANIFEST);
  const sha=process.env.KNOWLEDGE_SHA;
  assert.ok(/^[0-9a-f]{40}$/.test(sha),'exact Knowledge commit SHA required');
  const {chromium}=require('playwright');
  const browser=await chromium.launch({headless:true});
  const origin='https://admin-template.thegioihosting.io.vn';
  try{
    const context=await browser.newContext();
    const page=await context.newPage();
    await page.goto(origin+'/wp-login.php',{waitUntil:'domcontentloaded',timeout:45000});
    await page.locator('#user_login').fill(process.env.WP_ADMIN_USERNAME);
    await page.locator('#user_pass').fill(process.env.WP_ADMIN_PASSWORD);
    await page.locator('#wp-submit').click();
    await page.waitForURL(u=>u.pathname.includes('/wp-admin/'),{timeout:45000});
    let failed=0;
    for(const p of pages){
      try{
        await page.goto(origin+'/wp-admin/post.php?post='+p.id+'&action=edit',{waitUntil:'domcontentloaded',timeout:45000});
        assert.equal(new URL(page.url()).searchParams.get('post'),String(p.id));
        await page.locator('#content-tmce').click();
        await page.locator('#wp-content-wrap.tmce-active').waitFor({timeout:30000});
        assert.equal(await page.getByRole('textbox',{name:'Hành động',exact:true}).inputValue(),p.action,'wrong action');
        assert.equal(await page.getByRole('textbox',{name:'Khóa chính',exact:true}).inputValue(),p.key,'wrong key');
        assert.equal(await page.getByRole('combobox',{name:'Chọn ngôn ngữ',exact:true}).inputValue(),p.locale,'wrong locale');
        let obs=await observe(page);
        console.log(JSON.stringify({page:p.id,locale:p.locale,expected:p.tables.length,actual:obs.wrappers.length,raw:/\[\s*table\b/i.test(obs.rawText),knowledge:sha}));
        verifyEditor(p.tables,obs);
        await page.locator('#content-html').click();
        await page.locator('#content-tmce').click();
        obs=await observe(page);verifyEditor(p.tables,obs);
        await page.reload({waitUntil:'domcontentloaded',timeout:45000});
        await page.locator('#content-tmce').click();verifyEditor(p.tables,await observe(page));
        console.log('NATIVE_EDITOR_PASS '+p.id+' '+p.locale+' '+p.tables.join(','));
      }catch(e){
        failed++;console.error('NATIVE_EDITOR_FAIL '+p.id+' '+p.locale+' '+String(e.message).slice(0,800));
      }
    }
    assert.equal(failed,0,'all declared Page locales must pass');
    console.log('NATIVE_EDITOR_GATE_PASS pages='+pages.length+' knowledge='+sha);
  }finally{await browser.close();}
}
module.exports={verifyEditor,manifest,observe};
if(require.main===module)main().catch(e=>{console.error('NATIVE_EDITOR_GATE_FAIL '+String(e.message).slice(0,800));process.exitCode=1;});

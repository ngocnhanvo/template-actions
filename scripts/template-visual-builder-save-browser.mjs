/** Chromium consumes independent readbacks from real PHP callbacks backed by synthetic WP state. */
import assert from 'node:assert/strict';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(path.resolve('.qa/package.json'));
const { chromium } = require(process.env.QA_PLAYWRIGHT_PACKAGE || 'playwright');
const ts = require(process.env.QA_TYPESCRIPT_PACKAGE || 'typescript');
const astro = path.resolve(process.env.ASTRO_SOURCE || 'source-astro');
const output = path.resolve('artifacts/visual-builder');
const readback = JSON.parse(await readFile(process.env.VB_READBACK || 'artifacts/visual-builder-source/readback.json', 'utf8'));
assert.equal(readback.status, 'PASS');
assert.equal(readback.scope, 'synthetic-production-callbacks');
if (process.env.PHP_SOURCE) {
  assert.equal(readback.sourceSha, execFileSync('git',['-C',process.env.PHP_SOURCE,'rev-parse','HEAD'],{encoding:'utf8'}).trim(),
    'Preview fixtures must use the same PHP SHA as the CI checkout');
}

const previewSource = await readFile(path.join(astro, 'src/pages/esc-builder/preview/[pageId].astro'), 'utf8');
const start = previewSource.indexOf('<script is:inline define:vars={{ parentOriginJson,');
const scriptStart = previewSource.indexOf('>', start) + 1;
const end = previewSource.indexOf('</script>', scriptStart);
assert(start >= 0 && scriptStart > start && end > scriptStart, 'Missing actual preview message adapter');
const body = previewSource.slice(scriptStart, end);
assert(body.includes('esc-vb-footer-info-saved') && body.includes('esc-vb-menu-label-saved'));
const drafts = await readFile(path.join(astro, 'src/lib/wordpress/builderSectionDrafts.ts'), 'utf8');
const compiled = ts.transpileModule(drafts, {
  compilerOptions: { module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2020 },
}).outputText;
const ajax = await readFile(path.join(astro,'src/lib/wordpress/builderItemAjax.ts'),'utf8');
const compiledAjax = ts.transpileModule(ajax,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
const identity = await readFile(path.join(astro,'src/lib/wordpress/builderTableIdentity.ts'),'utf8');
const compiledIdentity = ts.transpileModule(identity,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
const exactVersion='c'.repeat(64), exactTicket='d'.repeat(64);
const localizedMarkup='<section data-tablepress-preview="home_09_vi" data-esc-builder-component="home_09" data-esc-builder-source-kind="static" data-esc-builder-section-key="home_09_vi"><article data-esc-builder-row="0" id="localized-vi">VI old</article></section><section data-tablepress-preview="home_09_en" data-esc-builder-component="home_09" data-esc-builder-source-kind="static"><article data-esc-builder-row="0" id="localized-en">EN untouched</article></section>';
const parentOrigin = 'https://admin.builder.example.test';
const previewOrigin = 'https://preview.builder.example.test';
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jatsAAAAASUVORK5CYII=', 'base64');
const encode = value => JSON.stringify(value).replaceAll('<', '\\u003c');
const vars = {
  parentOriginJson:parentOrigin,
  liveVersionsJson:{fixture_gallery:readback.image.before.version},
  dynamicIdsJson:[],
  editableRulesJson:{fixture_gallery:{images:['image'],text:['title']}},
  imageTargetsJson:[],
  textTargetsJson:[],
};
const inline = Object.entries(vars).map(([key,v]) => 'const '+key+'='+encode(JSON.stringify(v))+';').join('\n')+'\n'+body;
const parentFixture = '<!doctype html><head><meta charset="utf-8"><link rel="icon" href="data:,"></head>' +
  '<iframe id="preview" title="Preview" src="'+previewOrigin+'/" style="width:98%;height:570px"></iframe>' +
  '<script>window.events=[];window.addEventListener("message",e=>{if(e.origin==='+encode(previewOrigin)+
  '&&e.source===document.getElementById("preview").contentWindow)window.events.push(e.data)});</script>';
const fixture = '<!doctype html><html class="esc-builder-preview"><head><meta charset="utf-8"><link rel="icon" href="data:,">' +
  '<style>body{font:16px system-ui}article,header,footer{padding:10px}img{width:24px;height:24px}</style></head><body>' +
  '<header><a id="menu" href="/item-71" data-esc-vb-menu-item-id="71">Alpha</a></header>' +
  '<main><section data-tablepress-preview="fixture_gallery"><div id="items">' +
  '<article data-esc-builder-row="0"><span>Card A saved</span><img id="candidate" data-esc-builder-image-row="0" data-esc-builder-image-field="image" src="'+readback.image.before.url+'" alt="Before alt"></article>' +
  '<article data-esc-builder-row="1"><span>Card B</span></article></div></section>' +
  '<section data-tablepress-preview="fixture_readonly" data-esc-builder-dynamic="true">' +
  '<img id="readonly" data-esc-builder-image-row="0" data-esc-builder-image-field="image" src="'+readback.image.before.url+'" alt="Read only"></section>'+localizedMarkup+'</main>' +
  '<footer><div data-esc-vb-footer-field="tencongty"><strong data-esc-vb-footer-value>Before footer</strong></div></footer></body></html>';

const launch = { headless:true };
if (process.env.CHROMIUM_PATH) launch.executablePath = process.env.CHROMIUM_PATH;
const browser = await chromium.launch(launch);
const viewports = { desktop:{width:1440,height:900}, mobile:{width:390,height:844} };
const results = [];
try {
  for (const [viewport, dimensions] of Object.entries(viewports)) {
    const context = await browser.newContext({ viewport:dimensions });
    const page = await context.newPage();
    const unexpected = [], errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await context.route('**/*', async route => {
      const request = route.request(), url = new URL(request.url());
      if (request.method()==='GET' && url.origin===previewOrigin && url.searchParams.get('item_refresh_table')==='home_09_vi') {
        assert.equal(url.searchParams.get('sync_tables'),'home_09_vi');
        assert.equal(url.searchParams.get('ticket'),exactTicket);
        const body='<span id="esc-vb-ajax-item-data" data-table="home_09_vi" data-version="'+exactVersion+'"></span>'+localizedMarkup.replace('VI old','VI new');
        return route.fulfill({contentType:'text/html',body,headers:{'X-ESC-Builder-Section-Refresh':'updated','X-ESC-Builder-Sections-Updated':'home_09_vi'}});
      }
      if (request.method() === 'GET' && url.pathname === '/' && request.resourceType() === 'document') {
        if (url.origin === parentOrigin) return route.fulfill({contentType:'text/html',body:parentFixture});
        if (url.origin === previewOrigin) return route.fulfill({contentType:'text/html',body:fixture});
      }
      if (request.method() === 'GET' && url.origin === parentOrigin &&
          ['/wp-content/uploads/old.jpg','/wp-content/uploads/new.jpg'].includes(url.pathname) &&
          request.resourceType() === 'image') return route.fulfill({contentType:'image/png',body:png});
      unexpected.push(request.method()+' '+url.origin+url.pathname);
      return route.abort();
    });
    await page.goto(parentOrigin+'/');
    const frame = page.frame({url:previewOrigin+'/'});
    assert(frame, 'Preview iframe did not load');
    await frame.addScriptTag({content:inline});
    await frame.addScriptTag({content:'(()=>{const identityExports={};((exports)=>{'+compiledIdentity+'})(identityExports);const ajaxExports={};const require=(name)=>{if(name==="./builderItemAjax")return ajaxExports;if(name==="./builderTableIdentity")return identityExports;throw new Error("Unexpected fixture module: "+name);};((exports)=>{'+compiledAjax+'})(ajaxExports);const exports={};'+compiled+
      ';exports.installBuilderSectionDrafts(document,'+encode(parentOrigin)+
      ',m=>window.parent.postMessage(m,'+encode(parentOrigin)+'));})()'});
    assert.deepEqual(errors,[], 'Preview scripts must initialize without errors');
    const send = msg => page.evaluate(({msg,origin}) => document.querySelector('#preview').contentWindow.postMessage(msg,origin), {msg,origin:previewOrigin});
    const ack = (type, expected) => page.waitForFunction(({type,expected})=>
      window.events.some(e=>e.type===type&&Object.entries(expected).every(([k,v])=>e[k]===v)),{type,expected});
    const textOf = locator => frame.locator(locator).textContent();
    const rows = () => frame.locator('#items article span').allTextContents();
    const image = frame.locator('#candidate');
    const header = readback.header, footer=readback.footer, img=readback.image;

    // A wrong source/origin cannot change even a valid field with a matching original.
    await frame.evaluate(data => window.dispatchEvent(new MessageEvent('message',{
      origin:'https://stranger.example.test',source:window.parent,data
    })),{type:'esc-vb-menu-label-saved',itemId:header.before.item_id,originalLabel:header.before.label,newLabel:'Not accepted'});
    assert.equal(await textOf('#menu'),header.before.label);
    await send({type:'esc-vb-menu-label-saved',itemId:header.after.item_id,originalLabel:header.before.label,newLabel:header.after.label});
    await ack('esc-vb-menu-label-applied',{itemId:header.after.item_id,updated:1});
    assert.equal(await textOf('#menu'),header.after.label);

    await send({type:'esc-vb-footer-info-saved',field:footer.after.field,original:footer.before.value,value:footer.after.value});
    await ack('esc-vb-footer-info-applied',{field:footer.after.field,updated:1});
    assert.equal(await textOf('[data-esc-vb-footer-value]'),footer.after.value);

    const coordinate={tableId:'fixture_gallery',row:img.after.row,field:img.after.field};
    await send({type:'esc-vb-image-draft',...coordinate,tableId:'fixture_readonly',url:img.after.url});
    await ack('esc-vb-image-preview-ack',{tableId:'fixture_readonly',matched:0});
    assert.equal(await frame.locator('#readonly').getAttribute('src'),img.before.url);
    await send({type:'esc-vb-image-draft',...coordinate,url:img.after.url});
    await ack('esc-vb-image-preview-ack',{tableId:coordinate.tableId,matched:1});
    assert.equal(await image.getAttribute('src'),img.after.url);
    await send({type:'esc-vb-image-cancel',...coordinate});
    await frame.waitForFunction(url=>document.querySelector('#candidate').getAttribute('src')===url,img.before.url);

    await send({type:'esc-vb-image-saved',...coordinate,url:img.after.url});
    await send({type:'esc-vb-image-alt-saved',...coordinate,alt:img.after.alt});
    await frame.waitForFunction(({url,alt})=>{
      const image=document.querySelector('#candidate');
      return image.getAttribute('src')===url && image.getAttribute('alt')===alt;
    },{url:img.after.url,alt:img.after.alt});

    assert.deepEqual(await rows(),readback.items.before.map(item=>item.title));
    const swap={tableId:'fixture_gallery',from:0,to:1,items:readback.items.ordered};
    await send({type:'esc-vb-item-sort-preview',...swap,requestId:11});
    await ack('esc-vb-item-sort-preview-ack',{matched:true,requestId:11});
    assert.deepEqual(await rows(),readback.items.ordered.map(item=>item.title));
    await send({type:'esc-vb-item-sort-cancel',...swap,items:readback.items.before});
    await frame.waitForFunction(title=>document.querySelector('#items article span').textContent===title,readback.items.before[0].title);
    assert.deepEqual(await rows(), readback.items.before.map(item=>item.title));
    await send({type:'esc-vb-item-sort-preview',...swap,requestId:12});
    await ack('esc-vb-item-sort-preview-ack',{matched:true,requestId:12});
    await send({type:'esc-vb-item-sort-saved',...swap});
    await send({type:'esc-vb-item-sort-cancel',...swap});
    await send({type:'esc-vb-ping',ping:314});
    await ack('esc-vb-pong',{ping:314}); // FIFO barrier between messages, no sleeps
    assert.deepEqual(await rows(),readback.items.ordered.map(item=>item.title));
    // Real localized preview selection and exact version-bound AJAX refresh (no document navigation).
    await frame.locator('#localized-vi').click();
    await ack('esc-vb-item-selected',{tableId:'home_09_vi',row:0,dynamic:false,sectionKey:'home_09_vi'});
    await send({type:'esc-vb-item-delete-mark',tableId:'home_09_vi',row:0,count:1});
    await frame.waitForFunction(()=>document.querySelector('#localized-vi').hasAttribute('data-esc-vb-item-delete'));
    assert.equal(await frame.locator('#localized-en').getAttribute('data-esc-vb-item-delete'),null);
    await send({type:'esc-vb-item-delete-clear',tableId:'home_09_vi'});
    await frame.waitForFunction(()=>!document.querySelector('#localized-vi').hasAttribute('data-esc-vb-item-delete'));
    await frame.evaluate(()=>{window.originalVi=document.querySelector('#localized-vi');window.originalEn=document.querySelector('#localized-en');});
    await send({type:'esc-vb-refresh-item',tableId:'home_09_vi',row:0,version:exactVersion,ticket:exactTicket,requestId:71});
    await ack('esc-vb-item-refresh-ack',{tableId:'home_09_vi',row:0,matched:true,requestId:71});
    assert.equal(await textOf('#localized-vi'),'VI new');
    assert.equal(await textOf('#localized-en'),'EN untouched');
    assert.equal(await frame.evaluate(()=>window.originalVi===document.querySelector('#localized-vi')&&window.originalEn===document.querySelector('#localized-en')),true);
    assert.deepEqual(errors,[]);
    assert.deepEqual(unexpected,[]);
    assert.equal(context.pages().length,1);
    assert.equal(frame.url(),previewOrigin+'/');
    results.push({viewport,header:true,footer:true,imageDraftCancelCommit:true,reorderDraftCancelCommit:true,localizedAjax:true,readonly:true,externalRequests:0});
    await context.close();
  }
  if (!process.env.QA_NO_ARTIFACTS) {
    await mkdir(output,{recursive:true});
    await writeFile(path.join(output,'save-readback-preview.json'), JSON.stringify({
      scope:'synthetic PHP callbacks and actual Astro browser adapters; not staging or deployment',
      sources:{astro:execFileSync('git',['-C',astro,'rev-parse','HEAD'],{encoding:'utf8'}).trim(),php:readback.sourceSha},
      results,
    },null,2)+'\n');
  }
  console.log('TEMPLATE_VB_SAVE_READBACK_PREVIEW=PASS desktop,mobile');
} finally {
  await browser.close();
}

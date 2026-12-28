import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
const require=createRequire(path.resolve('.qa/package.json'));
const {chromium}=require('playwright');
const helper=await readFile('source-astro/src/lib/wordpress/builderInfoBindings.mjs','utf8');
const browser=await chromium.launch({headless:true});
const origin='https://builder.example.test';
try {
 for(const lang of ['vi','en']) {
  const page=await browser.newPage();
  const script=helper.replace(/export function /g,'function ');
  await page.route(origin+'/**',route=>{
   if(route.request().url().endsWith('/helper.js')) return route.fulfill({contentType:'text/javascript',body:script+'\nwindow.binding=infoBinding;window.install=installBuilderInfoSelection;'});
   return route.fulfill({contentType:'text/html',body:'<!doctype html><body><script src="/helper.js"></script><span id="hot"></span><a id="tel">Call</a><img id="logo"><span id="unrelated">Old</span><span id="foreign">Foreign</span><a id="zalo"><span id="label" data-esc-builder-cell-row="2" data-esc-builder-cell-field="label">Nhắn Zalo</span><small id="phone" data-esc-builder-cell-row="2" data-esc-builder-cell-field="detail">Old phone</small><span id="icon">Zalo</span></a></body>'});
  });
  await page.goto(origin+'/');
  await page.evaluate(lang=>{
   const tag=(id,kind,template)=>document.getElementById(id).setAttribute('data-esc-vb-info-'+kind,JSON.stringify(window.binding(template,lang,kind)));
   tag('zalo','href','$info.zalo.'+lang);tag('phone','text','$info.hotline.'+lang);
   tag('hot','text','Hotline: $info.hotline.'+lang);tag('tel','href','tel:$info.hotline.'+lang);tag('logo','image','$info.logo.'+lang);
   document.getElementById('hot').textContent='Hotline: Old';
   document.getElementById('tel').href='tel:123';
   document.getElementById('foreign').setAttribute('data-esc-vb-info-text',JSON.stringify({field:'hotline',template:'$info.hotline.'+(lang==='vi'?'en':'vi')}));
   window.messages=[];window.addEventListener('message',e=>window.messages.push(e.data));
   window.engine=window.install(document,location.origin,true,lang);
   window.nativeSelected=[];document.addEventListener('click',e=>{const n=e.target.closest('[data-esc-builder-cell-field]');if(n)window.nativeSelected.push(n.id);});
  },lang);
  await page.click('#hot');
  await page.waitForFunction(()=>window.messages.some(m=>m.type==='esc-vb-footer-info-select'&&m.field==='hotline'));
  assert.equal(await page.getAttribute('#hot','data-esc-builder-selected'),'');
  await page.click('#label');
  assert.deepEqual(await page.evaluate(()=>window.nativeSelected),['label']);
  await page.click('#phone');
  assert.equal(await page.getAttribute('#phone','data-esc-builder-selected'),'');
  await page.click('#icon');
  await page.waitForFunction(()=>window.messages.some(m=>m.type==='esc-vb-footer-info-select'&&m.field==='zalo'));
  assert.equal(await page.getAttribute('#zalo','data-esc-builder-selected'),'');
  assert.equal(await page.evaluate(()=>window.engine.apply({field:'hotline',value:'(028) 555-0100'},'text')),3);
  assert.equal(await page.textContent('#hot'),'Hotline: (028) 555-0100');
  assert.equal(await page.textContent('#phone'),'(028) 555-0100');
  assert.equal(await page.getAttribute('#tel','href'),'tel:0285550100');
  assert.equal(await page.textContent('#unrelated'),'Old');
  assert.equal(await page.textContent('#foreign'),'Foreign');
  assert.equal(await page.evaluate(()=>window.engine.apply({field:'logo',src:'https://builder.example.test/logo.png',alt:'Logo'},'image')),1);
  assert.equal(await page.getAttribute('#logo','src'),'https://builder.example.test/logo.png');
  assert.equal(page.url(),origin+'/');
  await page.close();
 }
 console.log('TEMPLATE_INFO_BROWSER_VI_EN=PASS');
} finally {await browser.close();}

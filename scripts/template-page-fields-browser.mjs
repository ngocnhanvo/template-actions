/** Source-only browser acceptance for editable Page fields and form labels. */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';
const require=createRequire(path.resolve('.qa/package.json'));
const {chromium}=require('playwright');
const source=await readFile(path.join(process.env.ASTRO_SOURCE||'source-astro','src/pages/esc-builder/preview/[pageId].astro'),'utf8');
const start=source.indexOf('        function selectNativePageField(');
const end=source.indexOf('        document.addEventListener("mousedown"',start);
const guardStart=source.indexOf('        function isSafePreviewControl(');
const guardEnd=source.indexOf('        document.addEventListener("click", (event) => {',guardStart);
assert(start>=0&&end>start&&guardStart>=0&&guardEnd>guardStart);
const browser=await chromium.launch({headless:true});
try{
 for(const viewport of [{width:1440,height:900},{width:390,height:844}]){
  const page=await browser.newPage({viewport});
  await page.setContent('<main><h1 data-esc-vb-page-field="seo_title">Native SEO title</h1><p data-esc-vb-page-field="seo_description">Native SEO description</p><section data-tablepress-preview="fixture" data-esc-builder-source-kind="static"><form><input value="keep"><button id="submit" type="submit" data-esc-builder-cell-row="0" data-esc-builder-cell-field="send">Send</button><button id="reset" type="reset" data-esc-builder-cell-row="0" data-esc-builder-cell-field="reset">Reset</button><button id="bad" data-esc-builder-cell-row="0" data-esc-builder-cell-field="unknown">Unknown</button></form></section></main>');
  await page.evaluate(({native,guard})=>{
   window.results={messages:[],actions:0};
   const fakeWindow={parent:{postMessage:m=>window.results.messages.push(m)}};
   const form=document.querySelector('form');
   for(const event of ['submit','reset','click'])form.addEventListener(event,()=>window.results.actions++);
   new Function('document','Element','window','parentOrigin','loadedVersions','discoveredTextFields','dynamicIds',native+guard+'\ndocument.addEventListener("click",e=>{if(selectNativePageField(e.target))e.preventDefault();},true);')(document,Element,fakeWindow,'https://admin.example.test',{fixture:'a'.repeat(64)},{fixture:['send','reset']},[]);
  },{native:source.slice(start,end),guard:source.slice(guardStart,guardEnd)});
  for(const [selector,field] of [['h1','seo_title'],['p','seo_description'],['#submit','send'],['#reset','reset']]){
   await page.click(selector);
   const result=await page.evaluate(()=>window.results.messages.at(-1));
   assert.equal(result.field||result.section?.field,field);
   assert.equal(await page.getAttribute(selector,'data-esc-builder-selected'),'');
  }
  const before=await page.evaluate(()=>window.results.messages.length);
  await page.click('#bad');
  assert.equal(await page.evaluate(()=>window.results.messages.length),before);
  await page.locator('#submit').focus();await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(()=>window.results.messages.at(-1).section.field),'send');
  assert.equal(await page.evaluate(()=>window.results.actions),0);
  assert.equal(await page.locator('input').inputValue(),'keep');
  console.log('PASS page-field, form label, keyboard and no form activation',viewport.width);
  await page.close();
 }
}finally{await browser.close()}
